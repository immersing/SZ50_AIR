package main

import (
 "io"
 "net/http"
 "net/http/cookiejar"
 "net/http/httptest"
 "strings"
 "testing"
 "time"
)

func TestSingleLoginAcrossPorts(t *testing.T) {
 upstream:=httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter,r *http.Request){
  if _,err:=r.Cookie(sessionName);err==nil{t.Error("session leaked to backend")}
  w.Write([]byte("ok"))
 }));defer upstream.Close()
 c:=credentials{"admin","test-password"}
 first:=httptest.NewServer(authHandler(c,upstream.URL,""));defer first.Close()
 second:=httptest.NewServer(authHandler(c,upstream.URL,""));defer second.Close()
 jar,_:=cookiejar.New(nil)
 client:=&http.Client{Jar:jar}
 login,_:=http.NewRequest("GET",first.URL+"/",nil)
 login.SetBasicAuth(c.Username,c.Password)
 response,err:=client.Do(login);if err!=nil{t.Fatal(err)}
 io.Copy(io.Discard,response.Body);response.Body.Close()
 if response.StatusCode!=200{t.Fatal(response.Status)}
 cookies:=response.Cookies()
 if len(cookies)!=1 || !cookies[0].HttpOnly || cookies[0].SameSite!=http.SameSiteStrictMode || cookies[0].Path!="/" || cookies[0].Domain!="" {t.Fatal("unsafe session cookie settings")}
 response,err=client.Get(second.URL+"/");if err!=nil{t.Fatal(err)}
 defer response.Body.Close()
 if response.StatusCode!=200{t.Fatalf("second port required another login: %d",response.StatusCode)}
}

func TestRejectInvalidSessions(t *testing.T){
 h:=authHandler(credentials{"admin","test-password"},"http://127.0.0.1:1","")
 for _,value:=range []string{"invalid",sessionToken(time.Now().Add(-time.Minute),roleAdmin),sessionToken(time.Now().Add(24*time.Hour),roleAdmin),sessionToken(time.Now().Add(time.Hour),roleAdmin)+"x"}{
  r:=httptest.NewRequest("GET","/",nil);r.AddCookie(&http.Cookie{Name:sessionName,Value:value})
  w:=httptest.NewRecorder();h.ServeHTTP(w,r)
  if w.Code!=401{t.Fatalf("invalid session accepted: %d",w.Code)}
 }
 r:=httptest.NewRequest("GET","/",nil);r.AddCookie(&http.Cookie{Name:sessionName,Value:sessionToken(time.Now().Add(time.Hour),roleAdmin)});r.Header.Set("Origin","http://foreign.invalid")
 w:=httptest.NewRecorder();h.ServeHTTP(w,r)
 if w.Code!=403{t.Fatal("cross-site session accepted")}
 if strings.Contains(w.Header().Get("Set-Cookie"),sessionName){t.Fatal("session issued on rejection")}
}

// 访客 = 只读：写方法一律 403，几个敏感只读接口也不放行；管理员不受这套规则影响
func TestVisitorIsReadOnly(t *testing.T){
 h:=authHandler(credentials{"admin","test-password"},"http://127.0.0.1:1","")
 do:=func(method,path,role string) int {
  r:=httptest.NewRequest(method,path,nil)
  r.AddCookie(&http.Cookie{Name:sessionName,Value:sessionToken(time.Now().Add(time.Hour),role)})
  w:=httptest.NewRecorder();h.ServeHTTP(w,r)
  return w.Code
 }
 if code:=do("GET","/air-api/whoami",roleVisitor);code!=200{t.Fatalf("访客只读请求应放行: %d",code)}
 if code:=do("POST","/air-api/wifi/channel",roleVisitor);code!=403{t.Fatalf("访客写操作应被拒: %d",code)}
 if code:=do("DELETE","/air-api/speedtest",roleVisitor);code!=403{t.Fatalf("访客 DELETE 应被拒: %d",code)}
 if code:=do("GET","/air-api/proxy/nodes",roleVisitor);code!=403{t.Fatalf("访客读代理信息应被拒: %d",code)}
 if code:=do("GET","/api/get/network",roleVisitor);code==403{t.Fatalf("访客读网络概览不该被拒 403: %d",code)}
 if code:=do("POST","/api/set/station/lock",roleVisitor);code!=403{t.Fatalf("访客写 8080 原生 API 应被拒: %d",code)}
 if code:=do("GET","/api/exec/atcmd",roleVisitor);code!=403{t.Fatalf("访客读 AT 接口应被拒: %d",code)}
 if code:=do("GET","/air-api/traffic",roleVisitor);code!=403{t.Fatalf("访客读流量接口应被拒: %d",code)}
 if code:=do("GET","/air-api/devices",roleVisitor);code!=403{t.Fatalf("访客读设备列表应被拒: %d",code)}
 if code:=do("GET","/air-api/router",roleVisitor);code!=200{t.Fatalf("访客读路由状态应放行: %d",code)}
 if code:=do("PUT","/air-api/router",roleVisitor);code!=403{t.Fatalf("访客写路由配置应被拒: %d",code)}
 if code:=do("GET","/air-api/whoami",roleAdmin);code!=200{t.Fatalf("管理员应放行: %d",code)}
 if code:=do("POST","/air-api/wifi/channel",roleAdmin);code==403{t.Fatal("管理员不该被访客规则拦到")}
}
