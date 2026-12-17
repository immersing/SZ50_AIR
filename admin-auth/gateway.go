package main

import (
 "crypto/hmac"
 "crypto/rand"
 "encoding/base64"
 "io"
 "strconv"
 "crypto/sha256"
 "crypto/subtle"
 "encoding/json"
 "fmt"
 "log"
 "net"
 "net/http"
 "net/http/httputil"
 "net/url"
 "os"
 "os/signal"
 "path/filepath"
 "strings"
 "sync"
 "sync/atomic"
 "syscall"
 "time"
)

var lastWebActiveUnix int64

func markWebUIActive() {
 atomic.StoreInt64(&lastWebActiveUnix, time.Now().Unix())
}

func isWebUIActive(window time.Duration) bool {
 ts := atomic.LoadInt64(&lastWebActiveUnix)
 if ts == 0 {
  return false
 }
 return time.Since(time.Unix(ts, 0)) <= window
}

type credentials struct { Username string `json:"username"`; Password string `json:"password"` }

const sessionName = "SZ50_ADMIN_SESSION"
const sessionDuration = 24 * time.Hour

// 角色：管理员可读写；访客只读（登录页一键进入，不需要账号密码）
const (
	roleAdmin   = "admin"
	roleVisitor = "visitor"
)
// sessionKey 与吊销表、登录防爆破限流器共享于所有网关端口
var (
 sessionKeyMu sync.RWMutex
 sessionKey = newSessionKey()

 revokedMu     sync.Mutex
 revokedTokens = make(map[[32]byte]int64)
)

const (
 maxAuthFailures   = 5
 authFailWindow    = 5 * time.Minute
 authLockDuration  = 60 * time.Second
 maxRevokedEntries = 256
)

type authFailRecord struct {
 count       int
 windowStart time.Time
 lockedUntil time.Time
}

var authLimiter = struct {
 mu      sync.Mutex
 records map[string]*authFailRecord
}{
 records: make(map[string]*authFailRecord),
}

func clientIP(r *http.Request) string {
 host, _, err := net.SplitHostPort(strings.TrimSpace(r.RemoteAddr))
 if err == nil && host != "" {
  return host
 }
 if r.RemoteAddr != "" {
  return r.RemoteAddr
 }
 return "unknown"
}

func isAuthBlocked(ip string) (bool, time.Duration) {
 now := time.Now()
 authLimiter.mu.Lock()
 defer authLimiter.mu.Unlock()
 rec, ok := authLimiter.records[ip]
 if !ok {
  return false, 0
 }
 if !rec.lockedUntil.IsZero() && now.Before(rec.lockedUntil) {
  return true, time.Until(rec.lockedUntil)
 }
 if now.Sub(rec.windowStart) > authFailWindow {
  delete(authLimiter.records, ip)
 }
 return false, 0
}

func recordAuthFailure(ip string) {
 now := time.Now()
 authLimiter.mu.Lock()
 defer authLimiter.mu.Unlock()
 if len(authLimiter.records) > 256 {
  for k, v := range authLimiter.records {
   if now.After(v.lockedUntil) && now.Sub(v.windowStart) > authFailWindow {
    delete(authLimiter.records, k)
   }
  }
 }
 rec, ok := authLimiter.records[ip]
 if !ok || now.Sub(rec.windowStart) > authFailWindow {
  authLimiter.records[ip] = &authFailRecord{count: 1, windowStart: now}
  return
 }
 rec.count++
 if rec.count >= maxAuthFailures {
  rec.lockedUntil = now.Add(authLockDuration)
 }
}

func resetAuthFailure(ip string) {
 authLimiter.mu.Lock()
 delete(authLimiter.records, ip)
 authLimiter.mu.Unlock()
}

func revokeSessionToken(token string) {
 if token == "" {
  return
 }
 parts := strings.Split(token, ".")
 if len(parts) != 2 {
  return
 }
 raw, err := base64.RawURLEncoding.DecodeString(parts[0])
 if err != nil {
  return
 }
 _, stamp, found := strings.Cut(string(raw), "|")
 if !found {
  return
 }
 exp, err := strconv.ParseInt(stamp, 10, 64)
 if err != nil {
  return
 }
 nowUnix := time.Now().Unix()
 if exp <= nowUnix {
  return
 }
 sum := sha256.Sum256([]byte(token))
 revokedMu.Lock()
 defer revokedMu.Unlock()
 for k, v := range revokedTokens {
  if v <= nowUnix {
   delete(revokedTokens, k)
  }
 }
 if len(revokedTokens) >= maxRevokedEntries {
  // 容量上限时清理最早到期的条目
  var oldestKey [32]byte
  var oldestExp int64 = 1<<62 - 1
  for k, v := range revokedTokens {
   if v < oldestExp {
    oldestExp = v
    oldestKey = k
   }
  }
  delete(revokedTokens, oldestKey)
 }
 revokedTokens[sum] = exp
}

func isTokenRevoked(token string) bool {
 sum := sha256.Sum256([]byte(token))
 nowUnix := time.Now().Unix()
 revokedMu.Lock()
 defer revokedMu.Unlock()
 exp, ok := revokedTokens[sum]
 if !ok {
  return false
 }
 if exp <= nowUnix {
  delete(revokedTokens, sum)
  return false
 }
 return true
}
func newSessionKey() []byte {
 key := make([]byte, 32)
 // 优先读 /dev/urandom：这类设备冷启动时内核熵池尚未初始化，
 // crypto/rand 走 getrandom(2) 会被阻塞 60 秒（实测日志 "crypto/rand: blocked for 60 seconds"），
 // 那样网关启动后一分钟内完全不监听端口，后台表现为"打不开 + 连接被重置"。
 if f, err := os.Open("/dev/urandom"); err == nil {
  _, err = io.ReadFull(f, key)
  f.Close()
  if err == nil {
   return key
  }
 }
 if _, err := rand.Read(key); err != nil {
  panic("Cannot initialize session key")
 }
 return key
}
// rotateSessionKey 重新生成会话密钥：已签发的会话立即失效（改密码后调用）
func rotateSessionKey() {
 key := newSessionKey()
 sessionKeyMu.Lock(); sessionKey = key; sessionKeyMu.Unlock()
}
func sessionKeyBytes() []byte {
 sessionKeyMu.RLock(); defer sessionKeyMu.RUnlock(); return sessionKey
}
// 会话令牌形如 base64url("role|unix秒").base64url(hmac)。角色编进签名载荷里，
// 服务端因此不用维护「会话 → 角色」映射表，重启（或轮换密钥）即全部失效。
func sessionToken(expires time.Time, role string) string {
 payload:=role+"|"+strconv.FormatInt(expires.Unix(),10)
 mac:=hmac.New(sha256.New,sessionKeyBytes())
 mac.Write([]byte(payload))
 return base64.RawURLEncoding.EncodeToString([]byte(payload))+"."+base64.RawURLEncoding.EncodeToString(mac.Sum(nil))
}
// sessionRole 校验会话签名并返回角色；ok=false 表示会话无效/过期/被篡改
func sessionRole(r *http.Request) (string,bool) {
 cookie,err:=r.Cookie(sessionName);if err!=nil{return "",false}
 parts:=strings.Split(cookie.Value,".");if len(parts)!=2{return "",false}
 raw,err:=base64.RawURLEncoding.DecodeString(parts[0]);if err!=nil{return "",false}
 role,stamp,found:=strings.Cut(string(raw),"|")
 if !found || (role!=roleAdmin && role!=roleVisitor){return "",false}
 seconds,err:=strconv.ParseInt(stamp,10,64);if err!=nil{return "",false}
 expires:=time.Unix(seconds,0)
 remaining:=time.Until(expires)
 if remaining<=0 || remaining>sessionDuration+time.Minute{return "",false}
 if !hmac.Equal([]byte(cookie.Value),[]byte(sessionToken(expires,role))){return "",false}
 if isTokenRevoked(cookie.Value) { return "", false }
 return role,true
}
func validSession(r *http.Request) bool { _,ok:=sessionRole(r);return ok }

func authHandler(c credentials, upstream, api string) http.Handler {
 return createAuthHandler(c, upstream, api, false)
}

func portalHandler(c credentials, upstream, api string) http.Handler {
 return createAuthHandler(c, upstream, api, true)
}

func createAuthHandler(c credentials, upstream, api string, isWebPortal bool) http.Handler {
 applyCred(c) // 装入认证哈希（幂等；生产环境 main 也会调一次）
 target, err := url.Parse(upstream); if err != nil { panic(err) }
 proxy := httputil.NewSingleHostReverseProxy(target)
 director := proxy.Director
 proxy.Director = func(r *http.Request) {
  director(r)
  if api != "" && (r.URL.Path == "/api" || strings.HasPrefix(r.URL.Path, "/api/")) { r.URL.Host = api }
  r.Header.Del("Authorization")
  r.Header.Del("Proxy-Authorization")
  r.Header.Del("Forwarded")
  r.Header.Del("X-Forwarded-For")
  r.Header.Del("X-Forwarded-Host")
  r.Header.Del("X-Forwarded-Proto")
 }
 proxy.Transport = &http.Transport{Proxy:nil, DialContext:(&net.Dialer{Timeout:5*time.Second}).DialContext, ResponseHeaderTimeout:30*time.Second, IdleConnTimeout:30*time.Second, MaxIdleConns:16}
 proxy.ModifyResponse = func(r *http.Response) error { r.Header.Set("Cache-Control", "no-store"); return nil }
 proxy.ErrorHandler = func(w http.ResponseWriter, r *http.Request, e error) { http.Error(w,"Backend unavailable",http.StatusBadGateway) }
 slots := make(chan struct{}, 48)
 return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
  w.Header().Set("Cache-Control", "no-store")
  select { case slots <- struct{}{}: defer func(){<-slots}(); default: http.Error(w,"Busy",503); return }
  // 仅主 Web 门户处理内嵌登录页与免登录公共静态资源；纯代理端口（如网页终端 ttyd）绝不拦截
  if isWebPortal {
    if r.URL.Path==loginPath {loginHandler(w,r);return}
    if r.URL.Path==logoutPath {logoutHandler(w,r);return}
    // 免登录放行所有嵌入式公共静态资源（样式表、脚本、图标、字体、图片），确保登录页面完整呈现
    if isStaticAsset(r.URL.Path) && hasEmbeddedFile(r.URL.Path) {
      serveEmbeddedStatic(w, r)
      return
    }
    if r.URL.Path=="/favicon.ico" {
      if hasEmbeddedFile("/favicon.ico") {
        serveEmbeddedStatic(w, r)
      } else {
        w.WriteHeader(http.StatusNoContent)
      }
      return
    }
  }
  u,p,ok := r.BasicAuth()
  // 主动退出过的浏览器：不再接受它缓存里的 Basic 凭据，否则会被静默重新登录
  if _,cerr:=r.Cookie(noBasicCookieName);cerr==nil {ok=false}
  gotU, gotP := sha256.Sum256([]byte(u)),sha256.Sum256([]byte(p))
  wantU, wantP := credHashes()
  match := subtle.ConstantTimeCompare(wantU[:],gotU[:]) & subtle.ConstantTimeCompare(wantP[:],gotP[:])
  hasSession:=validSession(r)
  role,_:=sessionRole(r)
  ip := clientIP(r)
  if !hasSession && ok {
   if blocked, wait := isAuthBlocked(ip); blocked {
    w.Header().Set("Retry-After", strconv.Itoa(int(wait.Seconds())+1))
    http.Error(w, "Too many failed login attempts", http.StatusTooManyRequests)
    return
   }
  }
  if !hasSession && ok && match == 1 {
   resetAuthFailure(ip)
   role = roleAdmin // Basic 凭据（API / 命令行客户端）等同管理员
  }
  if !hasSession && (!ok || match != 1) {
   if ok && match != 1 {
    recordAuthFailure(ip)
   }
   // 浏览器导航/iframe：跳到自建登录页，输错时页面上能给提示（原生弹框做不到）
   if wantsHTML(r) { http.Redirect(w,r,loginPath+"?next="+url.QueryEscape(r.URL.RequestURI()),http.StatusFound); return }
   time.Sleep(150*time.Millisecond)
   // 浏览器在页面里发起的请求（轮询 / fetch / 子资源）**不下发 Basic 挑战**：
   // 否则会话一失效，浏览器立刻弹出它自己的认证框，还会拿存着的旧凭据反复重试。
   // 实测——在系统设置页点退出后，残留页面的轮询（/api/get/network 等）每个都 401+挑战，
   // 浏览器就一直弹「系统窗口」。判据用 Sec-Fetch-*（浏览器必发、curl/脚本不发），
   // 因此 API 与命令行客户端的 401 + Basic 语义完全不受影响。
   if r.Header.Get("Sec-Fetch-Site")=="" && r.Header.Get("Sec-Fetch-Mode")=="" && r.Header.Get("Sec-Fetch-Dest")=="" {
    w.Header().Set("WWW-Authenticate",`Basic realm="SZ50 Admin"`)
   }
   http.Error(w,"Login required",401)
   return
  }
  host,err := url.Parse("http://"+r.Host)
  if err != nil || host.Hostname() == "" || r.Header.Get("Sec-Fetch-Site") == "cross-site" { http.Error(w,"Forbidden",403); return }
  for _,key := range []string{"Origin","Referer"} {
   if value:=r.Header.Get(key); value!="" { origin,e:=url.Parse(value); if e!=nil || !strings.EqualFold(origin.Hostname(),host.Hostname()) { http.Error(w,"Forbidden",403); return } }
  }
  if r.Method == "CONNECT" || r.URL.IsAbs() || strings.HasPrefix(r.URL.Path,"//") { http.Error(w,"Bad request",400); return }
  if r.ContentLength > 16<<20 { http.Error(w,"Body too large",413); return }
  if !hasSession {
   expires:=time.Now().Add(sessionDuration)
   http.SetCookie(w,&http.Cookie{Name:sessionName,Value:sessionToken(expires,role),Path:"/",HttpOnly:true,SameSite:http.SameSiteStrictMode,Expires:expires,MaxAge:int(sessionDuration/time.Second)})
  }
  // Backend services do not receive the gateway authentication cookie.
  cookies:=r.Cookies()
  r.Header.Del("Cookie")
  for _,cookie:=range cookies {if cookie.Name!=sessionName {r.AddCookie(cookie)}}
  r.Body = http.MaxBytesReader(w,r.Body,16<<20)
  // 访客 = 只读。写方法（POST/PUT/DELETE）一律拒绝；
  // 拦截：代理(/air-api/proxy)、网络设置(/air-api/network)、凭据(/air-api/credentials)、
  // 流量管理(/air-api/traffic)、连接设备(/air-api/devices)、老 CGI(/cgi-bin/)、原生写与执行(/api/set/、/api/exec/、/api/get/reg)。
  // 放行：前端网络概览必需的原生只读参数接口 /api/get/ (网络、电量、基站、WiFi)。
  if role == roleVisitor {
   if r.Method != http.MethodGet && r.Method != http.MethodHead {
    http.Error(w,"访客账号无权修改任何设置",http.StatusForbidden); return
   }
   if strings.HasPrefix(r.URL.Path,"/api/set/") || strings.HasPrefix(r.URL.Path,"/api/exec/") || r.URL.Path == "/api/get/reg" {
    http.Error(w,"访客账号无权访问该功能",http.StatusForbidden); return
   }
   for _,prefix := range []string{"/air-api/proxy","/air-api/network","/air-api/credentials","/air-api/traffic","/air-api/devices","/air-api/diag/","/air-api/vps","/cgi-bin/"} {
    if strings.HasPrefix(r.URL.Path,prefix) {
     http.Error(w,"访客账号无权访问该功能",http.StatusForbidden); return
    }
   }
  }
  markWebUIActive()
  if strings.HasPrefix(r.URL.Path,"/air-api/whoami") {jsonReply(w,200,map[string]string{"role":role});return}
  if r.URL.Path=="/air-api/credentials" {credentialsHandler(w,r);return}
  if r.URL.Path=="/air-api/speedtest" {internetSpeed.ServeHTTP(w,r);return}
  if r.URL.Path=="/air-api/wifi-security" {wifiSecurity.ServeHTTP(w,r);return}
  if strings.HasPrefix(r.URL.Path,"/air-api/wifi/") {wifiRadar.ServeHTTP(w,r);return}
  if strings.HasPrefix(r.URL.Path,"/air-api/cell/") || r.URL.Path=="/air-api/cell-radar" {cellRadar.ServeHTTP(w,r);return}
  if strings.HasPrefix(r.URL.Path,"/air-api/diag/") {globalDiagEngine.ServeHTTP(w,r);return}
  if r.URL.Path=="/cgi-bin/traffic.cgi" {trafficGateway.HandleCGI(w,r);return}
  if r.URL.Path=="/air-api/traffic/stream" {trafficGateway.ServeStream(w,r);return}
  if r.URL.Path=="/air-api/monitor" {deviceMonitor.ServeHTTP(w,r);return}
  if r.URL.Path=="/air-api/traffic" || strings.HasPrefix(r.URL.Path,"/air-api/traffic/") {
    if r.URL.Path=="/air-api/traffic/daily" {proxyService.ServeDailyVnstat(w,r);return}
    if r.URL.Path=="/air-api/traffic/vnstatd" {trafficStats.ServeVnstatdHTTP(w,r);return}
    trafficStats.ServeHTTP(w,r)
    return
  }
  if strings.HasPrefix(r.URL.Path,"/air-api/proxy") || strings.HasPrefix(r.URL.Path,"/air-api/network") {proxyService.ServeHTTP(w,r);return}
  if strings.HasPrefix(r.URL.Path,"/air-api/vps") {vpsManager.ServeHTTP(w,r);return}
  if r.URL.Path=="/air-api/charge" || strings.HasPrefix(r.URL.Path,"/air-api/charge/") {chargeManager.ServeHTTP(w,r);return}
  if strings.HasPrefix(r.URL.Path,"/air-api/system/") || r.URL.Path=="/air-api/system" {systemManager.ServeHTTP(w,r);return}
  if strings.HasPrefix(r.URL.Path,"/air-api/") {wifiDevices.ServeHTTP(w,r);return}

  // 仅主 Web 门户在内存中响应内嵌静态文件与拦截底层 API；纯代理端口（如 17681 网页终端 ttyd）绝不拦截
  if isWebPortal {
    // 底层原生 API（如 /api/get/network、/api/exec/atcmd、/api/get/sysinfo 等）：由自研轻量 AT 调度中枢直接接管，彻底脱离官方 8080
    if r.URL.Path=="/api" || strings.HasPrefix(r.URL.Path,"/api/") {
      atEngine.ServeHTTP(w,r)
      return
    }
    // 静态 Web 资源（HTML、CSS、JS、图片等）：直接从内嵌二进制内存中零 I/O 极速响应
    if hasEmbeddedFile(r.URL.Path) {
      serveEmbeddedStatic(w,r)
      return
    }
  }
  proxy.ServeHTTP(w,r)
 })
}

func main() {
 if filepath.Base(os.Args[0]) == "unisoc-diag" {
  HandleDiagCLI(os.Args[1:])
  return
 }
 if len(os.Args) > 1 && (os.Args[1] == "diag" || os.Args[1] == "-diag" || os.Args[1] == "--diag") {
  HandleDiagCLI(os.Args[2:])
  return
 }
 wifiDevices.start()
 go wifiRadar.ensureSoftapIni()
 wifiRadar.startSoftapWatchdog()
 deviceMonitor.start()
 trafficStats.start()
 trafficGateway.start()
 localDNSService.Start()
 proxyService.start()
 vpsManager.start()
 chargeManager.start()
 systemManager.start()
 bridgeManager.start()
 netHub.start()
 config := "/home/root/admin-auth/credentials.json"
 data,err:=os.ReadFile(config); if err!=nil { log.Fatal("Cannot read credentials") }
 var c credentials
 if json.Unmarshal(data,&c)!=nil || c.Username=="" || c.Password=="" { log.Fatal("Invalid credentials") }
 applyCred(c)   // 装入全局哈希，供认证与改密码接口共用
 type portRoute struct {
  listen int
  target int
  api    string
  isWeb  bool
 }
 routes := []portRoute{
  {listen: 80, target: 8080, api: "127.0.0.1:8080", isWeb: true},
  {listen: 18080, target: 8080, api: "127.0.0.1:8080", isWeb: true},
  {listen: 18081, target: 8080, api: "", isWeb: false},
  {listen: 17681, target: 7681, api: "", isWeb: false},
  {listen: 19998, target: 9998, api: "", isWeb: false},
 }
 type service struct { listener net.Listener; handler http.Handler }
 var services []service
 for _,rt:=range routes {
  listener,e:=net.Listen("tcp",fmt.Sprintf(":%d",rt.listen))
  if e!=nil {
   log.Printf("Warning: failed to listen on port %d: %v", rt.listen, e)
   if rt.listen != 80 { log.Fatal(e) }
   continue
  }
  var h http.Handler
  if rt.isWeb {
   h = portalHandler(c, fmt.Sprintf("http://127.0.0.1:%d", rt.target), rt.api)
  } else {
   h = authHandler(c, fmt.Sprintf("http://127.0.0.1:%d", rt.target), rt.api)
  }
  services=append(services,service{listener,h})
 }
 for _,s:=range services {
  srv:= &http.Server{Handler:s.handler, ReadHeaderTimeout:10*time.Second,ReadTimeout:60*time.Second, IdleTimeout:30*time.Second,MaxHeaderBytes:32768}
  go func(srv *http.Server,l net.Listener){ log.Fatal(srv.Serve(l)) }(srv,s.listener)
 }
 sigCh := make(chan os.Signal, 1)
 signal.Notify(sigCh, os.Interrupt, syscall.SIGTERM)
 <-sigCh
 proxyService.flushDailyRecords()
 trafficStats.flushToDisk()
 os.Exit(0)
}
