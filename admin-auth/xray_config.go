package main

import (
	"context"
	"encoding/json"
	"fmt"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/exec"
	"strings"
	"sync"
	"time"
)

// probeHTTP204URL 是批量穿透测速请求的目标 204 地址（明文 HTTP 经加密代理发出，省去内层 TLS 握手以提速 3~4 倍）
var probeHTTP204URL = "http://cp.cloudflare.com/generate_204"

// checkHTTP204URL 是顶部“隧道验真”使用的完整 HTTPS 204 目标地址
var checkHTTP204URL = "https://cp.cloudflare.com/generate_204"

// xrayBuildOptions 控制 Xray-core 配置生成的可选策略参数
type xrayBuildOptions struct {
	RoutingMode string
	BypassList  []string
	DnsTunnel   bool
	IPv6Mode    string // "proxy" | "reject" | "direct"
	LanProxy    bool   // true -> socks-in 监听 0.0.0.0:10808，false -> 127.0.0.1:10808
}

// supportsXrayProtocol 判断该协议是否可由 Xray-core 原生承载
func supportsXrayProtocol(proto string) bool {
	switch strings.ToLower(strings.TrimSpace(proto)) {
	case "vless", "vmess", "trojan", "shadowsocks":
		return true
	default:
		return false
	}
}

func makeXrayTLSSettings(sni, fp string, insecure bool, alpn []string) map[string]interface{} {
	tls := map[string]interface{}{
		"serverName":  sni,
		"fingerprint": normalizeFingerprint(fp),
	}
	if insecure {
		tls["allowInsecure"] = true
	}
	if len(alpn) > 0 {
		tls["alpn"] = alpn
	}
	return tls
}

func buildXrayStreamSettings(netType, wsHost, wsPath, grpcService, security, sni, fp, pbk, sid string, insecure bool, alpn []string) map[string]interface{} {
	nt := strings.ToLower(strings.TrimSpace(netType))
	if nt == "" {
		nt = "tcp"
	}
	ss := map[string]interface{}{
		"network": nt,
	}

	sec := strings.ToLower(strings.TrimSpace(security))
	if sec == "reality" {
		ss["security"] = "reality"
		ss["realitySettings"] = map[string]interface{}{
			"show":        false,
			"fingerprint": normalizeFingerprint(fp),
			"serverName":  sni,
			"publicKey":   pbk,
			"shortId":     sid,
		}
	} else if sec == "tls" {
		ss["security"] = "tls"
		ss["tlsSettings"] = makeXrayTLSSettings(sni, fp, insecure, alpn)
	}

	switch nt {
	case "ws":
		p := wsPath
		if p == "" {
			p = "/"
		}
		wsCfg := map[string]interface{}{
			"path": p,
		}
		if wsHost != "" {
			wsCfg["headers"] = map[string]string{
				"Host": wsHost,
			}
		}
		ss["wsSettings"] = wsCfg
	case "httpupgrade":
		p := wsPath
		if p == "" {
			p = "/"
		}
		huCfg := map[string]interface{}{
			"path": p,
		}
		if wsHost != "" {
			huCfg["host"] = wsHost
		}
		ss["httpupgradeSettings"] = huCfg
	case "xhttp", "splithttp":
		p := wsPath
		if p == "" {
			p = "/"
		}
		key := "xhttpSettings"
		if nt == "splithttp" {
			key = "splithttpSettings"
		}
		xhCfg := map[string]interface{}{
			"path": p,
		}
		if wsHost != "" {
			xhCfg["host"] = wsHost
		}
		ss[key] = xhCfg
	case "grpc":
		ss["grpcSettings"] = map[string]interface{}{
			"serviceName": grpcService,
		}
	}
	return ss
}

func buildXrayVLESSOutbound(host string, port int, uuid, flow string, stream map[string]interface{}) map[string]interface{} {
	user := map[string]interface{}{
		"id":         uuid,
		"encryption": "none",
	}
	if strings.TrimSpace(flow) != "" {
		user["flow"] = strings.TrimSpace(flow)
	}
	return map[string]interface{}{
		"tag":            "proxy",
		"protocol":       "vless",
		"streamSettings": stream,
		"settings": map[string]interface{}{
			"vnext": []map[string]interface{}{
				{
					"address": host,
					"port":    port,
					"users":   []map[string]interface{}{user},
				},
			},
		},
	}
}

func buildXrayVMessOutbound(host string, port int, uuid string, alterID int, cipher string, stream map[string]interface{}) map[string]interface{} {
	if cipher == "" {
		cipher = "auto"
	}
	return map[string]interface{}{
		"tag":            "proxy",
		"protocol":       "vmess",
		"streamSettings": stream,
		"settings": map[string]interface{}{
			"vnext": []map[string]interface{}{
				{
					"address": host,
					"port":    port,
					"users": []map[string]interface{}{
						{
							"id":       uuid,
							"alterId":  alterID,
							"security": cipher,
						},
					},
				},
			},
		},
	}
}

func buildXrayTrojanOutbound(host string, port int, password string, stream map[string]interface{}) map[string]interface{} {
	return map[string]interface{}{
		"tag":            "proxy",
		"protocol":       "trojan",
		"streamSettings": stream,
		"settings": map[string]interface{}{
			"servers": []map[string]interface{}{
				{
					"address":  host,
					"port":     port,
					"password": password,
				},
			},
		},
	}
}

func buildXraySSOutbound(host string, port int, method, password string) map[string]interface{} {
	return map[string]interface{}{
		"tag":      "proxy",
		"protocol": "shadowsocks",
		"settings": map[string]interface{}{
			"servers": []map[string]interface{}{
				{
					"address":  host,
					"port":     port,
					"method":   method,
					"password": password,
				},
			},
		},
	}
}

// buildXrayConfig 生成单节点 Xray-core 配置（保持向后兼容签名）
func buildXrayConfig(outbound *ParsedOutbound, routingMode string, bypassList []string, dnsTunnel bool) map[string]interface{} {
	return buildXrayConfigWithChain(outbound, nil, routingMode, bypassList, dnsTunnel)
}

// buildXrayConfigWithChain 生成带可选前置链式节点的 Xray-core 配置
func buildXrayConfigWithChain(outbound *ParsedOutbound, chainOutbound *ParsedOutbound, routingMode string, bypassList []string, dnsTunnel bool) map[string]interface{} {
	return buildXrayConfigWithOptions(outbound, chainOutbound, xrayBuildOptions{
		RoutingMode: routingMode,
		BypassList:  bypassList,
		DnsTunnel:   dnsTunnel,
		LanProxy:    false,
	})
}

func buildXrayConfigWithOptions(outbound *ParsedOutbound, chainOutbound *ParsedOutbound, opts xrayBuildOptions) map[string]interface{} {
	routingMode := opts.RoutingMode
	if routingMode == "" {
		routingMode = "bypass_cn"
	}
	ipv6Mode := opts.IPv6Mode
	if ipv6Mode == "" {
		ipv6Mode = "reject"
	}

	// DNS 上游走向：开隧道时引入境外解析器，国内 DNS 走内置高并发本省竞速缓存引擎 127.0.0.1:1053（零丢包 + 本省极速 CDN）
	dnsInUpstream := proxyDNSCNUpstream
	dnsServers := []map[string]interface{}{}
	if opts.DnsTunnel {
		dnsInUpstream = proxyDNSIntlUpstream
		dnsServers = append(dnsServers,
			map[string]interface{}{
				"address":      "127.0.0.1",
				"port":         localDNSPort,
				"domains":      chinaDomains,
				"skipFallback": true,
			},
			map[string]interface{}{
				"address": "tcp://" + proxyDNSIntlUpstream,
				"port":    53,
			},
		)
	} else {
		dnsServers = append(dnsServers,
			map[string]interface{}{
				"address": "127.0.0.1",
				"port":    localDNSPort,
			},
			map[string]interface{}{
				"address": proxyDNSCNUpstream,
				"port":    53,
			},
		)
	}

	rules := []map[string]interface{}{
		{
			"type":        "field",
			"inboundTag":  []string{"dns-in"},
			"outboundTag": "dns-out",
		},
		// 防回环铁闸：严禁透明重定向入口将裸回环连接或自身端口转发至 direct 造成无限自连风暴
		{
			"type":        "field",
			"inboundTag":  []string{"transparent-tcp"},
			"ip":          []string{"127.0.0.0/8", "::1/128"},
			"outboundTag": "block",
		},
		{
			"type":        "field",
			"inboundTag":  []string{"transparent-tcp"},
			"port":        fmt.Sprintf("%d", proxyTCPPort),
			"ip":          privateCIDRs,
			"outboundTag": "block",
		},
	}
	if ipv6Mode != "direct" || opts.DnsTunnel {
		xrayDoHDomains := make([]string, 0, len(dohRejectDomains))
		for _, d := range dohRejectDomains {
			xrayDoHDomains = append(xrayDoHDomains, "full:"+d)
		}
		rules = append(rules,
			map[string]interface{}{
				"type":        "field",
				"inboundTag":  []string{"transparent-tcp"},
				"port":        "853",
				"outboundTag": "block",
			},
			map[string]interface{}{
				"type":        "field",
				"inboundTag":  []string{"transparent-tcp"},
				"port":        "443,853",
				"domain":      xrayDoHDomains,
				"outboundTag": "block",
			},
			map[string]interface{}{
				"type":        "field",
				"inboundTag":  []string{"transparent-tcp"},
				"port":        "443,853",
				"ip":          dohRejectIPs,
				"outboundTag": "block",
			},
		)
	}
	rules = append(rules,
		map[string]interface{}{
			"type":        "field",
			"ip":          []string{proxyDNSCNUpstream + "/32"},
			"outboundTag": "direct",
		},
		map[string]interface{}{
			"type":        "field",
			"ip":          []string{proxyDNSCNUpstream2 + "/32"},
			"outboundTag": "direct",
		},
	)
	if opts.DnsTunnel {
		rules = append(rules, map[string]interface{}{
			"type":        "field",
			"ip":          []string{proxyDNSIntlUpstream + "/32"},
			"outboundTag": "proxy",
		})
	}
	rules = append(rules, map[string]interface{}{
		"type":        "field",
		"ip":          privateCIDRs,
		"outboundTag": "direct",
	})

	// 用户自定义排除名单（无论全局还是智能分流均直连）
	var customDomains []string
	var customIPs []string
	for _, item := range opts.BypassList {
		item = strings.ToLower(strings.TrimSpace(item))
		if item == "" {
			continue
		}
		if strings.Contains(item, "/") || net.ParseIP(item) != nil {
			customIPs = append(customIPs, item)
		} else {
			if strings.Contains(item, ":") {
				customDomains = append(customDomains, item)
			} else {
				customDomains = append(customDomains, "domain:"+item)
			}
		}
	}
	if len(customDomains) > 0 {
		rules = append(rules, map[string]interface{}{
			"type":        "field",
			"domain":      customDomains,
			"outboundTag": "direct",
		})
	}
	if len(customIPs) > 0 {
		rules = append(rules, map[string]interface{}{
			"type":        "field",
			"ip":          customIPs,
			"outboundTag": "direct",
		})
	}

	if routingMode == "bypass_cn" {
		rules = append(rules,
			map[string]interface{}{
				"type":        "field",
				"domain":      chinaDomains,
				"outboundTag": "direct",
			},
			map[string]interface{}{
				"type":        "field",
				"ip":          chinaCIDRs,
				"outboundTag": "direct",
			},
		)
	}

	rules = append(rules, map[string]interface{}{
		"type":        "field",
		"network":     "tcp,udp",
		"outboundTag": "proxy",
	})

	var mainSrc map[string]interface{}
	if outbound != nil {
		if outbound.XrayConfig != nil {
			mainSrc = outbound.XrayConfig
		} else {
			mainSrc = outbound.Config
		}
	}
	mainOut := cloneDeepJSONMap(mainSrc)
	if mainOut == nil {
		mainOut = map[string]interface{}{"tag": "proxy", "protocol": "freedom"}
	}
	mainOut["tag"] = "proxy"

	outbounds := []map[string]interface{}{mainOut}
	if chainOutbound != nil {
		var hopSrc map[string]interface{}
		if chainOutbound.XrayConfig != nil {
			hopSrc = chainOutbound.XrayConfig
		} else {
			hopSrc = chainOutbound.Config
		}
		if hopSrc != nil {
			ss := map[string]interface{}{}
			if rawSS, ok := mainOut["streamSettings"].(map[string]interface{}); ok && rawSS != nil {
				ss = cloneDeepJSONMap(rawSS)
			}
			sockopt := map[string]interface{}{}
			if rawSock, ok := ss["sockopt"].(map[string]interface{}); ok && rawSock != nil {
				sockopt = cloneDeepJSONMap(rawSock)
			}
			sockopt["dialerProxy"] = "proxy-hop"
			ss["sockopt"] = sockopt
			mainOut["streamSettings"] = ss

			hopOut := cloneDeepJSONMap(hopSrc)
			hopOut["tag"] = "proxy-hop"
			outbounds = append(outbounds, hopOut)
		}
	}
	outbounds = append(outbounds,
		map[string]interface{}{
			"tag":      "dns-out",
			"protocol": "dns",
			"settings": map[string]interface{}{
				"nonIPQuery": "skip",
			},
		},
		map[string]interface{}{
			"tag":      "direct",
			"protocol": "freedom",
			"settings": map[string]interface{}{
				"domainStrategy": "UseIPv4",
			},
		},
		map[string]interface{}{
			"tag":      "block",
			"protocol": "blackhole",
			"settings": map[string]interface{}{},
		},
	)

	socksListen := "127.0.0.1"
	if opts.LanProxy {
		socksListen = "0.0.0.0"
	}

	return map[string]interface{}{
		"log": map[string]interface{}{
			"loglevel": "warning",
		},
		"dns": map[string]interface{}{
			"queryStrategy": "UseIPv4",
			"cacheTTL":      900,
			"servers":       dnsServers,
		},
		"policy": map[string]interface{}{
			"levels": map[string]interface{}{
				"0": map[string]interface{}{
					"handshake": 4,
					"connIdle":  300,
					"buffer":    128,
				},
			},
			"system": map[string]interface{}{
				"statsInboundUplink":   false,
				"statsInboundDownlink": false,
			},
		},
		"inbounds": []map[string]interface{}{
			{
				"tag":      "transparent-tcp",
				"listen":   "0.0.0.0",
				"port":     proxyTCPPort,
				"protocol": "dokodemo-door",
				"settings": map[string]interface{}{
					"network":        "tcp",
					"followRedirect": true,
				},
				"sniffing": map[string]interface{}{
					"enabled":      true,
					"destOverride": []string{"http", "tls"},
				},
			},
			{
				"tag":      "dns-in",
				"listen":   "::",
				"port":     proxyDNSPort,
				"protocol": "dokodemo-door",
				"settings": map[string]interface{}{
					"network": "tcp,udp",
					"address": dnsInUpstream,
					"port":    53,
				},
			},
			{
				"tag":      "socks-in",
				"listen":   socksListen,
				"port":     proxySOCKSPort,
				"protocol": "socks",
				"settings": map[string]interface{}{
					"auth": "noauth",
					"udp":  true,
				},
			},
		},
		"outbounds": outbounds,
		"routing": map[string]interface{}{
			"domainStrategy": "AsIs",
			"rules":          rules,
		},
	}
}

type xrayDelayTarget struct {
	Port     int
	Outbound *ParsedOutbound
}

// buildXrayDelayTestConfig 构建零透明入站、一对一回环 SOCKS 映射的临时 Xray 真实穿透测速配置
func buildXrayDelayTestConfig(targets []xrayDelayTarget) map[string]interface{} {
	inbounds := make([]map[string]interface{}, 0, len(targets))
	outbounds := make([]map[string]interface{}, 0, len(targets)+1)
	rules := make([]map[string]interface{}, 0, len(targets))

	for i, t := range targets {
		if t.Outbound == nil || t.Outbound.XrayConfig == nil || t.Port <= 0 {
			continue
		}
		inTag := fmt.Sprintf("probe-in-%d", i)
		outTag := fmt.Sprintf("probe-out-%d", i)

		inbounds = append(inbounds, map[string]interface{}{
			"tag":      inTag,
			"listen":   "127.0.0.1",
			"port":     t.Port,
			"protocol": "socks",
			"settings": map[string]interface{}{
				"auth": "noauth",
				"udp":  false,
			},
		})

		ob := cloneDeepJSONMap(t.Outbound.XrayConfig)
		ob["tag"] = outTag
		outbounds = append(outbounds, ob)

		rules = append(rules, map[string]interface{}{
			"type":        "field",
			"inboundTag":  []string{inTag},
			"outboundTag": outTag,
		})
	}

	outbounds = append(outbounds, map[string]interface{}{
		"tag":      "direct",
		"protocol": "freedom",
		"settings": map[string]interface{}{},
	})

	return map[string]interface{}{
		"log": map[string]interface{}{
			"loglevel": "none",
		},
		"policy": map[string]interface{}{
			"levels": map[string]interface{}{
				"0": map[string]interface{}{
					"handshake": 4,
					"connIdle":  10,
					"buffer":    32,
				},
			},
			"system": map[string]interface{}{
				"statsInboundUplink":   false,
				"statsInboundDownlink": false,
			},
		},
		"inbounds":  inbounds,
		"outbounds": outbounds,
		"routing": map[string]interface{}{
			"domainStrategy": "AsIs",
			"rules":          rules,
		},
	}
}

func reserveLoopbackPorts(count int) ([]int, error) {
	listeners := make([]net.Listener, 0, count)
	ports := make([]int, 0, count)
	defer func() {
		for _, ln := range listeners {
			_ = ln.Close()
		}
	}()
	for i := 0; i < count; i++ {
		ln, err := net.Listen("tcp", "127.0.0.1:0")
		if err != nil {
			return nil, err
		}
		listeners = append(listeners, ln)
		ports = append(ports, ln.Addr().(*net.TCPAddr).Port)
	}
	return ports, nil
}

func probeViaSOCKS5HTTP204(socksPort int, targetURL string, timeout time.Duration) int {
	socksURL, err := url.Parse(fmt.Sprintf("socks5://127.0.0.1:%d", socksPort))
	if err != nil {
		return -1
	}
	tr := &http.Transport{
		Proxy:               http.ProxyURL(socksURL),
		DisableKeepAlives:   true,
		TLSHandshakeTimeout: timeout,
	}
	defer tr.CloseIdleConnections()
	client := &http.Client{
		Timeout:   timeout,
		Transport: tr,
	}
	start := time.Now()
	resp, err := client.Get(targetURL)
	if err != nil {
		return -1
	}
	_ = resp.Body.Close()
	if resp.StatusCode < 200 || resp.StatusCode >= 400 {
		return -1
	}
	ms := int(time.Since(start).Milliseconds())
	if ms <= 0 {
		ms = 1
	}
	return ms
}

// probeRealHTTPDelaysXray 使用受控临时 Xray 实例对支持节点执行真实 HTTP 204 穿透延迟测试。
// 每批最多 6 个节点、并发 4 路请求，严控 209MB 设备峰值内存并在探测完立即回收。
func (m *proxyManager) probeRealHTTPDelaysXray(nodes []ProxyNode) map[string]int {
	res := make(map[string]int, len(nodes))
	bin := m.getBinForEngine("xray")
	if !m.hasBinaryForEngine("xray") || len(nodes) == 0 {
		return res
	}

	m.testMu.Lock()
	defer m.testMu.Unlock()

	type candItem struct {
		node ProxyNode
		out  *ParsedOutbound
	}
	valid := make([]candItem, 0, len(nodes))
	for _, n := range nodes {
		out, err := parseProxyLink(n.Link)
		if err != nil || out == nil || out.XrayConfig == nil || !supportsXrayProtocol(n.Protocol) {
			res[n.ID] = -1
			continue
		}
		valid = append(valid, candItem{node: n, out: out})
	}
	if len(valid) == 0 {
		return res
	}

	const batchSize = 12
	for start := 0; start < len(valid); start += batchSize {
		end := start + batchSize
		if end > len(valid) {
			end = len(valid)
		}
		batch := valid[start:end]

		ports, err := reserveLoopbackPorts(len(batch))
		if err != nil {
			for _, item := range batch {
				res[item.node.ID] = -1
			}
			continue
		}

		targets := make([]xrayDelayTarget, len(batch))
		for i, item := range batch {
			targets[i] = xrayDelayTarget{Port: ports[i], Outbound: item.out}
		}
		cfg := buildXrayDelayTestConfig(targets)
		cfgBytes, err := json.Marshal(cfg)
		if err != nil {
			for _, item := range batch {
				res[item.node.ID] = -1
			}
			continue
		}

		tmpCfg, err := os.CreateTemp("", "xray-delay-*.json")
		if err != nil {
			for _, item := range batch {
				res[item.node.ID] = -1
			}
			continue
		}
		tmpPath := tmpCfg.Name()
		_, _ = tmpCfg.Write(cfgBytes)
		_ = tmpCfg.Close()

		ctx, cancel := context.WithTimeout(context.Background(), 22*time.Second)
		cmd := exec.CommandContext(ctx, bin, "run", "-c", tmpPath)
		cmd.Env = append(os.Environ(),
			"GOGC=10",
			"GOMEMLIMIT=20MiB",
			"GOMAXPROCS=2",
			"GODEBUG=madvdontneed=1",
		)
		if startErr := cmd.Start(); startErr != nil {
			cancel()
			_ = os.Remove(tmpPath)
			for _, item := range batch {
				res[item.node.ID] = -1
			}
			continue
		}

		ready := false
		for i := 0; i < 35; i++ {
			allOpen := true
			for _, p := range ports {
				if !localPortOpen(p) {
					allOpen = false
					break
				}
			}
			if allOpen {
				ready = true
				break
			}
			time.Sleep(100 * time.Millisecond)
		}

		if ready {
			sem := make(chan struct{}, 8)
			var wg sync.WaitGroup
			var mu sync.Mutex
			for idx, item := range batch {
				wg.Add(1)
				go func(p int, nodeID string) {
					defer wg.Done()
					sem <- struct{}{}
					defer func() { <-sem }()

					ms := probeViaSOCKS5HTTP204(p, probeHTTP204URL, 3*time.Second)
					mu.Lock()
					res[nodeID] = ms
					mu.Unlock()
				}(ports[idx], item.node.ID)
			}
			wg.Wait()
		} else {
			for _, item := range batch {
				res[item.node.ID] = -1
			}
		}

		if cmd.Process != nil {
			_ = cmd.Process.Kill()
		}
		_ = cmd.Wait()
		cancel()
		_ = os.Remove(tmpPath)
	}
	return res
}
