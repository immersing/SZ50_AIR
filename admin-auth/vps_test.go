package main

import (
	"bytes"
	"encoding/json"
	"net/http/httptest"
	"path/filepath"
	"testing"
)

func TestVPSConfigAndWhitelist(t *testing.T) {
	tmp := t.TempDir()
	mgr := &vpsService{cfgPath: filepath.Join(tmp, "vps.json")}

	// 1. Save config
	body := `{"name":"Korea-Node","host":"20.214.136.146","ssh_port":22,"proxy_port":443,"username":"azureuser","password":"secret123"}`
	req := httptest.NewRequest("POST", "/air-api/vps/config", bytes.NewBufferString(body))
	w := httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 saving vps config, got %d: %s", w.Code, w.Body.String())
	}

	// 2. GET must mask password
	req = httptest.NewRequest("GET", "/air-api/vps/config", nil)
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	var resp map[string]interface{}
	if err := json.Unmarshal(w.Body.Bytes(), &resp); err != nil {
		t.Fatalf("invalid json: %v", err)
	}
	if resp["has_password"] != true {
		t.Errorf("expected has_password=true, got %v", resp["has_password"])
	}
	if _, leaked := resp["password"]; leaked {
		t.Errorf("password must never be returned in GET /config")
	}

	// 3. Updating host with blank password preserves existing password
	req = httptest.NewRequest("POST", "/air-api/vps/config", bytes.NewBufferString(`{"host":"1.2.3.4"}`))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 updating host, got %d", w.Code)
	}
	if mgr.cfg.Password != "secret123" || mgr.cfg.Host != "1.2.3.4" {
		t.Errorf("expected password preserved and host updated, got host=%s pwd=%s", mgr.cfg.Host, mgr.cfg.Password)
	}

	// 4. Unknown action must be rejected
	req = httptest.NewRequest("POST", "/air-api/vps/exec", bytes.NewBufferString(`{"action":"rm_rf"}`))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 400 {
		t.Errorf("expected 400 for invalid action, got %d", w.Code)
	}

	// 5. ANSI & share link extraction
	raw := "\x1b[4;41mvless://abc@20.214.136.146:443?sni=www.microsoft.com#test\x1b[0m"
	clean := stripANSI(raw)
	link := shareLinkRe.FindString(clean)
	if link != "vless://abc@20.214.136.146:443?sni=www.microsoft.com#test" {
		t.Errorf("unexpected extracted link: %s", link)
	}

	// 6. New actions & SNI whitelist validation
	for _, act := range []string{"singbox_log", "sys_resources"} {
		if _, _, _, err := resolveVPSAction(act); err != nil {
			t.Errorf("expected valid action %s, got err: %v", act, err)
		}
	}
	if _, err := buildSwitchSNICommand("cloudflare.com"); err != nil {
		t.Errorf("expected cloudflare.com allowed, got %v", err)
	}
	if _, err := buildSwitchSNICommand("evil.com; rm -rf /"); err == nil {
		t.Errorf("expected injection SNI to be rejected")
	}
}
