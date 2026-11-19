package main

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestRouterConfigValidation(t *testing.T) {
	s := &routerService{config: defaultRouterConfig()}
	cases := []struct {
		name string
		edit func(*RouterConfig)
		ok   bool
	}{
		{name: "valid", edit: func(*RouterConfig) {}, ok: true},
		{name: "invalid mode", edit: func(c *RouterConfig) { c.Mode = "bridge" }},
		{name: "invalid wan", edit: func(c *RouterConfig) { c.WAN = "eth0; rm" }},
		{name: "invalid lan address", edit: func(c *RouterConfig) { c.LANAddr = "bad" }},
		{name: "prefix out of range", edit: func(c *RouterConfig) { c.LANPrefix = 31 }},
		{name: "dhcp outside lan", edit: func(c *RouterConfig) { c.DHCPStart = "10.0.0.100" }},
		{name: "dhcp reversed", edit: func(c *RouterConfig) { c.DHCPStart = "192.168.0.200"; c.DHCPEnd = "192.168.0.100" }},
		{name: "dhcp includes gateway", edit: func(c *RouterConfig) { c.DHCPStart = "192.168.0.1"; c.DHCPEnd = "192.168.0.200" }},
		{name: "dns wrong listen", edit: func(c *RouterConfig) { c.DNSListen = "127.0.0.1:53" }},
		{name: "proxy without nat", edit: func(c *RouterConfig) { c.ProxyEnabled = true; c.NAT = false }},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			cfg := defaultRouterConfig()
			tc.edit(&cfg)
			err := s.validateLocked(cfg)
			if tc.ok && err != nil {
				t.Fatalf("expected valid config, got %v", err)
			}
			if !tc.ok && err == nil {
				t.Fatal("expected validation error")
			}
		})
	}
}

func TestRouterAtomicConfigPersistence(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "router.json")
	s := &routerService{configPath: path}
	cfg := defaultRouterConfig()
	cfg.Version = 2

	if err := s.writeConfigLocked(cfg); err != nil {
		t.Fatalf("write config: %v", err)
	}
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatalf("read config: %v", err)
	}
	var got RouterConfig
	if err := json.Unmarshal(data, &got); err != nil {
		t.Fatalf("decode config: %v", err)
	}
	if got.Version != 2 || got.LANAddr != "192.168.0.1" {
		t.Fatalf("unexpected config: %+v", got)
	}

	cfg.Version = 3
	if err := s.writeConfigLocked(cfg); err != nil {
		t.Fatalf("second write: %v", err)
	}
	backup, err := os.ReadFile(path + ".bak")
	if err != nil {
		t.Fatalf("read backup: %v", err)
	}
	if !strings.Contains(string(backup), `"version": 2`) {
		t.Fatalf("backup should contain previous version: %s", backup)
	}
}

func TestRouterHTTPValidationAndRollbackBoundary(t *testing.T) {
	dir := t.TempDir()
	s := &routerService{
		configPath: filepath.Join(dir, "router.json"),
		config:     defaultRouterConfig(),
		run: func(name string, args ...string) (string, error) {
			return "", nil
		},
	}
	req := httptest.NewRequest(http.MethodPut, "/air-api/router", strings.NewReader(`{"mode":"bridge"}`))
	rec := httptest.NewRecorder()
	s.ServeHTTP(rec, req)
	if rec.Code != http.StatusBadRequest {
		t.Fatalf("expected 400, got %d", rec.Code)
	}
	var response map[string]interface{}
	if err := json.NewDecoder(rec.Body).Decode(&response); err != nil {
		t.Fatal(err)
	}
	if response["ok"] != false || response["code"] == nil {
		t.Fatalf("unexpected error response: %v", response)
	}

	req = httptest.NewRequest(http.MethodGet, "/air-api/router/dhcp/leases", nil)
	rec = httptest.NewRecorder()
	s.ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", rec.Code)
	}

	body, _ := json.Marshal(defaultRouterConfig())
	req = httptest.NewRequest(http.MethodPost, "/air-api/router/rollback", bytes.NewReader(body))
	rec = httptest.NewRecorder()
	s.ServeHTTP(rec, req)
	if rec.Code != http.StatusBadRequest {
		t.Fatalf("rollback without backup should return 400, got %d", rec.Code)
	}
}
