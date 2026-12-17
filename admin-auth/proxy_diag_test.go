package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
	"time"
)

func TestWriteFileAtomicAndLogSanitize(t *testing.T) {
	tmpDir := t.TempDir()
	target := filepath.Join(tmpDir, "config.json")
	if err := writeFileAtomic(target, []byte(`{"secret":"v"}`), 0600); err != nil {
		t.Fatalf("writeFileAtomic initial write failed: %v", err)
	}
	if err := writeFileAtomic(target, []byte(`{"secret":"v2"}`), 0600); err != nil {
		t.Fatalf("writeFileAtomic overwrite failed: %v", err)
	}
	if _, err := os.Stat(target + ".tmp"); !os.IsNotExist(err) {
		t.Fatalf("expected no .tmp leftover file")
	}
	b, err := os.ReadFile(target)
	if err != nil || string(b) != `{"secret":"v2"}` {
		t.Fatalf("unexpected content: %q err=%v", string(b), err)
	}
	if runtime.GOOS != "windows" {
		st, err := os.Stat(target)
		if err != nil {
			t.Fatalf("stat failed: %v", err)
		}
		if st.Mode().Perm() != 0600 {
			t.Fatalf("expected 0600 perm, got %o", st.Mode().Perm())
		}
	}

	raw := `user=alice password=mysecretpass token=abc12345 Authorization: Bearer xyz789 link=vless://uuid-here@example.com:443?sni=a#b {"uuid":"1111-2222"}`
	clean := sanitizeLogLine(raw)
	for _, leak := range []string{"mysecretpass", "abc12345", "xyz789", "uuid-here", "1111-2222"} {
		if strings.Contains(clean, leak) {
			t.Fatalf("sanitizeLogLine leaked %q in %q", leak, clean)
		}
	}
}

func TestReadTailLinesTruncationAndLogsHTTP(t *testing.T) {
	tmpDir := t.TempDir()
	logPath := filepath.Join(tmpDir, "gw.log")
	var sb strings.Builder
	for i := 1; i <= 40; i++ {
		sb.WriteString("2026/12/09 10:00:00 line_")
		sb.WriteString(strings.Repeat("x", 40))
		sb.WriteString("_num_")
		if i < 10 {
			sb.WriteByte('0')
		}
		sb.WriteString(string(rune('0' + i/10)))
		sb.WriteString(string(rune('0' + i%10)))
		if i == 39 {
			sb.WriteString(" password=supersecret")
		}
		sb.WriteByte('\n')
	}
	if err := os.WriteFile(logPath, []byte(sb.String()), 0644); err != nil {
		t.Fatalf("write test log failed: %v", err)
	}

	lines, sz, err := readTailLines(logPath, 600, 5)
	if err != nil || sz <= 0 {
		t.Fatalf("readTailLines failed: err=%v sz=%d", err, sz)
	}
	if len(lines) != 5 {
		t.Fatalf("expected 5 tail lines, got %d", len(lines))
	}
	if strings.Contains(strings.Join(lines, "\n"), "supersecret") {
		t.Fatalf("expected tail lines to be sanitized")
	}

	origGw := diagLogSourceFiles["gateway"]
	diagLogSourceFiles["gateway"] = logPath
	defer func() { diagLogSourceFiles["gateway"] = origGw }()

	reqBad := httptest.NewRequest(http.MethodGet, "/air-api/proxy/logs?source=etc_passwd", nil)
	recBad := httptest.NewRecorder()
	proxyService.ServeHTTP(recBad, reqBad)
	if recBad.Code != http.StatusBadRequest {
		t.Fatalf("expected 400 for invalid log source, got %d", recBad.Code)
	}

	reqOk := httptest.NewRequest(http.MethodGet, "/air-api/proxy/logs?source=gateway&lines=20", nil)
	recOk := httptest.NewRecorder()
	proxyService.ServeHTTP(recOk, reqOk)
	if recOk.Code != http.StatusOK {
		t.Fatalf("expected 200 for valid gateway log, got %d: %s", recOk.Code, recOk.Body.String())
	}
	var payload map[string]interface{}
	if err := json.Unmarshal(recOk.Body.Bytes(), &payload); err != nil {
		t.Fatalf("decode logs response failed: %v", err)
	}
	if ok, _ := payload["ok"].(bool); !ok {
		t.Fatalf("expected ok=true in logs response: %v", payload)
	}
}

func TestDiagHTTPAndVisitorForbidden(t *testing.T) {
	// 1. 访客角色访问 /air-api/proxy/diag 与 /logs 必须被鉴权拦截为 403
	h := portalHandler(credentials{Username: "admin", Password: "secret"}, "http://127.0.0.1:1", "")
	for _, ep := range []string{"/air-api/proxy/diag", "/air-api/proxy/logs?source=gateway"} {
		req := httptest.NewRequest(http.MethodGet, ep, nil)
		req.Host = "192.168.0.1"
		req.AddCookie(&http.Cookie{
			Name:  sessionName,
			Value: sessionToken(time.Now().Add(time.Hour), roleVisitor),
		})
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, req)
		if rec.Code != http.StatusForbidden {
			t.Fatalf("visitor access to %s expected 403, got %d", ep, rec.Code)
		}
	}

	// 2. 非网络测试校验响应结构、10 节点拓扑字段、以及 ?node= 单节点测速与非法参数拦截
	req := httptest.NewRequest(http.MethodGet, "/air-api/proxy/diag", nil)
	rec := httptest.NewRecorder()
	proxyService.ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200 from handleDiagHTTP, got %d", rec.Code)
	}
	var resp DiagResponse
	if err := json.Unmarshal(rec.Body.Bytes(), &resp); err != nil {
		t.Fatalf("unmarshal DiagResponse failed: %v", err)
	}
	if !resp.OK || len(resp.Checks) != 10 {
		t.Fatalf("expected OK=true and 10 diag checks, got OK=%v len=%d", resp.OK, len(resp.Checks))
	}
	for _, c := range resp.Checks {
		if c.Kind == "local" && c.MS != 0 {
			t.Fatalf("local diag item %q must omit MS, got %d", c.ID, c.MS)
		}
	}

	reqSingle := httptest.NewRequest(http.MethodGet, "/air-api/proxy/diag?node=wan", nil)
	recSingle := httptest.NewRecorder()
	proxyService.ServeHTTP(recSingle, reqSingle)
	if recSingle.Code != http.StatusOK {
		t.Fatalf("expected 200 from single node diag, got %d", recSingle.Code)
	}
	var singleResp struct {
		OK   bool          `json:"ok"`
		Node string        `json:"node"`
		Item DiagCheckItem `json:"item"`
	}
	if err := json.Unmarshal(recSingle.Body.Bytes(), &singleResp); err != nil || !singleResp.OK || singleResp.Item.ID != "wan" {
		t.Fatalf("unexpected single node diag response: err=%v body=%s", err, recSingle.Body.String())
	}

	reqBadNode := httptest.NewRequest(http.MethodGet, "/air-api/proxy/diag?node=not_exist", nil)
	recBadNode := httptest.NewRecorder()
	proxyService.ServeHTTP(recBadNode, reqBadNode)
	if recBadNode.Code != http.StatusBadRequest {
		t.Fatalf("expected 400 for invalid diag node, got %d", recBadNode.Code)
	}
}

func TestHardeningScriptsAndEmbeddedDiagUI(t *testing.T) {
	iptBytes, err := os.ReadFile("proxy_iptables.sh")
	if err != nil {
		t.Fatalf("read proxy_iptables.sh failed: %v", err)
	}
	ipt := string(iptBytes)
	if !strings.Contains(ipt, "AIR_PROXY_FWD") {
		t.Fatalf("expected AIR_PROXY_FWD chain in proxy_iptables.sh")
	}
	startIdx := strings.Index(ipt, "  start)")
	stopIdx := strings.Index(ipt, "  stop)")
	if startIdx < 0 || stopIdx <= startIdx {
		t.Fatalf("missing start/stop block in proxy_iptables.sh")
	}
	if strings.Contains(ipt[startIdx:stopIdx], "-F AIR_PROXY_FWD") {
		t.Fatalf("start section must preserve single-device rules in AIR_PROXY_FWD")
	}

	supBytes, err := os.ReadFile("supervise.sh")
	if err != nil {
		t.Fatalf("read supervise.sh failed: %v", err)
	}
	sup := string(supBytes)
	for _, must := range []string{"check_gateway_health", "check_proxy_fail_open", "-gt 512", "ip6tables", "AIR_LOCAL_DNS"} {
		if !strings.Contains(sup, must) {
			t.Fatalf("supervise.sh missing %q", must)
		}
	}
	startBytes, err := os.ReadFile("start.sh")
	if err != nil {
		t.Fatalf("read start.sh failed: %v", err)
	}
	if !strings.Contains(string(startBytes), "AIR_WAN_GUARD") {
		t.Fatalf("start.sh missing AIR_WAN_GUARD chain")
	}

	htmlBytes, err := embeddedSubFS.Open("index.html")
	if err != nil {
		t.Fatalf("open embedded index.html failed: %v", err)
	}
	_ = htmlBytes.Close()
	rawHTML, err := os.ReadFile("webui/index.html")
	if err != nil {
		t.Fatalf("read webui/index.html failed: %v", err)
	}
	for _, must := range []string{`data-view="diag"`, `id="proxy-diag-card"`, `air-proxy.css?v=6.9`, `air-ui.js?v=3.4`, `diag-snap-disk`} {
		if !strings.Contains(string(rawHTML), must) {
			t.Fatalf("index.html missing %q", must)
		}
	}
	if strings.Contains(string(rawHTML), "12345 回环") {
		t.Fatalf("index.html should not contain legacy loopback metric")
	}
	diagSrc, err := os.ReadFile("proxy_diag.go")
	if err != nil {
		t.Fatalf("read proxy_diag.go failed: %v", err)
	}
	if !strings.Contains(string(diagSrc), `"-w", "5"`) {
		t.Fatalf("proxy_diag.go firewall check must pass -w 5 lock flag")
	}
	rawJS, err := os.ReadFile("webui/air-proxy.js")
	if err != nil {
		t.Fatalf("read webui/air-proxy.js failed: %v", err)
	}
	if !strings.Contains(string(rawJS), `'/air-api/proxy/diag'`) || !strings.Contains(string(rawJS), `'diag'`) {
		t.Fatalf("air-proxy.js missing diag view integration")
	}
}
