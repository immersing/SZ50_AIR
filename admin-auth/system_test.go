package main

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
)

func TestSystemSFP(t *testing.T) {
	tempDir := t.TempDir()
	systemManager.configFile = filepath.Join(tempDir, "sfp_test.json")
	systemManager.modeFile = filepath.Join(tempDir, "mode_test.json")

	// 1. Initial GET
	req := httptest.NewRequest(http.MethodGet, "/air-api/system/sfp", nil)
	rec := httptest.NewRecorder()
	systemManager.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", rec.Code)
	}

	var res map[string]interface{}
	if err := json.NewDecoder(rec.Body).Decode(&res); err != nil {
		t.Fatalf("decode err: %v", err)
	}
	if res["ok"] != true {
		t.Fatalf("expected ok true, got %v", res)
	}

	// 2. Set SFP to enabled (true)
	body, _ := json.Marshal(map[string]bool{"enabled": true})
	req2 := httptest.NewRequest(http.MethodPost, "/air-api/system/sfp", bytes.NewReader(body))
	rec2 := httptest.NewRecorder()
	systemManager.ServeHTTP(rec2, req2)

	if rec2.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", rec2.Code)
	}
	if !systemManager.isSFPEnabled() {
		t.Fatalf("expected isSFPEnabled to be true")
	}

	// 3. Set SFP to disabled (false)
	body3, _ := json.Marshal(map[string]bool{"enabled": false})
	req3 := httptest.NewRequest(http.MethodPost, "/air-api/system/sfp", bytes.NewReader(body3))
	rec3 := httptest.NewRecorder()
	systemManager.ServeHTTP(rec3, req3)

	if rec3.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", rec3.Code)
	}
	if systemManager.isSFPEnabled() {
		t.Fatalf("expected isSFPEnabled to be false")
	}

	// 4. Verify config file was written
	data, err := os.ReadFile(systemManager.configFile)
	if err != nil {
		t.Fatalf("cannot read config file: %v", err)
	}
	var cfg sfpConfig
	if err := json.Unmarshal(data, &cfg); err != nil || cfg.Enabled != false {
		t.Fatalf("unexpected config content: %s", string(data))
	}
}

func TestSystemModes(t *testing.T) {
	tempDir := t.TempDir()
	systemManager.configFile = filepath.Join(tempDir, "sfp_test.json")
	systemManager.modeFile = filepath.Join(tempDir, "mode_test.json")
	systemManager.runCmd = func(name string, args ...string) (string, error) {
		return "OK", nil
	}

	// 1. Initial Mode GET
	req := httptest.NewRequest(http.MethodGet, "/air-api/system/mode", nil)
	rec := httptest.NewRecorder()
	systemManager.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", rec.Code)
	}

	var res map[string]interface{}
	if err := json.NewDecoder(rec.Body).Decode(&res); err != nil {
		t.Fatalf("decode err: %v", err)
	}
	if res["mode"] != string(ModeNormal) {
		t.Fatalf("expected default mode normal, got %v", res["mode"])
	}

	// 2. Set to ModeDownload
	body, _ := json.Marshal(map[string]string{"mode": string(ModeDownload)})
	req2 := httptest.NewRequest(http.MethodPost, "/air-api/system/mode", bytes.NewReader(body))
	rec2 := httptest.NewRecorder()
	systemManager.ServeHTTP(rec2, req2)

	if rec2.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", rec2.Code)
	}
	if systemManager.getMode() != ModeDownload {
		t.Fatalf("expected mode download, got %v", systemManager.getMode())
	}

	// 3. Set to ModeGame
	bodyGame, _ := json.Marshal(map[string]string{"mode": string(ModeGame)})
	reqGame := httptest.NewRequest(http.MethodPost, "/air-api/system/mode", bytes.NewReader(bodyGame))
	recGame := httptest.NewRecorder()
	systemManager.ServeHTTP(recGame, reqGame)

	if recGame.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", recGame.Code)
	}
	if systemManager.getMode() != ModeGame {
		t.Fatalf("expected mode game, got %v", systemManager.getMode())
	}

	// 4. Set to ModeEco
	bodyEco, _ := json.Marshal(map[string]string{"mode": string(ModeEco)})
	reqEco := httptest.NewRequest(http.MethodPost, "/air-api/system/mode", bytes.NewReader(bodyEco))
	recEco := httptest.NewRecorder()
	systemManager.ServeHTTP(recEco, reqEco)

	if recEco.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", recEco.Code)
	}
	if systemManager.getMode() != ModeEco {
		t.Fatalf("expected mode eco, got %v", systemManager.getMode())
	}

	// 5. Restore ModeNormal
	bodyNorm, _ := json.Marshal(map[string]string{"mode": string(ModeNormal)})
	reqNorm := httptest.NewRequest(http.MethodPost, "/air-api/system/mode", bytes.NewReader(bodyNorm))
	recNorm := httptest.NewRecorder()
	systemManager.ServeHTTP(recNorm, reqNorm)

	if recNorm.Code != http.StatusOK {
		t.Fatalf("expected 200, got %d", recNorm.Code)
	}
	if systemManager.getMode() != ModeNormal {
		t.Fatalf("expected mode normal, got %v", systemManager.getMode())
	}
}
