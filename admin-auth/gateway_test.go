package main
import("io";"net/http";"net/http/httptest";"strings";"testing")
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
