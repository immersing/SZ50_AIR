package main

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"testing"
	"time"
)

func TestParseVLESS(t *testing.T) {
	link := "vless://a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d@hk.example.com:443?type=ws&security=tls&path=%2Fvless-ws&sni=hk.example.com#HongKong-01"
	out, err := parseProxyLink(link)
	if err != nil {
		t.Fatalf("parseVLESS failed: %v", err)
	}
	if out.Protocol != "vless" {
		t.Errorf("expected vless, got %s", out.Protocol)
	}
	if out.Server != "hk.example.com" {
		t.Errorf("expected hk.example.com, got %s", out.Server)
	}
	if out.Port != 443 {
		t.Errorf("expected 443, got %d", out.Port)
	}
	if out.Name != "HongKong-01" {
		t.Errorf("expected HongKong-01, got %s", out.Name)
	}

	cfg := buildSingBoxConfig(out, "bypass_cn", nil, true)
	inbounds := cfg["inbounds"].([]map[string]interface{})
	if len(inbounds) != 3 {
		t.Errorf("expected 3 inbounds (redirect-in, dns-in, mixed-in), got %d", len(inbounds))
	}

	inboundPort := map[string]int{}
	for _, ib := range inbounds {
		if tag, ok := ib["tag"].(string); ok {
			if p, ok := ib["listen_port"].(int); ok {
				inboundPort[tag] = p
			}
		}
	}
	if inboundPort["redirect-in"] != proxyTCPPort {
		t.Errorf("expected redirect-in on port %d, got %d", proxyTCPPort, inboundPort["redirect-in"])
	}
	if inboundPort["dns-in"] != proxyDNSPort {
		t.Errorf("expected dns-in on port %d, got %d", proxyDNSPort, inboundPort["dns-in"])
	}
	if inboundPort["mixed-in"] != proxySOCKSPort {
		t.Errorf("expected mixed-in on port %d, got %d", proxySOCKSPort, inboundPort["mixed-in"])
	}

	routeCfg := cfg["route"].(map[string]interface{})
	rules := routeCfg["rules"].([]map[string]interface{})
	if len(rules) < 7 {
		t.Errorf("expected at least 7 route rules in bypass_cn mode, got %d", len(rules))
	}
	// 嗅探与 DNS 劫持必须在 route.rules 顶部（v1.13+ 规范）
	hasSniff, dnsToHijack := false, false
	for _, r := range rules {
		if r["action"] == "sniff" {
			hasSniff = true
		}
		if r["action"] == "hijack-dns" {
			dnsToHijack = true
		}
	}
	if !hasSniff || !dnsToHijack {
		t.Errorf("expected sniff (%v) and hijack-dns (%v) route actions", hasSniff, dnsToHijack)
	}
	cnDirect, intlProxy := false, false
	for _, r := range rules {
		if ips, ok := r["ip_cidr"].([]string); ok {
			for _, ip := range ips {
				if ip == proxyDNSCNUpstream+"/32" && r["outbound"] == "direct" {
					cnDirect = true
				}
				if ip == proxyDNSIntlUpstream+"/32" && r["outbound"] == "proxy" {
					intlProxy = true
				}
			}
		}
	}
	if !cnDirect || !intlProxy {
		t.Errorf("expected DNS upstream routing (cn->direct, intl->proxy), got cn=%v intl=%v", cnDirect, intlProxy)
	}

	dnsCfg, ok := cfg["dns"].(map[string]interface{})
	if !ok {
		t.Fatalf("expected dns config block")
	}
	srvList, ok := dnsCfg["servers"].([]map[string]interface{})
	if !ok || len(srvList) != 4 {
		t.Fatalf("expected 4 dns servers (dns-cn, dns-cn-backup, dns-node, dns-remote), got %v", dnsCfg["servers"])
	}
	if srvList[0]["server"] != "127.0.0.1" || srvList[0]["type"] != "udp" {
		t.Errorf("expected first dns server udp 127.0.0.1, got %v", srvList[0])
	}
	if srvList[2]["tag"] != "dns-node" || srvList[2]["type"] != "tcp" {
		t.Errorf("expected third dns server tcp dns-node, got %v", srvList[2])
	}
	if srvList[3]["server"] != proxyDNSIntlUpstream || srvList[3]["type"] != "tcp" || srvList[3]["detour"] != "proxy" {
		t.Errorf("expected fourth dns server tcp %s detour proxy, got %v", proxyDNSIntlUpstream, srvList[3])
	}

	// 关闭 DNS 隧道：保留国内解析器与 dns-node，final=dns-cn，且不再下发境外解析器路由规则
	cfgNoTunnel := buildSingBoxConfig(out, "bypass_cn", nil, false)
	dnsNoTunnel := cfgNoTunnel["dns"].(map[string]interface{})
	srvNoTunnel, ok := dnsNoTunnel["servers"].([]map[string]interface{})
	if !ok || len(srvNoTunnel) != 3 || srvNoTunnel[0]["server"] != "127.0.0.1" {
		t.Errorf("expected 3 cn/node dns servers with local 127.0.0.1 when dns tunnel off, got %v", dnsNoTunnel["servers"])
	}
	if dnsNoTunnel["final"] != "dns-cn" {
		t.Errorf("expected dns final=dns-cn when tunnel off, got %v", dnsNoTunnel["final"])
	}
	for _, r := range cfgNoTunnel["route"].(map[string]interface{})["rules"].([]map[string]interface{}) {
		if ips, ok := r["ip_cidr"].([]string); ok && len(ips) == 1 && ips[0] == proxyDNSIntlUpstream+"/32" {
			t.Errorf("expected no intl dns upstream route when dns tunnel off")
		}
	}

	// Test global mode
	cfgGlobal := buildSingBoxConfig(out, "global", nil, true)
	rulesGlobal := cfgGlobal["route"].(map[string]interface{})["rules"].([]map[string]interface{})
	if len(rulesGlobal) >= len(rules) {
		t.Errorf("global mode should have fewer rules than bypass_cn mode")
	}

	// Test custom bypass list in global mode
	customList := []string{"www.bing.com", "bing.com", "204.79.197.200"}
	cfgBypassGlobal := buildSingBoxConfig(out, "global", customList, true)
	rulesBypassGlobal := cfgBypassGlobal["route"].(map[string]interface{})["rules"].([]map[string]interface{})
	foundBing := false
	foundIP := false
	for _, r := range rulesBypassGlobal {
		if r["outbound"] == "direct" {
			if doms, ok := r["domain_suffix"].([]string); ok {
				for _, d := range doms {
					if d == "www.bing.com" || d == "bing.com" {
						foundBing = true
					}
				}
			}
			if ips, ok := r["ip_cidr"].([]string); ok {
				for _, ip := range ips {
					if ip == "204.79.197.200" {
						foundIP = true
					}
				}
			}
		}
	}
	if !foundBing {
		t.Errorf("expected custom domain www.bing.com to be direct in global mode")
	}
	if !foundIP {
		t.Errorf("expected custom IP 204.79.197.200 to be direct in global mode")
	}
}

func TestParseVMess(t *testing.T) {
	vmessObj := map[string]interface{}{
		"v":    "2",
		"ps":   "Japan-02",
		"add":  "jp.example.com",
		"port": 443,
		"id":   "b2c3d4e5-f6a7-8b9c-0d1e-2f3a4b5c6d7e",
		"aid":  0,
		"net":  "ws",
		"type": "none",
		"host": "jp.example.com",
		"path": "/vmess",
		"tls":  "tls",
	}
	data, _ := json.Marshal(vmessObj)
	encoded := base64.StdEncoding.EncodeToString(data)
	link := "vmess://" + encoded

	out, err := parseProxyLink(link)
	if err != nil {
		t.Fatalf("parseVMess failed: %v", err)
	}
	if out.Protocol != "vmess" {
		t.Errorf("expected vmess, got %s", out.Protocol)
	}
	if out.Server != "jp.example.com" {
		t.Errorf("expected jp.example.com, got %s", out.Server)
	}
	if out.Port != 443 {
		t.Errorf("expected 443, got %d", out.Port)
	}
	if out.Name != "Japan-02" {
		t.Errorf("expected Japan-02, got %s", out.Name)
	}
}

func TestParseTrojan(t *testing.T) {
	link := "trojan://password123@sg.example.com:443?security=tls&sni=sg.example.com#Singapore-03"
	out, err := parseProxyLink(link)
	if err != nil {
		t.Fatalf("parseTrojan failed: %v", err)
	}
	if out.Protocol != "trojan" {
		t.Errorf("expected trojan, got %s", out.Protocol)
	}
	if out.Server != "sg.example.com" {
		t.Errorf("expected sg.example.com, got %s", out.Server)
	}
	if out.Port != 443 {
		t.Errorf("expected 443, got %d", out.Port)
	}
	if out.Name != "Singapore-03" {
		t.Errorf("expected Singapore-03, got %s", out.Name)
	}
}

func TestParseShadowsocks(t *testing.T) {
	userinfo := base64.RawStdEncoding.EncodeToString([]byte("aes-256-gcm:secretpass"))
	link := "ss://" + userinfo + "@us.example.com:8388#USA-04"
	out, err := parseProxyLink(link)
	if err != nil {
		t.Fatalf("parseShadowsocks failed: %v", err)
	}
	if out.Protocol != "shadowsocks" {
		t.Errorf("expected shadowsocks, got %s", out.Protocol)
	}
	if out.Server != "us.example.com" {
		t.Errorf("expected us.example.com, got %s", out.Server)
	}
	if out.Port != 8388 {
		t.Errorf("expected 8388, got %d", out.Port)
	}
	if out.Name != "USA-04" {
		t.Errorf("expected USA-04, got %s", out.Name)
	}
}

func TestSubscriptionParsing(t *testing.T) {
	l1 := "trojan://pass1@sg.example.com:443#SG"
	l2 := "ss://" + base64.RawStdEncoding.EncodeToString([]byte("aes-256-gcm:p")) + "@jp.example.com:8388#JP"
	plain := l1 + "\n" + l2

	nodes, err := parseSubscriptionText(plain)
	if err != nil {
		t.Fatalf("parseSubscriptionText failed: %v", err)
	}
	if len(nodes) != 2 {
		t.Fatalf("expected 2 nodes, got %d", len(nodes))
	}
	if nodes[0].Name != "SG" || nodes[1].Name != "JP" {
		t.Errorf("names mismatch: %v", nodes)
	}

	// Test base64 wrapped subscription
	b64Sub := base64.StdEncoding.EncodeToString([]byte(plain))
	nodes2, err := parseSubscriptionText(b64Sub)
	if err != nil {
		t.Fatalf("parseSubscriptionText with base64 failed: %v", err)
	}
	if len(nodes2) != 2 {
		t.Fatalf("expected 2 nodes from base64, got %d", len(nodes2))
	}
}

func TestProxyServiceAPI(t *testing.T) {
	tmp := t.TempDir()
	mgr := &proxyManager{
		dir:        tmp,
		statePath:  filepath.Join(tmp, "state.json"),
		configPath: filepath.Join(tmp, "config.json"),
		xrayBin:    "echo",
		xrayPID:    filepath.Join(tmp, "xray.pid"),
		iptables:   "echo",
	}

	// 1. GET status
	req := httptest.NewRequest("GET", "/air-api/proxy", nil)
	w := httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200, got %d", w.Code)
	}

	var status proxyStatus
	if err := json.Unmarshal(w.Body.Bytes(), &status); err != nil {
		t.Fatalf("unmarshal error: %v", err)
	}
	if status.Enabled {
		t.Errorf("expected enabled=false initially")
	}
	if status.RoutingMode != "bypass_cn" {
		t.Errorf("expected default routing_mode=bypass_cn, got %s", status.RoutingMode)
	}

	// 1.5 UDP 策略缺省值：QUIC 收口关闭、IPv6 UDP 拒止开启
	req = httptest.NewRequest("GET", "/air-api/proxy", nil)
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	var st0 proxyStatus
	_ = json.Unmarshal(w.Body.Bytes(), &st0)
	if st0.QuicBlock {
		t.Errorf("expected default quic_block=false")
	}
	if !st0.IPv6UDPBlock {
		t.Errorf("expected default ipv6_udp_block=true")
	}

	// 1.56 严格模式：一键拉满全部防护（含全局代理）并锁定；关闭时按快照逐项回滚
	mgr.state.QuicBlock = false
	mgr.state.IPv6Reject = nil
	mgr.state.IPv6UDPBlock = nil
	mgr.state.BypassEnabled = nil
	mgr.state.BypassList = []string{"www.bing.com"}
	_off := false
	mgr.state.DnsTunnel = &_off
	mgr.state.UDPStrict = nil
	mgr.state.RoutingMode = "bypass_cn"
	// UDP 全量拒止本身不再联动其它开关
	req = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader([]byte(`{"udp_strict":true}`)))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on udp_strict enable, got %d", w.Code)
	}
	if mgr.state.QuicBlock {
		t.Errorf("udp_strict must NOT force quic_block any more")
	}
	if mgr.state.IPv6Reject != nil || mgr.state.IPv6UDPBlock != nil {
		t.Errorf("udp_strict must NOT touch ipv6 switches any more")
	}
	if mgr.dnsTunnelEnabled() {
		t.Errorf("udp_strict must NOT force dns_tunnel any more")
	}
	if !mgr.bypassEnabled() {
		t.Errorf("udp_strict must NOT disable bypass list any more")
	}
	mgr.state.UDPStrict = nil
	mgr.state.QuicBlock = false
	mgr.state.BypassEnabled = nil
	mgr.state.BypassList = []string{}
	mgr.state.DnsTunnel = nil

	// 1.55 UDP 全量拒止缺省关闭，可显式开启；它依赖 QUIC 收口（后者关闭时开不起来）
	if mgr.udpStrictEnabled() {
		t.Errorf("expected udp_strict default false")
	}
	// QUIC 收口关闭 → 失去前提，写入后被自动跟随关闭
	req = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader([]byte(`{"udp_strict":true}`)))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if mgr.udpStrictEnabled() {
		t.Errorf("udp_strict must be auto-disabled while quic_block is off")
	}
	// 先开 QUIC 收口再开它 → 生效
	mgr.state.QuicBlock = true
	req = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader([]byte(`{"udp_strict":true}`)))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on udp_strict update, got %d: %s", w.Code, w.Body.String())
	}
	if !mgr.udpStrictEnabled() {
		t.Errorf("expected udp_strict=true after update")
	}
	// 清理副作用
	mgr.state.UDPStrict = nil
	mgr.state.QuicBlock = false
	mgr.state.IPv6Reject = nil
	mgr.state.IPv6UDPBlock = nil
	mgr.state.BypassEnabled = nil

	// 1.6 IPv6 拒止缺省：未显式设置时默认拒止，且不随分流模式 / 代理总开关变化
	if !mgr.ipv6RejectEnabled() {
		t.Errorf("expected ipv6_reject default true regardless of routing mode")
	}
	mgr.state.RoutingMode = "global"
	if !mgr.ipv6RejectEnabled() {
		t.Errorf("expected ipv6_reject default true in global mode")
	}
	mgr.state.RoutingMode = "bypass_cn"
	// 开关状态独立于代理总开关：开/关代理都回显配置值本身
	mgr.state.Enabled = true
	if !mgr.ipv6RejectEnabled() {
		t.Errorf("expected ipv6_reject true while proxy enabled")
	}
	mgr.state.Enabled = false
	if !mgr.ipv6RejectEnabled() {
		t.Errorf("expected ipv6_reject to stay true while proxy disabled (不跟随总开关)")
	}
	// 显式关闭后两种模式都放行
	no := false
	mgr.state.IPv6Reject = &no
	if mgr.ipv6RejectEnabled() {
		t.Errorf("expected explicit ipv6_reject=false to disable")
	}
	mgr.state.IPv6Reject = nil
	mgr.state.Enabled = false

	// 1.7 排除名单总开关（缺省启用；关闭时名单保留但不参与路由）
	if !mgr.bypassEnabled() {
		t.Errorf("expected bypass_enabled default true")
	}
	mgr.state.BypassList = []string{"www.bing.com"}
	req = httptest.NewRequest("POST", "/air-api/proxy/bypass", bytes.NewReader([]byte(`{"bypass_enabled":false}`)))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on bypass_enabled update, got %d: %s", w.Code, w.Body.String())
	}
	if mgr.bypassEnabled() {
		t.Errorf("expected bypass_enabled=false after update")
	}
	if len(mgr.state.BypassList) != 1 {
		t.Errorf("expected list preserved when only toggling switch, got %v", mgr.state.BypassList)
	}
	// 缺参应拒绝
	req = httptest.NewRequest("POST", "/air-api/proxy/bypass", bytes.NewReader([]byte(`{}`)))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 400 {
		t.Errorf("expected 400 on empty bypass payload, got %d", w.Code)
	}
	_ = mgr.bypassEnabled()
	mgr.state.BypassEnabled = nil
	mgr.state.BypassList = []string{}

	// 2. POST /node (single link)
	nodeReq := map[string]string{
		"link": "trojan://password123@sg.example.com:443?security=tls&sni=sg.example.com#Singapore-03",
	}
	nodeBody, _ := json.Marshal(nodeReq)
	req = httptest.NewRequest("POST", "/air-api/proxy/node", bytes.NewReader(nodeBody))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on /node, got %d: %s", w.Code, w.Body.String())
	}

	// 3. POST /mode
	modeReq := map[string]string{"mode": "global"}
	mBody, _ := json.Marshal(modeReq)
	req = httptest.NewRequest("POST", "/air-api/proxy/mode", bytes.NewReader(mBody))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on /mode, got %d: %s", w.Code, w.Body.String())
	}

	// Verify mode was changed
	req = httptest.NewRequest("GET", "/air-api/proxy", nil)
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	var st2 proxyStatus
	_ = json.Unmarshal(w.Body.Bytes(), &st2)
	if st2.RoutingMode != "global" {
		t.Errorf("expected routing_mode=global, got %s", st2.RoutingMode)
	}
	if len(st2.Nodes) != 1 {
		t.Fatalf("expected 1 node, got %d", len(st2.Nodes))
	}

	// 3.5 POST /udp —— QUIC 收口与 IPv6 UDP 拒止两个独立开关
	quicReq := map[string]interface{}{"quic_block": true, "ipv6_udp_block": false}
	uBody, _ := json.Marshal(quicReq)
	req = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader(uBody))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on /udp, got %d: %s", w.Code, w.Body.String())
	}
	req = httptest.NewRequest("GET", "/air-api/proxy", nil)
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	var st3 proxyStatus
	_ = json.Unmarshal(w.Body.Bytes(), &st3)
	if !st3.QuicBlock {
		t.Errorf("expected quic_block=true after update")
	}
	if st3.IPv6UDPBlock {
		t.Errorf("expected ipv6_udp_block=false after explicit update")
	}
	// 缺参数应拒绝
	req = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader([]byte("{}")))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 400 {
		t.Errorf("expected 400 on empty /udp payload, got %d", w.Code)
	}
	// ipv6_reject 单独下发（此时为 global 模式，显式关闭应生效）
	req = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader([]byte(`{"ipv6_reject":false}`)))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on ipv6_reject update, got %d", w.Code)
	}
	if mgr.ipv6RejectEnabled() {
		t.Errorf("expected explicit ipv6_reject=false to override global default")
	}
	// 传 null 清除显式设置，回到默认（拒止）
	req = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader([]byte(`{"ipv6_reject":null}`)))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on ipv6_reject null, got %d", w.Code)
	}
	if mgr.state.IPv6Reject != nil {
		t.Errorf("expected explicit setting cleared by null")
	}
	if !mgr.ipv6RejectEnabled() {
		t.Errorf("expected follow-mode default (true in global) after clear")
	}

	// 部分更新：只改回 quic，不应动 ipv6_udp_block
	req = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader([]byte(`{"quic_block":false}`)))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on partial /udp update, got %d", w.Code)
	}
	if mgr.state.QuicBlock {
		t.Errorf("expected quic_block=false after partial update")
	}
	if mgr.ipv6UDPBlocked() {
		t.Errorf("expected ipv6_udp_block to stay false after partial update")
	}

	// 4. GET /air-api/network/speed
	req = httptest.NewRequest("GET", "/air-api/network/speed", nil)
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on /network/speed, got %d", w.Code)
	}
	var speedRes map[string]interface{}
	_ = json.Unmarshal(w.Body.Bytes(), &speedRes)
	if _, ok := speedRes["samples"]; !ok {
		t.Errorf("expected samples in speedRes")
	}

	// 5. POST /air-api/proxy/node/rename
	renameReq := map[string]string{"id": st2.Nodes[0].ID, "name": "重命名节点-01"}
	rBody, _ := json.Marshal(renameReq)
	req = httptest.NewRequest("POST", "/air-api/proxy/node/rename", bytes.NewReader(rBody))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on rename, got %d: %s", w.Code, w.Body.String())
	}
	if mgr.state.Nodes[0].Name != "重命名节点-01" {
		t.Fatalf("expected node name to be updated, got %s", mgr.state.Nodes[0].Name)
	}

	// 6. DELETE /air-api/proxy/node/delete
	delReq := map[string]string{"id": st2.Nodes[0].ID}
	dBody, _ := json.Marshal(delReq)
	req = httptest.NewRequest("POST", "/air-api/proxy/node/delete", bytes.NewReader(dBody))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on delete, got %d", w.Code)
	}

	// Verify state file created
	if _, err := os.Stat(mgr.statePath); err != nil {
		t.Fatalf("state file was not written: %v", err)
	}
}

func TestSubscriptionManagement(t *testing.T) {
	tmp := t.TempDir()
	mgr := &proxyManager{
		dir:        tmp,
		statePath:  filepath.Join(tmp, "state.json"),
		configPath: filepath.Join(tmp, "config.json"),
		xrayBin:    "echo",
		xrayPID:    filepath.Join(tmp, "xray.pid"),
		iptables:   "echo",
	}

	// 1. Add custom node via /node
	customLink := "vless://de04c259-c5ab-48b5-c37b-7ba81cb5b87b@1.2.3.4:443?encryption=none#CustomNode1"
	reqBody, _ := json.Marshal(map[string]string{"link": customLink})
	req := httptest.NewRequest("POST", "/air-api/proxy/node", bytes.NewReader(reqBody))
	w := httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on add custom node, got %d: %s", w.Code, w.Body.String())
	}

	if len(mgr.state.Nodes) != 1 || mgr.state.Nodes[0].Source != "custom" {
		t.Fatalf("expected 1 custom node with Source='custom', got %+v", mgr.state.Nodes)
	}

	// 2. Set up a mock subscription HTTP server
	subContent := base64.StdEncoding.EncodeToString([]byte(
		"vless://11111111-2222-3333-4444-555555555555@10.0.0.1:443?encryption=none#SubNode1\n" +
			"vless://22222222-3333-4444-5555-666666666666@10.0.0.2:443?encryption=none#SubNode2\n",
	))
	subServer := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write([]byte(subContent))
	}))
	defer subServer.Close()

	// Import subscription
	reqBody, _ = json.Marshal(map[string]string{"sub_url": subServer.URL})
	req = httptest.NewRequest("POST", "/air-api/proxy/node", bytes.NewReader(reqBody))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on fetch subscription, got %d: %s", w.Code, w.Body.String())
	}

	// Should have 1 custom node + 2 subscription nodes = 3 nodes
	if len(mgr.state.Nodes) != 3 {
		t.Fatalf("expected 3 nodes total, got %d", len(mgr.state.Nodes))
	}
	subCount := 0
	for _, n := range mgr.state.Nodes {
		if n.Source == "subscription" {
			subCount++
			if n.SubURL != subServer.URL {
				t.Errorf("expected node SubURL=%s, got %s", subServer.URL, n.SubURL)
			}
		}
	}
	if subCount != 2 {
		t.Fatalf("expected 2 subscription nodes, got %d", subCount)
	}

	// 3. Test /sub/update replaces all old subscription nodes without keeping obsolete ones
	subContent2 := base64.StdEncoding.EncodeToString([]byte(
		"vless://33333333-4444-5555-6666-777777777777@10.0.0.3:443?encryption=none#NewSubNode3\n",
	))
	subServer2 := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write([]byte(subContent2))
	}))
	defer subServer2.Close()

	reqBody, _ = json.Marshal(map[string]string{"sub_url": subServer2.URL})
	req = httptest.NewRequest("POST", "/air-api/proxy/sub/update", bytes.NewReader(reqBody))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on /sub/update, got %d: %s", w.Code, w.Body.String())
	}

	// Now should have 1 custom node + 1 new subscription node = 2 nodes total (SubNode1 & SubNode2 replaced)
	if len(mgr.state.Nodes) != 2 {
		t.Fatalf("expected 2 nodes total after sub update, got %d", len(mgr.state.Nodes))
	}
	for _, n := range mgr.state.Nodes {
		if n.Source == "subscription" && n.Name != "NewSubNode3" {
			t.Errorf("expected only NewSubNode3 to remain, found old: %s", n.Name)
		}
	}

	// 4. Test /sub/clear deletes all subscription nodes and keeps custom node
	req = httptest.NewRequest("POST", "/air-api/proxy/sub/clear", nil)
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on /sub/clear, got %d: %s", w.Code, w.Body.String())
	}
	if len(mgr.state.Nodes) != 1 || mgr.state.Nodes[0].Source != "custom" {
		t.Fatalf("expected 1 remaining custom node after /sub/clear, got %+v", mgr.state.Nodes)
	}

	// 5. Test /custom/clear
	req = httptest.NewRequest("POST", "/air-api/proxy/custom/clear", nil)
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on /custom/clear, got %d: %s", w.Code, w.Body.String())
	}
	if len(mgr.state.Nodes) != 0 {
		t.Fatalf("expected 0 nodes after /custom/clear, got %d", len(mgr.state.Nodes))
	}
}

func TestSubUpdateErrorReturnsValidJSON(t *testing.T) {
	tmpDir, err := os.MkdirTemp("", "proxy-sub-err-test-*")
	if err != nil {
		t.Fatal(err)
	}
	defer os.RemoveAll(tmpDir)

	mgr := &proxyManager{
		statePath:  filepath.Join(tmpDir, "proxy_state.json"),
		configPath: filepath.Join(tmpDir, "config.json"),
		xrayBin:    "echo",
		xrayPID:    filepath.Join(tmpDir, "xray.pid"),
		iptables:   "echo",
	}
	// Point to an invalid unreachable address that causes net/http to return an error containing quotes
	reqBody, _ := json.Marshal(map[string]string{"sub_url": "http://127.0.0.1:54321/nonexistent-sub"})
	req := httptest.NewRequest("POST", "/air-api/proxy/sub/update", bytes.NewReader(reqBody))
	w := httptest.NewRecorder()
	mgr.ServeHTTP(w, req)

	if w.Code != 400 {
		t.Fatalf("expected 400 on failed sub update, got %d: %s", w.Code, w.Body.String())
	}

	var res map[string]interface{}
	if err := json.Unmarshal(w.Body.Bytes(), &res); err != nil {
		t.Fatalf("expected valid JSON response even on error, but got unmarshal error: %v, body: %s", err, w.Body.String())
	}
	if res["ok"] != false {
		t.Errorf("expected ok=false in error response, got %v", res["ok"])
	}
	errMsg, _ := res["error"].(string)
	if !strings.Contains(errMsg, "拉取订阅失败") {
		t.Errorf("expected error message to contain '拉取订阅失败', got: %s", errMsg)
	}
}

func TestMultipleSubscriptionsParallel(t *testing.T) {
	tmpDir, err := os.MkdirTemp("", "proxy-multi-sub-*")
	if err != nil {
		t.Fatal(err)
	}
	defer os.RemoveAll(tmpDir)

	mgr := &proxyManager{
		statePath:  filepath.Join(tmpDir, "proxy_state.json"),
		configPath: filepath.Join(tmpDir, "config.json"),
		xrayBin:    "echo",
		xrayPID:    filepath.Join(tmpDir, "xray.pid"),
		iptables:   "echo",
	}

	// 1. Mock Server A (2 nodes)
	subAContent := base64.StdEncoding.EncodeToString([]byte(
		"vless://11111111-1111-1111-1111-111111111111@server-a1.com:443?encryption=none#NodeA1\n" +
			"vless://22222222-2222-2222-2222-222222222222@server-a2.com:443?encryption=none#NodeA2",
	))
	srvA := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write([]byte(subAContent))
	}))
	defer srvA.Close()

	// 2. Mock Server B (1 node)
	subBContent := base64.StdEncoding.EncodeToString([]byte(
		"trojan://passwordB@server-b1.com:443#NodeB1",
	))
	srvB := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write([]byte(subBContent))
	}))
	defer srvB.Close()

	// 3. Import Subscription A
	reqBody, _ := json.Marshal(map[string]string{"sub_url": srvA.URL})
	req := httptest.NewRequest("POST", "/air-api/proxy/node", bytes.NewReader(reqBody))
	w := httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 importing sub A, got %d: %s", w.Code, w.Body.String())
	}
	if len(mgr.state.Subscriptions) != 1 {
		t.Fatalf("expected 1 subscription, got %d", len(mgr.state.Subscriptions))
	}
	if len(mgr.state.Nodes) != 2 {
		t.Fatalf("expected 2 nodes for sub A, got %d", len(mgr.state.Nodes))
	}
	subAID := mgr.state.Subscriptions[0].ID

	// 4. Import Subscription B (Parallel / Distinct) -> Must NOT replace Subscription A!
	reqBody, _ = json.Marshal(map[string]string{"sub_url": srvB.URL})
	req = httptest.NewRequest("POST", "/air-api/proxy/node", bytes.NewReader(reqBody))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 importing sub B, got %d: %s", w.Code, w.Body.String())
	}
	if len(mgr.state.Subscriptions) != 2 {
		t.Fatalf("expected 2 parallel subscriptions, got %d", len(mgr.state.Subscriptions))
	}
	// Total nodes should now be 2 (from A) + 1 (from B) = 3 nodes!
	if len(mgr.state.Nodes) != 3 {
		t.Fatalf("expected 3 nodes total (2 from A + 1 from B), got %d", len(mgr.state.Nodes))
	}
	subBID := mgr.state.Subscriptions[1].ID

	// 5. Test Rename Subscription A
	renameBody, _ := json.Marshal(map[string]string{"sub_id": subAID, "name": "香港自建专线"})
	req = httptest.NewRequest("POST", "/air-api/proxy/sub/rename", bytes.NewReader(renameBody))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 on rename sub A, got %d: %s", w.Code, w.Body.String())
	}
	if mgr.state.Subscriptions[0].Name != "香港自建专线" {
		t.Errorf("expected new name 香港自建专线, got %s", mgr.state.Subscriptions[0].Name)
	}

	// 6. Test Updating Subscription A only -> Sub B nodes must remain intact
	subAContentUpdated := base64.StdEncoding.EncodeToString([]byte(
		"vless://33333333-3333-3333-3333-333333333333@server-a3.com:443?encryption=none#NodeA3",
	))
	srvAUpdated := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write([]byte(subAContentUpdated))
	}))
	defer srvAUpdated.Close()

	updateBody, _ := json.Marshal(map[string]string{"sub_id": subAID, "sub_url": srvAUpdated.URL})
	req = httptest.NewRequest("POST", "/air-api/proxy/sub/update", bytes.NewReader(updateBody))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 updating sub A, got %d: %s", w.Code, w.Body.String())
	}
	// Now nodes: 1 (new A3) + 1 (B1) = 2 nodes! NodeB1 is completely preserved!
	if len(mgr.state.Nodes) != 2 {
		t.Fatalf("expected 2 nodes total (1 from A + 1 from B), got %d", len(mgr.state.Nodes))
	}
	foundB := false
	for _, n := range mgr.state.Nodes {
		if n.Name == "NodeB1" && n.SubID == subBID {
			foundB = true
			break
		}
	}
	if !foundB {
		t.Errorf("expected NodeB1 from subscription B to remain intact after updating subscription A")
	}

	// 6.5. Test Reordering Subscriptions (swap B and A)
	reorderBody, _ := json.Marshal(map[string]interface{}{"sub_ids": []string{subBID, subAID}})
	req = httptest.NewRequest("POST", "/air-api/proxy/sub/reorder", bytes.NewReader(reorderBody))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 reordering subscriptions, got %d: %s", w.Code, w.Body.String())
	}
	if len(mgr.state.Subscriptions) != 2 || mgr.state.Subscriptions[0].ID != subBID || mgr.state.Subscriptions[1].ID != subAID {
		t.Fatalf("expected subscriptions to be reordered [B, A], got %+v", mgr.state.Subscriptions)
	}

	// 7. Test Deleting Subscription A -> Sub B remains intact
	delBody, _ := json.Marshal(map[string]string{"sub_id": subAID})
	req = httptest.NewRequest("POST", "/air-api/proxy/sub/delete", bytes.NewReader(delBody))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, req)
	if w.Code != 200 {
		t.Fatalf("expected 200 deleting sub A, got %d: %s", w.Code, w.Body.String())
	}
	if len(mgr.state.Subscriptions) != 1 || mgr.state.Subscriptions[0].ID != subBID {
		t.Fatalf("expected only subscription B to remain, got %+v", mgr.state.Subscriptions)
	}
	if len(mgr.state.Nodes) != 1 || mgr.state.Nodes[0].Name != "NodeB1" {
		t.Fatalf("expected only NodeB1 to remain, got %+v", mgr.state.Nodes)
	}
}

func TestParseProxyLinkFingerprint(t *testing.T) {
	// 1. VLESS + Reality explicit fp=ios
	out, err := parseProxyLink("vless://2298af9d-cfed-4135-b26d-cfa06b95ffdd@example.com:443?security=reality&type=tcp&flow=xtls-rprx-vision&pbk=abc&sid=1234&sni=cloudflare.com&fp=ios#test1")
	if err != nil {
		t.Fatalf("parse vless reality failed: %v", err)
	}
	tlsCfg := out.Config["tls"].(map[string]interface{})
	utlsCfg := tlsCfg["utls"].(map[string]interface{})
	if utlsCfg["fingerprint"] != "ios" {
		t.Errorf("expected reality fingerprint=ios, got %v", utlsCfg["fingerprint"])
	}

	// 2. VLESS + Reality default fp=chrome when omitted
	out, err = parseProxyLink("vless://2298af9d-cfed-4135-b26d-cfa06b95ffdd@example.com:443?security=reality&type=tcp&pbk=abc&sid=1234&sni=cloudflare.com#test2")
	if err != nil {
		t.Fatalf("parse vless reality without fp failed: %v", err)
	}
	tlsCfg = out.Config["tls"].(map[string]interface{})
	utlsCfg = tlsCfg["utls"].(map[string]interface{})
	if utlsCfg["fingerprint"] != "chrome" {
		t.Errorf("expected default reality fingerprint=chrome, got %v", utlsCfg["fingerprint"])
	}

	// 3. VLESS + TLS explicit fp=firefox
	out, err = parseProxyLink("vless://2298af9d-cfed-4135-b26d-cfa06b95ffdd@example.com:443?security=tls&type=ws&fp=firefox&sni=cdn.example.com#test3")
	if err != nil {
		t.Fatalf("parse vless tls failed: %v", err)
	}
	tlsCfg = out.Config["tls"].(map[string]interface{})
	utlsCfg = tlsCfg["utls"].(map[string]interface{})
	if utlsCfg["fingerprint"] != "firefox" {
		t.Errorf("expected tls fingerprint=firefox, got %v", utlsCfg["fingerprint"])
	}

	// 4. Trojan + TLS explicit fp=safari
	out, err = parseProxyLink("trojan://secret@example.com:443?sni=example.com&fp=safari#test4")
	if err != nil {
		t.Fatalf("parse trojan failed: %v", err)
	}
	tlsCfg = out.Config["tls"].(map[string]interface{})
	utlsCfg = tlsCfg["utls"].(map[string]interface{})
	if utlsCfg["fingerprint"] != "safari" {
		t.Errorf("expected trojan fingerprint=safari, got %v", utlsCfg["fingerprint"])
	}
}

func TestProxyChainConfig(t *testing.T) {
	hopOut, err := parseProxyLink("trojan://hoppass@1.1.1.1:443?sni=hop.example.com#HopNode")
	if err != nil {
		t.Fatalf("parse hop failed: %v", err)
	}
	exitOut, err := parseProxyLink("vless://2298af9d-cfed-4135-b26d-cfa06b95ffdd@2.2.2.2:443?security=tls&sni=exit.example.com#ExitNode")
	if err != nil {
		t.Fatalf("parse exit failed: %v", err)
	}

	cfg := buildSingBoxConfigWithChain(exitOut, hopOut, "bypass_cn", nil, true)
	outbounds := cfg["outbounds"].([]map[string]interface{})

	var foundProxy, foundHop bool
	for _, ob := range outbounds {
		if ob["tag"] == "proxy" {
			foundProxy = true
			if ob["detour"] != "proxy-hop" {
				t.Errorf("expected proxy outbound detour=proxy-hop, got %v", ob["detour"])
			}
		}
		if ob["tag"] == "proxy-hop" {
			foundHop = true
			if ob["type"] != "trojan" {
				t.Errorf("expected proxy-hop type trojan, got %v", ob["type"])
			}
		}
	}
	if !foundProxy || !foundHop {
		t.Fatalf("expected both proxy (%v) and proxy-hop (%v) outbounds", foundProxy, foundHop)
	}

	// Ensure original exitOut.Config wasn't mutated
	if _, hasDetour := exitOut.Config["detour"]; hasDetour {
		t.Errorf("expected original outbound config not to be mutated with detour")
	}

	// Test HTTP /air-api/proxy/chain API
	tmp := t.TempDir()
	mgr := &proxyManager{
		statePath:  filepath.Join(tmp, "state.json"),
		configPath: filepath.Join(tmp, "config.json"),
		xrayBin:    "echo",
		xrayPID:    filepath.Join(tmp, "xray.pid"),
		iptables:   "echo",
	}
	for _, link := range []string{
		"trojan://hoppass@1.1.1.1:443?sni=hop.example.com#HopNode",
		"vless://2298af9d-cfed-4135-b26d-cfa06b95ffdd@2.2.2.2:443?security=tls&sni=exit.example.com#ExitNode",
	} {
		b, _ := json.Marshal(map[string]string{"link": link})
		r := httptest.NewRequest("POST", "/air-api/proxy/node", bytes.NewReader(b))
		w := httptest.NewRecorder()
		mgr.ServeHTTP(w, r)
		if w.Code != 200 {
			t.Fatalf("add node failed: %d %s", w.Code, w.Body.String())
		}
	}
	if len(mgr.state.Nodes) != 2 {
		t.Fatalf("expected 2 nodes, got %d", len(mgr.state.Nodes))
	}
	hopID := mgr.state.Nodes[0].ID
	exitID := mgr.state.Nodes[1].ID
	mgr.state.ActiveNodeID = exitID

	// Self-loop must return 400
	bodySelf, _ := json.Marshal(map[string]interface{}{"enabled": true, "node_id": exitID})
	r := httptest.NewRequest("POST", "/air-api/proxy/chain", bytes.NewReader(bodySelf))
	w := httptest.NewRecorder()
	mgr.ServeHTTP(w, r)
	if w.Code != 400 {
		t.Errorf("expected 400 on self-loop chain, got %d", w.Code)
	}

	// Non-existent node must return 400
	bodyMissing, _ := json.Marshal(map[string]interface{}{"enabled": true, "node_id": "non-existent"})
	r = httptest.NewRequest("POST", "/air-api/proxy/chain", bytes.NewReader(bodyMissing))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, r)
	if w.Code != 400 {
		t.Errorf("expected 400 on missing chain node, got %d", w.Code)
	}

	// Valid enable
	bodyOK, _ := json.Marshal(map[string]interface{}{"enabled": true, "node_id": hopID})
	r = httptest.NewRequest("POST", "/air-api/proxy/chain", bytes.NewReader(bodyOK))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, r)
	if w.Code != 200 {
		t.Fatalf("expected 200 on valid chain enable, got %d: %s", w.Code, w.Body.String())
	}
	if !mgr.state.ChainEnabled || mgr.state.ChainNodeID != hopID {
		t.Errorf("expected chain enabled with %s, got enabled=%v id=%s", hopID, mgr.state.ChainEnabled, mgr.state.ChainNodeID)
	}

	// GET status reflects chain fields
	r = httptest.NewRequest("GET", "/air-api/proxy", nil)
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, r)
	var st proxyStatus
	_ = json.Unmarshal(w.Body.Bytes(), &st)
	if !st.ChainEnabled || st.ChainNodeID != hopID || st.ChainNodeName != "HopNode" {
		t.Errorf("unexpected status chain fields: %+v", st)
	}
}

func TestProxyTestAllHandler(t *testing.T) {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatalf("failed to listen: %v", err)
	}
	defer ln.Close()
	go func() {
		for {
			c, err := ln.Accept()
			if err != nil {
				return
			}
			_ = c.Close()
		}
	}()

	_, portStr, _ := net.SplitHostPort(ln.Addr().String())
	port, _ := strconv.Atoi(portStr)

	tmpDir := t.TempDir()
	mgr := &proxyManager{
		dir:       tmpDir,
		statePath: filepath.Join(tmpDir, "state.json"),
		state: proxyState{
			Nodes: []ProxyNode{
				{ID: "n1", Name: "Local-1", Protocol: "vless", Server: "127.0.0.1", Port: port, LatencyMS: -1},
				{ID: "n2", Name: "Local-2", Protocol: "vless", Server: "localhost", Port: port, LatencyMS: -1},
			},
		},
	}

	r := httptest.NewRequest("POST", "/air-api/proxy/test-all", nil)
	w := httptest.NewRecorder()
	mgr.ServeHTTP(w, r)

	if w.Code != 200 {
		t.Fatalf("expected 200 from /test-all, got %d: %s", w.Code, w.Body.String())
	}
	var resp struct {
		OK      bool           `json:"ok"`
		Results map[string]int `json:"results"`
	}
	if err := json.Unmarshal(w.Body.Bytes(), &resp); err != nil {
		t.Fatalf("expected JSON body from /test-all, got %q (%v)", w.Body.String(), err)
	}
	if !resp.OK || resp.Results["n1"] < 0 || resp.Results["n2"] < 0 {
		t.Errorf("expected positive latencies in results, got %+v", resp)
	}
}

func TestProxySubAutoBestSkipsInfoNodes(t *testing.T) {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatalf("failed to listen: %v", err)
	}
	defer ln.Close()
	go func() {
		for {
			c, err := ln.Accept()
			if err != nil {
				return
			}
			_ = c.Close()
		}
	}()

	_, portStr, _ := net.SplitHostPort(ln.Addr().String())
	port, _ := strconv.Atoi(portStr)

	tmpDir := t.TempDir()
	mgr := &proxyManager{
		dir:       tmpDir,
		statePath: filepath.Join(tmpDir, "state.json"),
		state: proxyState{
			Nodes: []ProxyNode{
				{ID: "info-1", Name: "剩余流量：85 GB", Protocol: "vless", Server: "127.0.0.1", Port: port, Source: "subscription", SubID: "sub-1", LatencyMS: -1},
				{ID: "real-1", Name: "🇭🇰 香港🦄1", Protocol: "vless", Server: "127.0.0.1", Port: port, Source: "subscription", SubID: "sub-1", LatencyMS: -1},
			},
		},
	}

	body, _ := json.Marshal(map[string]interface{}{"sub_id": "sub-1", "select_best": true})
	r := httptest.NewRequest("POST", "/air-api/proxy/sub/auto-best", bytes.NewReader(body))
	w := httptest.NewRecorder()
	mgr.ServeHTTP(w, r)

	if w.Code != 200 {
		t.Fatalf("expected 200, got %d: %s", w.Code, w.Body.String())
	}
	var resp struct {
		OK       bool   `json:"ok"`
		BestID   string `json:"best_id"`
		Selected bool   `json:"selected"`
	}
	_ = json.Unmarshal(w.Body.Bytes(), &resp)
	if !resp.OK || !resp.Selected || resp.BestID != "real-1" {
		t.Errorf("expected real-1 selected instead of info node, got %+v", resp)
	}
}

func TestParseAnyTLS(t *testing.T) {
	out, err := parseProxyLink("anytls://secretPass@any.example.com:8443?sni=cdn.example.com&alpn=h2,http/1.1&insecure=1&fp=safari#Mojie-AnyTLS")
	if err != nil {
		t.Fatalf("parse AnyTLS failed: %v", err)
	}
	if out.Protocol != "anytls" || out.Name != "Mojie-AnyTLS" || out.Server != "any.example.com" || out.Port != 8443 || !out.Insecure {
		t.Fatalf("unexpected ParsedOutbound fields: %+v", out)
	}
	if out.Config["type"] != "anytls" || out.Config["password"] != "secretPass" {
		t.Errorf("unexpected anytls config: %+v", out.Config)
	}
	tlsCfg, ok := out.Config["tls"].(map[string]interface{})
	if !ok || tlsCfg["insecure"] != true || tlsCfg["server_name"] != "cdn.example.com" {
		t.Errorf("unexpected anytls tls config: %+v", out.Config["tls"])
	}
	utlsCfg, ok := tlsCfg["utls"].(map[string]interface{})
	if !ok || utlsCfg["fingerprint"] != "safari" {
		t.Errorf("unexpected anytls utls config: %+v", tlsCfg["utls"])
	}
}

func TestParseHysteria2AndHy2(t *testing.T) {
	raw := "hy2://hyPass123@hy.example.com:443?sni=hy.cdn.net&obfs=salamander&obfs-password=obfsKey&mport=10000-20000,30000-35000&upmbps=50&downmbps=150&insecure=1&alpn=h3#Mojie-Hy2"
	out, err := parseProxyLink(raw)
	if err != nil {
		t.Fatalf("parse hy2 failed: %v", err)
	}
	if out.Protocol != "hysteria2" || out.Name != "Mojie-Hy2" || !out.Insecure {
		t.Fatalf("unexpected hy2 ParsedOutbound: %+v", out)
	}
	if out.Config["type"] != "hysteria2" || out.Config["up_mbps"] != 50 || out.Config["down_mbps"] != 150 {
		t.Errorf("unexpected hy2 config: %+v", out.Config)
	}
	ports, ok := out.Config["server_ports"].([]string)
	if !ok || len(ports) != 2 || ports[0] != "10000:20000" || ports[1] != "30000:35000" {
		t.Errorf("expected normalized server_ports [10000:20000 30000:35000], got %+v", out.Config["server_ports"])
	}
	obfs, ok := out.Config["obfs"].(map[string]interface{})
	if !ok || obfs["type"] != "salamander" || obfs["password"] != "obfsKey" {
		t.Errorf("unexpected hy2 obfs: %+v", out.Config["obfs"])
	}
	tlsCfg, ok := out.Config["tls"].(map[string]interface{})
	if !ok || tlsCfg["insecure"] != true {
		t.Errorf("unexpected hy2 tls: %+v", out.Config["tls"])
	}
	if _, hasUTLS := tlsCfg["utls"]; hasUTLS {
		t.Errorf("hysteria2 tls must not include utls")
	}
}

func TestParseVlessTransportsAndInsecure(t *testing.T) {
	// httpupgrade + insecure + alpn
	out, err := parseProxyLink("vless://2298af9d-cfed-4135-b26d-cfa06b95ffdd@hu.example.com:443?security=tls&type=httpupgrade&host=up.cdn.com&path=/ws&alpn=http/1.1&allowInsecure=1#HU-Node")
	if err != nil {
		t.Fatalf("parse vless httpupgrade failed: %v", err)
	}
	tr, ok := out.Config["transport"].(map[string]interface{})
	if !ok || tr["type"] != "httpupgrade" || tr["host"] != "up.cdn.com" || tr["path"] != "/ws" {
		t.Errorf("unexpected httpupgrade transport: %+v", out.Config["transport"])
	}
	tlsCfg := out.Config["tls"].(map[string]interface{})
	if tlsCfg["insecure"] != true {
		t.Errorf("expected insecure=true for allowInsecure=1")
	}

	// grpc
	outGrpc, err := parseProxyLink("vless://2298af9d-cfed-4135-b26d-cfa06b95ffdd@grpc.example.com:443?security=tls&type=grpc&serviceName=mygrpc#GRPC-Node")
	if err != nil {
		t.Fatalf("parse vless grpc failed: %v", err)
	}
	trGrpc := outGrpc.Config["transport"].(map[string]interface{})
	if trGrpc["type"] != "grpc" || trGrpc["service_name"] != "mygrpc" {
		t.Errorf("unexpected grpc transport: %+v", trGrpc)
	}
}

func TestParseClashYAMLSubscription(t *testing.T) {
	yamlText := `
port: 7890
proxies:
  - name: "香港 AnyTLS"
    type: anytls
    server: hk1.example.com
    port: 443
    password: pass1
    sni: hk1.cdn.com
    skip-cert-verify: true
  - {name: "日本 Hy2", type: hysteria2, server: jp1.example.com, port: 443, ports: 20000-25000, password: hy2pw, obfs: salamander, obfs-password: obfsp, sni: jp.cdn.net, skip-cert-verify: true}
  - {name: "新加坡 Reality", type: vless, server: sg1.example.com, port: 443, uuid: 2298af9d-cfed-4135-b26d-cfa06b95ffdd, flow: xtls-rprx-vision, network: tcp, tls: true, reality-opts: {public-key: pubk123, short-id: abcd}, servername: cloudflare.com, client-fingerprint: chrome}
  - {name: "内联 WS", type: vless, server: ws1.example.com, port: 443, uuid: 2298af9d-cfed-4135-b26d-cfa06b95ffdd, network: ws, tls: true, servername: ws.cdn.com, ws-opts: {path: /ws, headers: {Host: cdn.example.com}}}
  - {name: "内联 gRPC", type: vless, server: grpc1.example.com, port: 443, uuid: 2298af9d-cfed-4135-b26d-cfa06b95ffdd, network: grpc, tls: true, servername: grpc.cdn.com, grpc-opts: {grpc-service-name: grpcSvc}}
`
	nodes, err := parseSubscriptionText(yamlText)
	if err != nil {
		t.Fatalf("parse Clash YAML failed: %v", err)
	}
	if len(nodes) != 5 {
		t.Fatalf("expected 5 nodes from Clash YAML, got %d", len(nodes))
	}
	if nodes[0].Protocol != "anytls" || nodes[1].Protocol != "hysteria2" || nodes[2].Protocol != "vless" || nodes[3].Protocol != "vless" || nodes[4].Protocol != "vless" {
		t.Errorf("unexpected protocols: %s, %s, %s, %s, %s", nodes[0].Protocol, nodes[1].Protocol, nodes[2].Protocol, nodes[3].Protocol, nodes[4].Protocol)
	}
	hyOut, err := parseProxyLink(nodes[1].Link)
	if err != nil {
		t.Fatalf("re-parse converted hy2 link failed: %v", err)
	}
	ports, _ := hyOut.Config["server_ports"].([]string)
	if len(ports) != 1 || ports[0] != "20000:25000" {
		t.Errorf("expected mport preserved across Clash YAML conversion, got %+v", hyOut.Config["server_ports"])
	}

	// 验证单行 Clash YAML 中的 Reality 参数（public-key/short-id/servername/client-fingerprint/flow）完整保留到 sing-box 与 Xray 出站
	vlessOut, err := parseProxyLink(nodes[2].Link)
	if err != nil {
		t.Fatalf("re-parse converted inline vless reality link failed: %v", err)
	}
	if vlessOut.Config["flow"] != "xtls-rprx-vision" {
		t.Errorf("expected flow=xtls-rprx-vision, got %v", vlessOut.Config["flow"])
	}
	tlsCfg, _ := vlessOut.Config["tls"].(map[string]interface{})
	if tlsCfg == nil || tlsCfg["server_name"] != "cloudflare.com" {
		t.Fatalf("expected sing-box tls.server_name=cloudflare.com, got %+v", tlsCfg)
	}
	utlsCfg, _ := tlsCfg["utls"].(map[string]interface{})
	if utlsCfg == nil || utlsCfg["fingerprint"] != "chrome" {
		t.Errorf("expected sing-box tls.utls.fingerprint=chrome, got %+v", utlsCfg)
	}
	sbReality, _ := tlsCfg["reality"].(map[string]interface{})
	if sbReality == nil || sbReality["enabled"] != true || sbReality["public_key"] != "pubk123" || sbReality["short_id"] != "abcd" {
		t.Errorf("expected sing-box reality pubk123/abcd preserved, got %+v", sbReality)
	}
	xStream, _ := vlessOut.XrayConfig["streamSettings"].(map[string]interface{})
	if xStream == nil || xStream["security"] != "reality" {
		t.Fatalf("expected xray streamSettings.security=reality, got %+v", xStream)
	}
	xReality, _ := xStream["realitySettings"].(map[string]interface{})
	if xReality == nil || xReality["publicKey"] != "pubk123" || xReality["shortId"] != "abcd" || xReality["serverName"] != "cloudflare.com" {
		t.Errorf("expected xray realitySettings pubk123/abcd/cloudflare.com preserved, got %+v", xReality)
	}

	// 验证单行内联 ws-opts 与 grpc-opts
	wsOut, err := parseProxyLink(nodes[3].Link)
	if err != nil {
		t.Fatalf("re-parse inline ws node failed: %v", err)
	}
	wsTr, _ := wsOut.Config["transport"].(map[string]interface{})
	if wsTr == nil || wsTr["type"] != "ws" || wsTr["path"] != "/ws" {
		t.Errorf("expected ws transport path=/ws, got %+v", wsTr)
	}
	grpcOut, err := parseProxyLink(nodes[4].Link)
	if err != nil {
		t.Fatalf("re-parse inline grpc node failed: %v", err)
	}
	grpcTr, _ := grpcOut.Config["transport"].(map[string]interface{})
	if grpcTr == nil || grpcTr["type"] != "grpc" || grpcTr["service_name"] != "grpcSvc" {
		t.Errorf("expected grpc transport service_name=grpcSvc, got %+v", grpcTr)
	}
}

func TestFetchSubscriptionMultiUA(t *testing.T) {
	var seenUAs []string
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		ua := r.Header.Get("User-Agent")
		seenUAs = append(seenUAs, ua)
		if strings.HasPrefix(ua, "sing-box/") {
			w.WriteHeader(http.StatusForbidden)
			_, _ = w.Write([]byte("forbidden"))
			return
		}
		if strings.HasPrefix(ua, "mihomo/") {
			w.WriteHeader(http.StatusOK)
			_, _ = w.Write([]byte("<html>not a sub</html>"))
			return
		}
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte("anytls://pw@mock.example.com:443#FallbackOK"))
	}))
	defer srv.Close()

	nodes, err := fetchSubscription(srv.URL)
	if err != nil {
		t.Fatalf("expected multi-UA fallback to succeed, got error: %v", err)
	}
	if len(nodes) != 1 || nodes[0].Name != "FallbackOK" || nodes[0].Protocol != "anytls" {
		t.Fatalf("unexpected nodes fetched: %+v", nodes)
	}
	if len(seenUAs) != 3 {
		t.Errorf("expected 3 UA attempts, got %d (%v)", len(seenUAs), seenUAs)
	}
}

func TestIPv6ThreeModesLanProxyAndAutoFailoverConfig(t *testing.T) {
	n1, _ := parseProxyLink("anytls://p1@1.1.1.1:443#N1")
	n2, _ := parseProxyLink("hysteria2://p2@2.2.2.2:443#N2")

	// 1. IPv6 reject (safe default) + lan_proxy + auto_failover
	cfgReject := buildSingBoxConfigWithOptions(n1, nil, singBoxBuildOptions{
		RoutingMode:   "bypass_cn",
		DnsTunnel:     true,
		IPv6Mode:      "reject",
		LanProxy:      true,
		AutoFailover:  true,
		FailoverNodes: []*ParsedOutbound{n1, n2},
	})
	inbounds := cfgReject["inbounds"].([]map[string]interface{})
	if inbounds[0]["listen"] != "0.0.0.0" {
		t.Errorf("expected redirect-in listen '0.0.0.0', got %v", inbounds[0]["listen"])
	}
	if inbounds[2]["listen"] != "0.0.0.0" {
		t.Errorf("expected mixed-in listen '0.0.0.0' for lan_proxy=true, got %v", inbounds[2]["listen"])
	}
	dns := cfgReject["dns"].(map[string]interface{})
	if dns["strategy"] != "ipv4_only" {
		t.Errorf("expected ipv4_only strategy in ipv6 reject mode, got %v", dns["strategy"])
	}
	route := cfgReject["route"].(map[string]interface{})
	if route["final"] != "proxy-auto" {
		t.Errorf("expected route final proxy-auto when auto_failover active, got %v", route["final"])
	}

	// 2. Policy API compatibility (/air-api/proxy/policy & legacy ipv6_mode='proxy' fallback to 'reject')
	tmp := t.TempDir()
	mgr := &proxyManager{
		statePath:  filepath.Join(tmp, "state.json"),
		configPath: filepath.Join(tmp, "config.json"),
		proxyBin:   "echo",
		proxyPID:   filepath.Join(tmp, "sb.pid"),
		iptables:   "echo",
	}

	body, _ := json.Marshal(map[string]interface{}{
		"ipv6_mode":     "proxy",
		"lan_proxy":     true,
		"auto_failover": true,
	})
	r := httptest.NewRequest("POST", "/air-api/proxy/policy", bytes.NewReader(body))
	w := httptest.NewRecorder()
	mgr.ServeHTTP(w, r)
	if w.Code != 200 {
		t.Fatalf("POST /policy failed: %d %s", w.Code, w.Body.String())
	}
	if mgr.ipv6ModeEffective() != "reject" || !mgr.state.LanProxy || !mgr.state.AutoFailover {
		t.Errorf("policy update not reflected: mode=%s lan=%v failover=%v", mgr.ipv6ModeEffective(), mgr.state.LanProxy, mgr.state.AutoFailover)
	}

	// Legacy ipv6_reject=false sets mode=direct
	bodyDirect, _ := json.Marshal(map[string]interface{}{"ipv6_reject": false})
	r = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader(bodyDirect))
	w = httptest.NewRecorder()
	mgr.ServeHTTP(w, r)
	if w.Code != 200 || mgr.ipv6ModeEffective() != "direct" {
		t.Errorf("expected legacy ipv6_reject=false to set mode=direct, code=%d mode=%s", w.Code, mgr.ipv6ModeEffective())
	}
}

func TestSingBoxBinaryCheckConfigs(t *testing.T) {
	sbExe := filepath.Join("..", "scratch", "sing-box.exe")
	if _, err := os.Stat(sbExe); err != nil {
		t.Skipf("scratch/sing-box.exe not found at %s, skipping live schema check", sbExe)
	}

	anyOut, err := parseProxyLink("anytls://p@1.1.1.1:443?sni=a.example.com&alpn=h2,http/1.1&insecure=1&fp=chrome#Any")
	if err != nil {
		t.Fatal(err)
	}
	hyOut, err := parseProxyLink("hysteria2://p@2.2.2.2:443?sni=h.example.com&obfs=salamander&obfs-password=opw&mport=10000-20000&upmbps=20&downmbps=100&insecure=1#Hy2")
	if err != nil {
		t.Fatal(err)
	}
	vlessOut, err := parseProxyLink("vless://2298af9d-cfed-4135-b26d-cfa06b95ffdd@3.3.3.3:443?security=reality&type=tcp&flow=xtls-rprx-vision&pbk=AQIDBAUGBwgJCgsMDQ4PEBESExQVFhcYGRobHB0eHyA&sid=1234&sni=cloudflare.com&fp=chrome#VL")
	if err != nil {
		t.Fatal(err)
	}
	huOut, err := parseProxyLink("vless://2298af9d-cfed-4135-b26d-cfa06b95ffdd@4.4.4.4:443?security=tls&type=httpupgrade&host=cdn.example.com&path=/up#HU")
	if err != nil {
		t.Fatal(err)
	}

	cases := []struct {
		name string
		cfg  map[string]interface{}
	}{
		{"anytls_bypass_cn", buildSingBoxConfigWithOptions(anyOut, nil, singBoxBuildOptions{RoutingMode: "bypass_cn", DnsTunnel: true, IPv6Mode: "reject", BypassList: []string{"bing.com", "8.8.8.8/32"}})},
		{"hy2_ipv6_proxy_lan", buildSingBoxConfigWithOptions(hyOut, nil, singBoxBuildOptions{RoutingMode: "global", DnsTunnel: true, IPv6Mode: "proxy", LanProxy: true})},
		{"vless_reality_ipv6_direct", buildSingBoxConfigWithOptions(vlessOut, nil, singBoxBuildOptions{RoutingMode: "bypass_cn", DnsTunnel: false, IPv6Mode: "direct"})},
		{"chain_proxy", buildSingBoxConfigWithChain(huOut, vlessOut, "bypass_cn", nil, true)},
		{"auto_failover_urltest", buildSingBoxConfigWithOptions(anyOut, nil, singBoxBuildOptions{RoutingMode: "bypass_cn", DnsTunnel: true, IPv6Mode: "proxy", AutoFailover: true, FailoverNodes: []*ParsedOutbound{anyOut, hyOut, vlessOut}})},
		{"delay_test_config", buildSingBoxDelayTestConfig(19091, []*ParsedOutbound{anyOut, hyOut, vlessOut})},
	}

	tmpDir := t.TempDir()
	for _, tc := range cases {
		raw, err := json.MarshalIndent(tc.cfg, "", "  ")
		if err != nil {
			t.Fatalf("%s marshal failed: %v", tc.name, err)
		}
		cfgPath := filepath.Join(tmpDir, tc.name+".json")
		if err := os.WriteFile(cfgPath, raw, 0644); err != nil {
			t.Fatal(err)
		}
		cmd := exec.Command(sbExe, "check", "-c", cfgPath)
		out, err := cmd.CombinedOutput()
		if err != nil {
			t.Fatalf("sing-box check failed for %s: %v\nOutput:\n%s\nConfig:\n%s", tc.name, err, string(out), string(raw))
		}
		outStr := string(out)
		if strings.Contains(strings.ToLower(outStr), "deprecated") || strings.Contains(outStr, "FATAL") || strings.Contains(outStr, "ERROR") {
			t.Errorf("sing-box check emitted warning/error for %s:\n%s", tc.name, outStr)
		}
	}
}

func TestSingBoxDelayTestLiveClashAPI(t *testing.T) {
	sbExe := filepath.Join("..", "scratch", "sing-box.exe")
	if _, err := os.Stat(sbExe); err != nil {
		t.Skipf("scratch/sing-box.exe not found, skipping live Clash API test")
	}

	n1, err := parseProxyLink("anytls://p@127.0.0.1:65432#DeadMock")
	if err != nil {
		t.Fatal(err)
	}
	port, err := reserveLoopbackPort()
	if err != nil {
		t.Fatal(err)
	}
	cfg := buildSingBoxDelayTestConfig(port, []*ParsedOutbound{n1})
	raw, _ := json.Marshal(cfg)
	cfgPath := filepath.Join(t.TempDir(), "delay.json")
	if err := os.WriteFile(cfgPath, raw, 0644); err != nil {
		t.Fatal(err)
	}

	ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, sbExe, "run", "-c", cfgPath)
	if err := cmd.Start(); err != nil {
		t.Fatalf("start sing-box failed: %v", err)
	}
	defer func() {
		if cmd.Process != nil {
			_ = cmd.Process.Kill()
		}
		_ = cmd.Wait()
	}()

	apiBase := fmt.Sprintf("http://127.0.0.1:%d", port)
	client := &http.Client{Timeout: 1 * time.Second}
	ready := false
	for i := 0; i < 40; i++ {
		resp, gerr := client.Get(apiBase + "/version")
		if gerr == nil {
			_ = resp.Body.Close()
			if resp.StatusCode == http.StatusOK {
				ready = true
				break
			}
		}
		time.Sleep(100 * time.Millisecond)
	}
	if !ready {
		t.Fatalf("sing-box clash_api /version did not become ready on port %d", port)
	}

	// Verify /proxies/t-0 is registered cleanly
	resp, err := client.Get(apiBase + "/proxies/t-0")
	if err != nil {
		t.Fatalf("GET /proxies/t-0 failed: %v", err)
	}
	_ = resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		t.Fatalf("expected 200 for /proxies/t-0, got %d", resp.StatusCode)
	}
}


func TestResolveServerIPsSortingAndDeduplication(t *testing.T) {
	// 验证不同顺序输入经过 mergeServerIPStrings 后严格升序且去重，消除多 IP DNS 轮询误判漂移
	a := mergeServerIPStrings("203.0.113.5 198.51.100.2 203.0.113.5", "192.0.2.10", "192.0.2.2")
	b := mergeServerIPStrings("192.0.2.2", "198.51.100.2 192.0.2.10", "203.0.113.5")
	if a != b {
		t.Fatalf("expected deterministic sorted merge, got %q vs %q", a, b)
	}
	want := "192.0.2.10 192.0.2.2 198.51.100.2 203.0.113.5"
	if a != want {
		t.Fatalf("expected %q, got %q", want, a)
	}

	// 单 IPv4/纯 IPv6 边界校验
	if got := resolveServerIPs("1.1.1.1"); got != "1.1.1.1" {
		t.Fatalf("expected 1.1.1.1, got %q", got)
	}
	if got := resolveServerIPs("2001:db8::1"); got != "" {
		t.Fatalf("expected empty string for IPv6 input in IPv4 resolver, got %q", got)
	}
}

func TestXrayConfigAndTrueProxyProbe(t *testing.T) {
	// 1. 验证 Xray Outbound 生成（含 allowInsecure、Reality、Chain dialerProxy、socks-in 10808）
	vlessLink := "vless://a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d@hk.example.com:443?type=ws&security=tls&allowInsecure=1&alpn=h2,http/1.1&host=cdn.example.com&path=%2Fws#HK-WS"
	out, err := parseProxyLink(vlessLink)
	if err != nil {
		t.Fatalf("parseVLESS failed: %v", err)
	}
	if out.XrayConfig == nil {
		t.Fatalf("expected XrayConfig to be populated for VLESS")
	}
	if !supportsXrayProtocol("vless") || !supportsXrayProtocol("vmess") || !supportsXrayProtocol("trojan") || !supportsXrayProtocol("shadowsocks") {
		t.Fatalf("expected standard protocols supported by Xray")
	}
	if supportsXrayProtocol("anytls") || supportsXrayProtocol("hysteria2") {
		t.Fatalf("expected anytls/hysteria2 not supported by Xray")
	}

	hopLink := "trojan://secretpass@jp.example.com:443?sni=jp.example.com&insecure=1#JP-Hop"
	hopOut, err := parseProxyLink(hopLink)
	if err != nil {
		t.Fatalf("parseTrojan failed: %v", err)
	}

	xCfg := buildXrayConfigWithOptions(out, hopOut, xrayBuildOptions{
		RoutingMode: "bypass_cn",
		BypassList:  []string{"bing.com", "8.8.8.8/32"},
		DnsTunnel:   true,
		LanProxy:    true,
	})
	inbounds := xCfg["inbounds"].([]map[string]interface{})
	if len(inbounds) != 3 || inbounds[2]["tag"] != "socks-in" || inbounds[2]["listen"] != "0.0.0.0" {
		t.Fatalf("expected 3 xray inbounds with lan socks-in on 0.0.0.0, got %+v", inbounds)
	}
	routing := xCfg["routing"].(map[string]interface{})
	if routing["domainStrategy"] != "AsIs" {
		t.Fatalf("expected AsIs domainStrategy for xray, got %v", routing["domainStrategy"])
	}
	xOutbounds := xCfg["outbounds"].([]map[string]interface{})
	ss := xOutbounds[0]["streamSettings"].(map[string]interface{})
	tlsCfg := ss["tlsSettings"].(map[string]interface{})
	if tlsCfg["allowInsecure"] != true {
		t.Fatalf("expected allowInsecure=true in Xray tlsSettings, got %+v", tlsCfg)
	}
	sockopt := ss["sockopt"].(map[string]interface{})
	if sockopt["dialerProxy"] != "proxy-hop" {
		t.Fatalf("expected dialerProxy=proxy-hop for chained xray outbound")
	}

	// 2. 验证 Xray 延迟探测配置无透明端口冲突且一一映射
	delayCfg := buildXrayDelayTestConfig([]xrayDelayTarget{
		{Port: 31001, Outbound: out},
		{Port: 31002, Outbound: hopOut},
	})
	dIn := delayCfg["inbounds"].([]map[string]interface{})
	dRules := delayCfg["routing"].(map[string]interface{})["rules"].([]map[string]interface{})
	if len(dIn) != 2 || len(dRules) != 2 {
		t.Fatalf("expected 2 probe inbounds and 2 rules, got %d/%d", len(dIn), len(dRules))
	}
	for _, inb := range dIn {
		if inb["listen"] != "127.0.0.1" {
			t.Fatalf("probe inbound must bind 127.0.0.1, got %v", inb["listen"])
		}
		if p := inb["port"].(int); p == proxyTCPPort || p == proxyDNSPort || p == proxySOCKSPort {
			t.Fatalf("probe inbound conflicted with main proxy port %d", p)
		}
	}

	// 3. 真实 SOCKS5 代理 + HTTP 204 穿透探测闭环验证
	http204Srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusNoContent)
	}))
	defer http204Srv.Close()

	socksLn, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer socksLn.Close()

	go func() {
		for {
			c, err := socksLn.Accept()
			if err != nil {
				return
			}
			go func(conn net.Conn) {
				defer conn.Close()
				buf := make([]byte, 260)
				n, err := conn.Read(buf)
				if err != nil || n < 2 || buf[0] != 0x05 {
					return
				}
				_, _ = conn.Write([]byte{0x05, 0x00}) // noauth
				n, err = conn.Read(buf)
				if err != nil || n < 10 || buf[1] != 0x01 {
					return
				}
				var targetHost string
				var portOffset int
				switch buf[3] {
				case 0x01: // IPv4
					targetHost = net.IP(buf[4:8]).String()
					portOffset = 8
				case 0x03: // Domain
					dlen := int(buf[4])
					targetHost = string(buf[5 : 5+dlen])
					portOffset = 5 + dlen
				default:
					return
				}
				port := int(buf[portOffset])<<8 | int(buf[portOffset+1])
				remote, err := net.DialTimeout("tcp", net.JoinHostPort(targetHost, strconv.Itoa(port)), 2*time.Second)
				if err != nil {
					return
				}
				defer remote.Close()
				_, _ = conn.Write([]byte{0x05, 0x00, 0x00, 0x01, 0, 0, 0, 0, 0, 0})
				go func() { _, _ = io.Copy(remote, conn) }()
				_, _ = io.Copy(conn, remote)
			}(c)
		}
	}()

	socksPort := socksLn.Addr().(*net.TCPAddr).Port
	ms := probeViaSOCKS5HTTP204(socksPort, http204Srv.URL, 3*time.Second)
	if ms <= 0 {
		t.Fatalf("expected positive ms from probeViaSOCKS5HTTP204, got %d", ms)
	}
	if deadMS := probeViaSOCKS5HTTP204(socksPort, "http://127.0.0.1:1/fail", 600*time.Millisecond); deadMS != -1 {
		t.Fatalf("expected -1 for unreachable upstream through socks5, got %d", deadMS)
	}
}

func TestDualEngineSwitchAndProtocolGuard(t *testing.T) {
	tmp := t.TempDir()
	mgr := &proxyManager{
		dir:        tmp,
		statePath:  filepath.Join(tmp, "state.json"),
		configPath: filepath.Join(tmp, "config.json"),
		xrayBin:    "echo",
		xrayPID:    filepath.Join(tmp, "xray.pid"),
		singboxBin: "echo",
		singboxPID: filepath.Join(tmp, "sing-box.pid"),
		iptables:   "echo",
	}

	vlessOut, _ := parseProxyLink("vless://11111111-1111-1111-1111-111111111111@v.example.com:443?security=tls#VLESS-Node")
	anyOut, _ := parseProxyLink("anytls://pass@a.example.com:443?sni=a.example.com#AnyTLS-Node")
	mgr.state.Nodes = []ProxyNode{
		{ID: "n-vless", Name: vlessOut.Name, Protocol: "vless", Server: vlessOut.Server, Port: vlessOut.Port, Link: "vless://11111111-1111-1111-1111-111111111111@v.example.com:443?security=tls#VLESS-Node"},
		{ID: "n-any", Name: anyOut.Name, Protocol: "anytls", Server: anyOut.Server, Port: anyOut.Port, Link: "anytls://pass@a.example.com:443?sni=a.example.com#AnyTLS-Node"},
	}
	mgr.state.ActiveNodeID = "n-any"

	// 1. 默认引擎为 xray，60MB 守护红线
	rStatus := httptest.NewRequest("GET", "/air-api/proxy", nil)
	wStatus := httptest.NewRecorder()
	mgr.ServeHTTP(wStatus, rStatus)
	var st proxyStatus
	if err := json.Unmarshal(wStatus.Body.Bytes(), &st); err != nil {
		t.Fatal(err)
	}
	if st.Engine != "xray" || st.CoreName != "xray" || st.MemoryLimitMB != 60 {
		t.Fatalf("expected default xray engine status (60MB), got engine=%s core=%s limit=%d", st.Engine, st.CoreName, st.MemoryLimitMB)
	}

	// 2. 当前选中 AnyTLS 时尝试以 enable=true 启用 xray 必须被保护拦截 (400)
	rGuard := httptest.NewRequest("POST", "/air-api/proxy/engine", strings.NewReader(`{"engine":"xray","enable":true}`))
	wGuard := httptest.NewRecorder()
	mgr.ServeHTTP(wGuard, rGuard)
	if wGuard.Code != 400 {
		t.Fatalf("expected 400 when enabling xray with anytls active node, got %d %s", wGuard.Code, wGuard.Body.String())
	}

	// 3. 在 Xray 引擎下探测 AnyTLS 节点应返回 unsupported 提示
	rTestUnsupported := httptest.NewRequest("POST", "/air-api/proxy/test", strings.NewReader(`{"id":"n-any","engine":"xray"}`))
	wTestUnsupported := httptest.NewRecorder()
	mgr.ServeHTTP(wTestUnsupported, rTestUnsupported)
	var tr map[string]interface{}
	_ = json.Unmarshal(wTestUnsupported.Body.Bytes(), &tr)
	if tr["ok"] != false || tr["delay_type"] != "unsupported" {
		t.Fatalf("expected delay_type=unsupported when probing anytls on xray, got %+v", tr)
	}

	// 4. 切换引擎到 singbox 应成功并将状态切换为 sing-box / 70MB
	rSB := httptest.NewRequest("POST", "/air-api/proxy/engine", strings.NewReader(`{"engine":"singbox","enable":false}`))
	wSB := httptest.NewRecorder()
	mgr.ServeHTTP(wSB, rSB)
	if wSB.Code != 200 {
		t.Fatalf("expected 200 switching to singbox, got %d %s", wSB.Code, wSB.Body.String())
	}

	rStatus2 := httptest.NewRequest("GET", "/air-api/proxy", nil)
	wStatus2 := httptest.NewRecorder()
	mgr.ServeHTTP(wStatus2, rStatus2)
	var st2 proxyStatus
	_ = json.Unmarshal(wStatus2.Body.Bytes(), &st2)
	if st2.Engine != "singbox" || st2.CoreName != "sing-box" || st2.MemoryLimitMB != 70 {
		t.Fatalf("expected singbox engine status (70MB), got engine=%s core=%s limit=%d", st2.Engine, st2.CoreName, st2.MemoryLimitMB)
	}
}

func TestSingBoxParityFixes(t *testing.T) {
	wsLink := "vless://11111111-2222-3333-4444-555555555555@ws.example.com:443?encryption=none&security=tls&type=ws&path=/ws&sni=ws.example.com#WS-Node"
	wsOut, err := parseProxyLink(wsLink)
	if err != nil {
		t.Fatalf("parseProxyLink ws failed: %v", err)
	}
	tlsCfg, ok := wsOut.Config["tls"].(map[string]interface{})
	if !ok {
		t.Fatalf("expected tls config on ws vless")
	}
	alpn, ok := tlsCfg["alpn"].([]string)
	if !ok || len(alpn) != 1 || alpn[0] != "http/1.1" {
		t.Fatalf("expected default alpn [http/1.1] for ws+tls, got %v", tlsCfg["alpn"])
	}

	grpcLink := "vless://11111111-2222-3333-4444-555555555555@grpc.example.com:443?encryption=none&security=tls&type=grpc&serviceName=gun&sni=grpc.example.com#GRPC-Node"
	grpcOut, err := parseProxyLink(grpcLink)
	if err != nil {
		t.Fatalf("parseProxyLink grpc failed: %v", err)
	}
	grpcTLS := grpcOut.Config["tls"].(map[string]interface{})
	grpcALPN, ok := grpcTLS["alpn"].([]string)
	if !ok || len(grpcALPN) != 1 || grpcALPN[0] != "h2" {
		t.Fatalf("expected default alpn [h2] for grpc+tls, got %v", grpcTLS["alpn"])
	}

	cfg := buildSingBoxConfigWithOptions(wsOut, nil, singBoxBuildOptions{
		RoutingMode: "bypass_cn",
		BypassList:  []string{"full:exact.bing.com", "apple.com", "8.8.8.8/32"},
		DnsTunnel:   true,
	})
	rules := cfg["route"].(map[string]interface{})["rules"].([]map[string]interface{})
	var hasHijackFirst, hasExact, hasSuffix, hasNodeDirect bool
	if len(rules) > 0 && rules[0]["action"] == "hijack-dns" {
		hasHijackFirst = true
	}
	for _, r := range rules {
		if r["outbound"] != "direct" {
			continue
		}
		if ds, ok := r["domain"].([]string); ok {
			for _, d := range ds {
				if d == "exact.bing.com" {
					hasExact = true
				}
				if d == "ws.example.com" {
					hasNodeDirect = true
				}
			}
		}
		if sfx, ok := r["domain_suffix"].([]string); ok {
			for _, d := range sfx {
				if d == "apple.com" {
					hasSuffix = true
				}
			}
		}
	}
	if !hasHijackFirst || !hasExact || !hasSuffix || !hasNodeDirect {
		t.Fatalf("missing parity rules: hijackFirst=%v exact=%v suffix=%v nodeDirect=%v", hasHijackFirst, hasExact, hasSuffix, hasNodeDirect)
	}
}
