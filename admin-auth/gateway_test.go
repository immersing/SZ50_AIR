package main
import("compress/gzip";"io";"net/http";"net/http/httptest";"os";"path/filepath";"strings";"testing";"time")
func TestAuthenticationBoundary(t *testing.T){
 calls:=0
 upstream:=httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){calls++;if r.Header.Get("Authorization")!="" {t.Error("credentials forwarded")};w.Write([]byte("backend"))}));defer upstream.Close()
 h:=authHandler(credentials{"admin","test-password"},upstream.URL,"")
 for _,tc:=range []struct{name,password,origin string;status int}{
 {"anonymous","","",401},{"wrong","wrong","",401},{"valid","test-password","",200},{"foreign-origin","test-password","http://foreign.invalid",403},
 }{
 t.Run(tc.name,func(t *testing.T){r:=httptest.NewRequest("GET","/backend-test",nil);if tc.password!=""{r.SetBasicAuth("admin",tc.password)};r.Header.Set("Origin",tc.origin);w:=httptest.NewRecorder();h.ServeHTTP(w,r);if w.Code!=tc.status{t.Fatalf("got %d",w.Code)}})
 }
 if calls!=1{t.Fatalf("unauthorized traffic reached backend: %d calls",calls)}
}
func TestAPIAndPost(t *testing.T){
 api:=httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){b,_:=io.ReadAll(r.Body);if r.URL.Path!="/api/exec/atcmd" || string(b)!="read-only-test"{t.Error("request changed")};w.Write([]byte("ok"))}));defer api.Close()
 h:=authHandler(credentials{"admin","test-password"},"http://127.0.0.1:1",strings.TrimPrefix(api.URL,"http://"))
 r:=httptest.NewRequest("POST","/api/exec/atcmd",strings.NewReader("read-only-test"));r.SetBasicAuth("admin","test-password");w:=httptest.NewRecorder();h.ServeHTTP(w,r)
 if w.Code!=200 || w.Body.String()!="ok"{t.Fatal(w.Code,w.Body.String())}
}

func TestEmbeddedWebUI(t *testing.T){
 h:=portalHandler(credentials{"admin","test-password"},"http://127.0.0.1:1","")
 // 匿名访问公共静态文件：必须放行
 r1:=httptest.NewRequest("GET","/air-ui.css",nil)
 w1:=httptest.NewRecorder()
 h.ServeHTTP(w1,r1)
 if w1.Code!=200 { t.Fatalf("expected 200 for public static asset, got %d", w1.Code) }

 // 认证后访问主页：必须从内嵌内存中返回 index.html
 r2:=httptest.NewRequest("GET","/",nil)
 r2.SetBasicAuth("admin","test-password")
 w2:=httptest.NewRecorder()
 h.ServeHTTP(w2,r2)
 if w2.Code!=200 { t.Fatalf("expected 200 for authenticated index, got %d", w2.Code) }
 if !strings.Contains(w2.Body.String(), "<!DOCTYPE html>") && !strings.Contains(w2.Body.String(), "<html") {
  t.Fatalf("expected html content, got: %s", w2.Body.String()[:min(len(w2.Body.String()), 100)])
 }

 // 访问 /api/get/band/info：必须由自研 ATEngine 本地直出
 r3:=httptest.NewRequest("GET","/api/get/band/info",nil)
 r3.SetBasicAuth("admin","test-password")
 w3:=httptest.NewRecorder()
 h.ServeHTTP(w3,r3)
 if w3.Code!=200 { t.Fatalf("expected 200 for /api/get/band/info, got %d", w3.Code) }
 if !strings.Contains(w3.Body.String(), "TDD_41") {
  t.Fatalf("expected band info in json, got: %s", w3.Body.String())
 }
}

func TestProxyPortPassThrough(t *testing.T){
 // 纯代理端口（如 17681 终端端口，isWebPortal=false）：访问 / 必须透传给后端，绝不能被内嵌静态文件拦截
 upstream:=httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
  w.Write([]byte("ttyd-terminal-content"))
 }))
 defer upstream.Close()
 h:=authHandler(credentials{"admin","test-password"},upstream.URL,"")
 r:=httptest.NewRequest("GET","/",nil)
 r.SetBasicAuth("admin","test-password")
 w:=httptest.NewRecorder()
 h.ServeHTTP(w,r)
 if w.Code!=200 || w.Body.String()!="ttyd-terminal-content"{
  t.Fatalf("expected ttyd-terminal-content from upstream, got %d %s", w.Code, w.Body.String())
 }
}

func TestRateLimiterAndTokenRevocation(t *testing.T){
 h:=portalHandler(credentials{"admin","test-password"},"http://127.0.0.1:1","")
 // 测试单个令牌登出即失效
 tok:=sessionToken(time.Now().Add(time.Hour),roleAdmin)
 r1:=httptest.NewRequest("GET","/air-api/whoami",nil)
 r1.AddCookie(&http.Cookie{Name:sessionName,Value:tok})
 w1:=httptest.NewRecorder();h.ServeHTTP(w1,r1)
 if w1.Code!=200{t.Fatalf("expected 200 before logout, got %d",w1.Code)}

 rOut:=httptest.NewRequest("POST","/air-logout",nil)
 rOut.AddCookie(&http.Cookie{Name:sessionName,Value:tok})
 wOut:=httptest.NewRecorder();h.ServeHTTP(wOut,rOut)
 if wOut.Code!=204{t.Fatalf("expected 204 on logout, got %d",wOut.Code)}

 r2:=httptest.NewRequest("GET","/air-api/whoami",nil)
 r2.AddCookie(&http.Cookie{Name:sessionName,Value:tok})
 w2:=httptest.NewRecorder();h.ServeHTTP(w2,r2)
 if w2.Code!=401{t.Fatalf("expected 401 after token revoked, got %d",w2.Code)}

 // 测试同一 IP 连续错误 5 次后触发 429 锁定，且不误伤未携带凭据的请求
 ip:="192.0.2.99:12345"
 resetAuthFailure("192.0.2.99")
 defer resetAuthFailure("192.0.2.99")
 for i:=0;i<5;i++{
  rb:=httptest.NewRequest("GET","/air-api/whoami",nil)
  rb.RemoteAddr=ip
  rb.SetBasicAuth("admin","bad-pass")
  wb:=httptest.NewRecorder();h.ServeHTTP(wb,rb)
  if wb.Code!=401{t.Fatalf("expected 401 before lock at #%d, got %d",i,wb.Code)}
 }
 rLock:=httptest.NewRequest("GET","/air-api/whoami",nil)
 rLock.RemoteAddr=ip
 rLock.SetBasicAuth("admin","test-password")
 wLock:=httptest.NewRecorder();h.ServeHTTP(wLock,rLock)
 if wLock.Code!=429{t.Fatalf("expected 429 when locked, got %d",wLock.Code)}
}

func TestATEngineValidationAndXrayIPv4Only(t *testing.T){
 h:=portalHandler(credentials{"admin","test-password"},"http://127.0.0.1:1","")
 // 空频段集合应被拦截（400）
 rBand:=httptest.NewRequest("POST","/api/set/band/lock",strings.NewReader(`{"N41":false}`))
 rBand.SetBasicAuth("admin","test-password")
 wBand:=httptest.NewRecorder();h.ServeHTTP(wBand,rBand)
 if wBand.Code!=200 || !strings.Contains(wBand.Body.String(),`"Code":400`){
  t.Fatalf("expected Code 400 for empty band lock, got %d %s",wBand.Code,wBand.Body.String())
 }
 // 非数字锁小区参数应被拦截（400）
 rSt:=httptest.NewRequest("POST","/api/set/station/lock",strings.NewReader(`{"Technology":"nr","ARFCN":"abc","PCI":"12"}`))
 rSt.SetBasicAuth("admin","test-password")
 wSt:=httptest.NewRecorder();h.ServeHTTP(wSt,rSt)
 if wSt.Code!=200 || !strings.Contains(wSt.Body.String(),`"Code":400`){
  t.Fatalf("expected Code 400 for invalid ARFCN, got %d %s",wSt.Code,wSt.Body.String())
 }
 // 验证 sing-box redirect-in 与 dns-in 在默认 reject 模式下显式绑定 0.0.0.0 避免 IPv6 公网暴露
 cfg:=buildSingBoxConfig(&ParsedOutbound{Config:map[string]interface{}{"tag":"proxy","type":"direct"}},"bypass_cn",nil,false)
 inbounds,ok:=cfg["inbounds"].([]map[string]interface{})
 if !ok || len(inbounds)<2{t.Fatalf("unexpected inbounds")}
 for _,inb:=range inbounds{
  if inb["tag"]=="redirect-in" || inb["tag"]=="dns-in"{
   if inb["listen"]!="0.0.0.0"{t.Fatalf("%v listen expected 0.0.0.0, got %v",inb["tag"],inb["listen"])}
  }
 }
}

func TestBandMaskCodecMatchesOfficial8080(t *testing.T){
 nums,ok:=parseSplbandNums("+SPLBAND: 0,482,0,149,0\r\nOK\r\n")
 if !ok || len(nums)<4 || nums[1]!=482 || nums[3]!=149{
  t.Fatalf("unexpected parseSplbandNums: %v %v",nums,ok)
 }
 bands:=map[string]bool{}
 decodeLteMask(nums[1],nums[3],bands)
 if !bands["TDD_41"] || !bands["TDD_34"] || !bands["FDD_01"] || !bands["FDD_08"] || bands["FDD_28"] || bands["FDD_02"]{
  t.Fatalf("unexpected lte decode: %+v",bands)
 }
 decodeNrMask(0x201,0x110,bands)
 if !bands["N28"] || !bands["N01"] || !bands["N41"] || !bands["N78"] || bands["N77"] || bands["N79"]{
  t.Fatalf("unexpected nr decode: %+v",bands)
 }
 body:=make(map[string]interface{},len(bands))
 for k,v:=range bands{body[k]=v}
 tdd,fdd,nr0,nr2,enabled:=encodeBandMasks(body)
 if tdd!=482 || fdd!=149 || nr0!=0x201 || nr2!=0x110 || enabled==0{
  t.Fatalf("roundtrip mismatch: tdd=%d fdd=%d nr0=%#x nr2=%#x enabled=%d",tdd,fdd,nr0,nr2,enabled)
 }
}

func TestRedirectAntiLoopAndStaticGzip(t *testing.T){
 // 1. 验证 sing-box 配置包含 redirect-in 防回环阻断铁闸，且第 0 条仍是 dns-in hijack-dns
 sbCfg:=buildSingBoxConfig(&ParsedOutbound{Config:map[string]interface{}{"tag":"proxy","type":"direct"}},"bypass_cn",nil,false)
 routeMap,_:=sbCfg["route"].(map[string]interface{})
 sbRules,_:=routeMap["rules"].([]map[string]interface{})
 if len(sbRules)<3 || sbRules[0]["action"]!="hijack-dns"{
  t.Fatalf("expected first sing-box rule hijack-dns, got %+v",sbRules)
 }
 foundLoopReject:=false
 for _,rl:=range sbRules{
  if rl["action"]=="reject"{
   if inbs,ok:=rl["inbound"].([]string);ok && len(inbs)==1 && inbs[0]=="redirect-in"{
    foundLoopReject=true
   }
  }
 }
 if !foundLoopReject{t.Fatalf("missing sing-box redirect-in anti-loop reject rule")}

 // 2. 验证 Xray 配置包含 transparent-tcp 防回环 block 规则
 xrCfg:=buildXrayConfig(&ParsedOutbound{XrayConfig:map[string]interface{}{"tag":"proxy","protocol":"freedom"}},"bypass_cn",nil,false)
 xrRouting,_:=xrCfg["routing"].(map[string]interface{})
 xrRules,_:=xrRouting["rules"].([]map[string]interface{})
 foundXrBlock:=false
 for _,rl:=range xrRules{
  if rl["outboundTag"]=="block"{
   if inbs,ok:=rl["inboundTag"].([]string);ok && len(inbs)==1 && inbs[0]=="transparent-tcp"{
    foundXrBlock=true
   }
  }
 }
 if !foundXrBlock{t.Fatalf("missing xray transparent-tcp anti-loop block rule")}

 // 3. 验证内嵌静态资源透明 Gzip 压缩与带版本号强缓存头
 req:=httptest.NewRequest("GET","/air-proxy.js?v=6.7",nil)
 req.Header.Set("Accept-Encoding","gzip, deflate")
 rec:=httptest.NewRecorder()
 serveEmbeddedStatic(rec,req)
 if rec.Code!=200{t.Fatalf("expected 200, got %d",rec.Code)}
 if rec.Header().Get("Content-Encoding")!="gzip"{
  t.Fatalf("expected Content-Encoding=gzip, got %q",rec.Header().Get("Content-Encoding"))
 }
 if !strings.Contains(rec.Header().Get("Cache-Control"),"max-age=604800"){
  t.Fatalf("expected versioned asset long cache, got %q",rec.Header().Get("Cache-Control"))
 }
 gzr,err:=gzip.NewReader(rec.Body)
 if err!=nil{t.Fatalf("gzip reader failed: %v",err)}
 defer gzr.Close()
 plain,err:=io.ReadAll(gzr)
 if err!=nil || !strings.Contains(string(plain),"patchRenderedNodesInPlace"){
  t.Fatalf("decompressed content mismatch, err=%v len=%d",err,len(plain))
 }
}

func TestProxyAuditFixes(t *testing.T){
 // 1. 验证 global 模式下开启 DnsTunnel 不强制中国域名后缀走 dns-cn，而 bypass_cn 模式会走 dns-cn
 stub:=&ParsedOutbound{Server:"1.2.3.4",Config:map[string]interface{}{"tag":"proxy","type":"direct"}}
 hasCNDNSRule:=func(cfg map[string]interface{})bool{
  dnsCfg,_:=cfg["dns"].(map[string]interface{})
  rules,_:=dnsCfg["rules"].([]map[string]interface{})
  for _,rl:=range rules{
   if rl["server"]=="dns-cn"{
    if _,ok:=rl["domain_suffix"];ok{return true}
   }
  }
  return false
 }
 if hasCNDNSRule(buildSingBoxConfig(stub,"global",nil,true)){
  t.Fatalf("global mode with DnsTunnel should not force China domain_suffix onto dns-cn")
 }
 if !hasCNDNSRule(buildSingBoxConfig(stub,"bypass_cn",nil,true)){
  t.Fatalf("bypass_cn mode with DnsTunnel must route China domain_suffix to dns-cn")
 }

 // 2. 验证 writeFileAtomic 原子写入且无残留 .tmp 文件
 tmpDir:=t.TempDir()
 target:=filepath.Join(tmpDir,"state.json")
 if err:=writeFileAtomic(target,[]byte(`{"ok":1}`),0600);err!=nil{
  t.Fatalf("writeFileAtomic failed: %v",err)
 }
 if b,err:=os.ReadFile(target);err!=nil || string(b)!=`{"ok":1}`{
  t.Fatalf("unexpected written content: %q err=%v",string(b),err)
 }
 if _,err:=os.Stat(target+".tmp");!os.IsNotExist(err){
  t.Fatalf("unexpected leftover temp file")
 }

 // 3. 验证 proxy_iptables.sh 使用 RETURN 计数且 start 时不清空 AIR_PROXY_BYPASS
 shBytes,err:=os.ReadFile("proxy_iptables.sh")
 if err!=nil{t.Fatalf("read proxy_iptables.sh failed: %v",err)}
 shText:=string(shBytes)
 if !strings.Contains(shText,"AIR_PROXY_STATS -p tcp --dport 12345 -j RETURN"){
  t.Fatalf("expected AIR_PROXY_STATS to use -j RETURN")
 }
 startIdx:=strings.Index(shText,"  start)")
 stopIdx:=strings.Index(shText,"  stop)")
 if startIdx<0 || stopIdx<=startIdx{t.Fatalf("missing start/stop block")}
 startSec:=shText[startIdx:stopIdx]
 if strings.Contains(startSec,"-F AIR_PROXY_BYPASS"){
  t.Fatalf("start section must not flush AIR_PROXY_BYPASS")
 }
}
