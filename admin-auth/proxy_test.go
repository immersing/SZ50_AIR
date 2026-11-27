package main

import (
	"bytes"
	"encoding/base64"
	"encoding/json"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"testing"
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

	cfg := buildXrayConfig(out, "bypass_cn", nil, true)
	inbounds := cfg["inbounds"].([]map[string]interface{})
	if len(inbounds) != 3 {
		t.Errorf("expected 3 inbounds (tcp-redirect, dns, socks), got %d", len(inbounds))
	}

	// DNS 走内置 DNS 模块：国内域名本地直连解析，其余经隧道到境外解析器
	inboundPort := map[string]int{}
	for _, ib := range inbounds {
		if tag, ok := ib["tag"].(string); ok {
			if p, ok := ib["port"].(int); ok {
				inboundPort[tag] = p
			}
		}
	}
	if inboundPort["transparent-tcp"] != proxyTCPPort {
		t.Errorf("expected transparent-tcp on port %d, got %d", proxyTCPPort, inboundPort["transparent-tcp"])
	}
	if inboundPort["dns-in"] != proxyDNSPort {
		t.Errorf("expected dns-in on port %d, got %d", proxyDNSPort, inboundPort["dns-in"])
	}

	routing := cfg["routing"].(map[string]interface{})
	rules := routing["rules"].([]map[string]interface{})
	// bypass_cn: dns-in→dns-out, cn/intl upstream, private CIDR, china domains, china CIDRs, catch-all
	if len(rules) < 7 {
		t.Errorf("expected at least 7 routing rules in bypass_cn mode, got %d", len(rules))
	}
	// DNS 入口必须交给内置 DNS 模块
	dnsToModule := false
	for _, r := range rules {
		if tags, ok := r["inboundTag"].([]string); ok && len(tags) == 1 && tags[0] == "dns-in" {
			if r["outboundTag"] == "dns-out" {
				dnsToModule = true
			}
		}
	}
	if !dnsToModule {
		t.Errorf("expected dns-in inbound to route to dns-out")
	}
	// 内置 DNS 模块的上游查询：国内解析器直连、境外解析器走隧道
	cnDirect, intlProxy := false, false
	for _, r := range rules {
		if ips, ok := r["ip"].([]string); ok && len(ips) == 1 {
			if ips[0] == proxyDNSCNUpstream+"/32" && r["outboundTag"] == "direct" {
				cnDirect = true
			}
			if ips[0] == proxyDNSIntlUpstream+"/32" && r["outboundTag"] == "proxy" {
				intlProxy = true
			}
		}
	}
	if !cnDirect || !intlProxy {
		t.Errorf("expected DNS upstream routing (cn→direct, intl→proxy), got cn=%v intl=%v", cnDirect, intlProxy)
	}
	// dns 配置块与 dns 出站必须存在
	dnsCfg, ok := cfg["dns"].(map[string]interface{})
	if !ok {
		t.Fatalf("expected dns config block")
	}
	srvList, ok := dnsCfg["servers"].([]map[string]interface{})
	if !ok || len(srvList) != 2 {
		t.Fatalf("expected 2 dns servers, got %v", dnsCfg["servers"])
	}
	if srvList[0]["address"] != proxyDNSCNUpstream || srvList[0]["skipFallback"] != true {
		t.Errorf("expected first dns server %s with skipFallback, got %v", proxyDNSCNUpstream, srvList[0])
	}
	expectedIntlDNS := "tcp://" + proxyDNSIntlUpstream
	if srvList[1]["address"] != expectedIntlDNS {
		t.Errorf("expected second dns server %s, got %v", expectedIntlDNS, srvList[1])
	}
	dnsOutbound := false
	for _, ob := range cfg["outbounds"].([]map[string]interface{}) {
		if ob["tag"] == "dns-out" && ob["protocol"] == "dns" {
			dnsOutbound = true
		}
	}
	if !dnsOutbound {
		t.Errorf("expected a dns-out outbound with protocol dns")
	}

	// 关闭 DNS 隧道：只保留国内解析器，且不再下发境外解析器的出站规则
	cfgNoTunnel := buildXrayConfig(out, "bypass_cn", nil, false)
	srvNoTunnel, ok := cfgNoTunnel["dns"].(map[string]interface{})["servers"].([]map[string]interface{})
	if !ok || len(srvNoTunnel) < 1 || srvNoTunnel[0]["address"] != proxyDNSCNUpstream {
		t.Errorf("expected cn dns servers when dns tunnel off, got %v", cfgNoTunnel["dns"])
	}
	if _, hasDomains := srvNoTunnel[0]["domains"]; hasDomains {
		t.Errorf("expected no domain restriction when dns tunnel off")
	}
	for _, r := range cfgNoTunnel["routing"].(map[string]interface{})["rules"].([]map[string]interface{}) {
		if ips, ok := r["ip"].([]string); ok && len(ips) == 1 && ips[0] == proxyDNSIntlUpstream+"/32" {
			t.Errorf("expected no intl dns upstream route when dns tunnel off")
		}
	}

	// Test global mode
	cfgGlobal := buildXrayConfig(out, "global", nil, true)
	rulesGlobal := cfgGlobal["routing"].(map[string]interface{})["rules"].([]map[string]interface{})
	if len(rulesGlobal) >= len(rules) {
		t.Errorf("global mode should have fewer rules than bypass_cn mode")
	}

	// Test custom bypass list in both global and bypass_cn modes
	customList := []string{"www.bing.com", "bing.com", "204.79.197.200"}
	cfgBypassGlobal := buildXrayConfig(out, "global", customList, true)
	rulesBypassGlobal := cfgBypassGlobal["routing"].(map[string]interface{})["rules"].([]map[string]interface{})
	foundBing := false
	foundIP := false
	for _, r := range rulesBypassGlobal {
		if r["outboundTag"] == "direct" {
			if doms, ok := r["domain"].([]string); ok {
				for _, d := range doms {
					if d == "domain:www.bing.com" || d == "domain:bing.com" {
						foundBing = true
					}
				}
			}
			if ips, ok := r["ip"].([]string); ok {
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
	ss := out.Config["streamSettings"].(map[string]interface{})
	rs := ss["realitySettings"].(map[string]interface{})
	if rs["fingerprint"] != "ios" {
		t.Errorf("expected reality fingerprint=ios, got %v", rs["fingerprint"])
	}

	// 2. VLESS + Reality default fp=chrome when omitted
	out, err = parseProxyLink("vless://2298af9d-cfed-4135-b26d-cfa06b95ffdd@example.com:443?security=reality&type=tcp&pbk=abc&sid=1234&sni=cloudflare.com#test2")
	if err != nil {
		t.Fatalf("parse vless reality without fp failed: %v", err)
	}
	ss = out.Config["streamSettings"].(map[string]interface{})
	rs = ss["realitySettings"].(map[string]interface{})
	if rs["fingerprint"] != "chrome" {
		t.Errorf("expected default reality fingerprint=chrome, got %v", rs["fingerprint"])
	}

	// 3. VLESS + TLS explicit fp=firefox
	out, err = parseProxyLink("vless://2298af9d-cfed-4135-b26d-cfa06b95ffdd@example.com:443?security=tls&type=ws&fp=firefox&sni=cdn.example.com#test3")
	if err != nil {
		t.Fatalf("parse vless tls failed: %v", err)
	}
	ss = out.Config["streamSettings"].(map[string]interface{})
	ts := ss["tlsSettings"].(map[string]interface{})
	if ts["fingerprint"] != "firefox" {
		t.Errorf("expected tls fingerprint=firefox, got %v", ts["fingerprint"])
	}

	// 4. Trojan + TLS explicit fp=safari
	out, err = parseProxyLink("trojan://secret@example.com:443?sni=example.com&fp=safari#test4")
	if err != nil {
		t.Fatalf("parse trojan failed: %v", err)
	}
	ss = out.Config["streamSettings"].(map[string]interface{})
	ts = ss["tlsSettings"].(map[string]interface{})
	if ts["fingerprint"] != "safari" {
		t.Errorf("expected trojan fingerprint=safari, got %v", ts["fingerprint"])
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

	cfg := buildXrayConfigWithChain(exitOut, hopOut, "bypass_cn", nil, true)
	outbounds := cfg["outbounds"].([]map[string]interface{})

	var foundProxy, foundHop bool
	for _, ob := range outbounds {
		if ob["tag"] == "proxy" {
			foundProxy = true
			ss, _ := ob["streamSettings"].(map[string]interface{})
			sock, _ := ss["sockopt"].(map[string]interface{})
			if sock["dialerProxy"] != "proxy-hop" {
				t.Errorf("expected proxy outbound sockopt.dialerProxy=proxy-hop, got %v", sock)
			}
		}
		if ob["tag"] == "proxy-hop" {
			foundHop = true
			if ob["protocol"] != "trojan" {
				t.Errorf("expected proxy-hop protocol trojan, got %v", ob["protocol"])
			}
		}
	}
	if !foundProxy || !foundHop {
		t.Fatalf("expected both proxy (%v) and proxy-hop (%v) outbounds", foundProxy, foundHop)
	}

	// Ensure original exitOut.Config wasn't mutated
	origSS, _ := exitOut.Config["streamSettings"].(map[string]interface{})
	if _, hasSock := origSS["sockopt"]; hasSock {
		t.Errorf("expected original outbound streamSettings not to be mutated with sockopt")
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
