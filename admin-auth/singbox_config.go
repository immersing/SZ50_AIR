package main

import (
	"bufio"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"net"
	"net/url"
	"strconv"
	"strings"
)

// singBoxBuildOptions 控制 sing-box v1.13.21 配置生成的所有策略选项
type singBoxBuildOptions struct {
	RoutingMode   string
	BypassList    []string
	DnsTunnel     bool
	IPv6Mode      string            // "proxy" | "reject" | "direct"
	LanProxy      bool              // true -> mixed-in 监听 0.0.0.0:10808；false -> 127.0.0.1:10808
	AutoFailover  bool              // true -> 启用 urltest 故障转移组
	FailoverNodes []*ParsedOutbound // 开启 AutoFailover 时附带的候选节点列表（含主节点）
}

// buildSingBoxConfig 生成单节点 sing-box 配置（向后兼容旧签名）
func buildSingBoxConfig(outbound *ParsedOutbound, routingMode string, bypassList []string, dnsTunnel bool) map[string]interface{} {
	return buildSingBoxConfigWithChain(outbound, nil, routingMode, bypassList, dnsTunnel)
}

// buildSingBoxConfigWithChain 生成带链式代理的 sing-box 配置
func buildSingBoxConfigWithChain(outbound *ParsedOutbound, chainOutbound *ParsedOutbound, routingMode string, bypassList []string, dnsTunnel bool) map[string]interface{} {
	return buildSingBoxConfigWithOptions(outbound, chainOutbound, singBoxBuildOptions{
		RoutingMode: routingMode,
		BypassList:  bypassList,
		DnsTunnel:   dnsTunnel,
		IPv6Mode:    "reject",
		LanProxy:    false,
	})
}

func stripDomainPrefix(d string) string {
	d = strings.TrimSpace(strings.ToLower(d))
	d = strings.TrimPrefix(d, "domain:")
	d = strings.TrimPrefix(d, "full:")
	d = strings.TrimPrefix(d, ".")
	return d
}

func buildChinaDomainSuffixes() []string {
	out := make([]string, 0, len(chinaDomains))
	seen := make(map[string]bool, len(chinaDomains))
	for _, raw := range chinaDomains {
		d := stripDomainPrefix(raw)
		if d != "" && !seen[d] {
			seen[d] = true
			out = append(out, d)
		}
	}
	return out
}

func cloneDeepJSONMap(src map[string]interface{}) map[string]interface{} {
	if src == nil {
		return nil
	}
	raw, err := json.Marshal(src)
	if err != nil {
		return cloneShallowMap(src)
	}
	var dst map[string]interface{}
	if err := json.Unmarshal(raw, &dst); err != nil {
		return cloneShallowMap(src)
	}
	return dst
}

// buildSingBoxConfigWithOptions 构建严格符合 sing-box v1.13.21 零废弃字段规范的配置
func buildSingBoxConfigWithOptions(outbound *ParsedOutbound, chainOutbound *ParsedOutbound, opts singBoxBuildOptions) map[string]interface{} {
	routingMode := opts.RoutingMode
	if routingMode == "" {
		routingMode = "bypass_cn"
	}
	ipv6Mode := opts.IPv6Mode
	if ipv6Mode == "" {
		ipv6Mode = "reject"
	}

	// 1. 解析用户自定义排除名单（精确区分 full: 与后缀匹配，与 Xray 逻辑一致）
	var customExactDomains []string
	var customSuffixDomains []string
	var customIPs []string
	for _, item := range opts.BypassList {
		item = strings.ToLower(strings.TrimSpace(item))
		if item == "" {
			continue
		}
		if strings.Contains(item, "/") || net.ParseIP(item) != nil {
			customIPs = append(customIPs, item)
		} else if strings.HasPrefix(item, "full:") {
			if d := stripDomainPrefix(item); d != "" {
				customExactDomains = append(customExactDomains, d)
			}
		} else {
			if d := stripDomainPrefix(item); d != "" {
				customSuffixDomains = append(customSuffixDomains, d)
			}
		}
	}

	// 2. 确定最终出口 tag（单节点 "proxy" 或自动容灾组 "proxy-auto"）
	finalOutboundTag := "proxy"
	useAutoFailover := opts.AutoFailover && chainOutbound == nil && len(opts.FailoverNodes) > 1
	if useAutoFailover {
		finalOutboundTag = "proxy-auto"
	}

	// 3. 构建 outbounds
	outbounds := make([]map[string]interface{}, 0, 12)
	nodeDomains := make([]string, 0, 8)
	addNodeDomain := func(srv string) {
		srv = strings.TrimSpace(srv)
		if srv != "" && net.ParseIP(srv) == nil {
			for _, ex := range nodeDomains {
				if ex == srv {
					return
				}
			}
			nodeDomains = append(nodeDomains, srv)
		}
	}

	if useAutoFailover {
		groupTags := make([]string, 0, len(opts.FailoverNodes))
		for idx, cand := range opts.FailoverNodes {
			if cand == nil || cand.Config == nil {
				continue
			}
			ob := cloneDeepJSONMap(cand.Config)
			tag := "proxy"
			if idx > 0 {
				tag = fmt.Sprintf("proxy-alt-%d", idx)
			}
			ob["tag"] = tag
			outbounds = append(outbounds, ob)
			groupTags = append(groupTags, tag)
			addNodeDomain(cand.Server)
		}
		if len(groupTags) > 1 {
			outbounds = append(outbounds, map[string]interface{}{
				"type":                        "urltest",
				"tag":                         "proxy-auto",
				"outbounds":                   groupTags,
				"url":                         "https://cp.cloudflare.com/generate_204",
				"interval":                    "5m",
				"tolerance":                   80,
				"idle_timeout":                "15m",
				"interrupt_exist_connections": false,
			})
		} else {
			finalOutboundTag = "proxy"
		}
	} else if outbound != nil && outbound.Config != nil {
		mainOut := cloneDeepJSONMap(outbound.Config)
		mainOut["tag"] = "proxy"
		addNodeDomain(outbound.Server)
		if chainOutbound != nil && chainOutbound.Config != nil {
			mainOut["detour"] = "proxy-hop"
			outbounds = append(outbounds, mainOut)

			hopOut := cloneDeepJSONMap(chainOutbound.Config)
			hopOut["tag"] = "proxy-hop"
			outbounds = append(outbounds, hopOut)
			addNodeDomain(chainOutbound.Server)
		} else {
			outbounds = append(outbounds, mainOut)
		}
	}

	outbounds = append(outbounds, map[string]interface{}{
		"type": "direct",
		"tag":  "direct",
	})

	// 4. 构建 sing-box v1.13+ 原生 DNS 模块
	// 国内 DNS 对接网关内置高并发本省运营商 DNS 竞速缓存引擎 (127.0.0.1:1053)，消除原厂 connmand :53 高并发 40-50% 丢包与阿里跨网烂 IP；节点域名走 dns-node tcp://223.5.5.5 防劫持
	dnsServers := []map[string]interface{}{
		{
			"type":        "udp",
			"tag":         "dns-cn",
			"server":      "127.0.0.1",
			"server_port": localDNSPort,
		},
		{
			"type":   "udp",
			"tag":    "dns-cn-backup",
			"server": proxyDNSCNUpstream2,
		},
		{
			"type":   "tcp",
			"tag":    "dns-node",
			"server": proxyDNSCNUpstream,
		},
	}
	dnsRules := make([]map[string]interface{}, 0, 4)
	if len(nodeDomains) > 0 {
		dnsRules = append(dnsRules, map[string]interface{}{
			"domain": nodeDomains,
			"server": "dns-node",
		})
	}
	if len(customExactDomains) > 0 || len(customSuffixDomains) > 0 {
		rule := map[string]interface{}{"server": "dns-cn"}
		if len(customExactDomains) > 0 {
			rule["domain"] = customExactDomains
		}
		if len(customSuffixDomains) > 0 {
			rule["domain_suffix"] = customSuffixDomains
		}
		dnsRules = append(dnsRules, rule)
	}

	dnsFinal := "dns-cn"
	if opts.DnsTunnel && outbound != nil {
		dnsServers = append(dnsServers, map[string]interface{}{
			"type":   "tcp",
			"tag":    "dns-remote",
			"server": proxyDNSIntlUpstream,
			"detour": finalOutboundTag,
		})
		if routingMode == "bypass_cn" {
			dnsRules = append(dnsRules, map[string]interface{}{
				"domain_suffix": buildChinaDomainSuffixes(),
				"server":        "dns-cn",
			})
		}
		dnsFinal = "dns-remote"
	}

	dnsCfg := map[string]interface{}{
		"servers":           dnsServers,
		"rules":             dnsRules,
		"final":             dnsFinal,
		"strategy":          "ipv4_only",
		"independent_cache": true,
		"cache_capacity":    2048,
	}

	// 5. 构建 Inbounds（v1.13 移除所有 inbound sniff/domain_strategy）
	redirectListen := "0.0.0.0"
	mixedListen := "127.0.0.1"
	if opts.LanProxy {
		mixedListen = "0.0.0.0"
	}

	inbounds := []map[string]interface{}{
		{
			"type":        "redirect",
			"tag":         "redirect-in",
			"listen":      redirectListen,
			"listen_port": proxyTCPPort,
		},
		{
			"type":        "direct",
			"tag":         "dns-in",
			"listen":      "::",
			"listen_port": proxyDNSPort,
		},
		{
			"type":        "mixed",
			"tag":         "mixed-in",
			"listen":      mixedListen,
			"listen_port": proxySOCKSPort,
		},
	}

	// 6. 构建 Route Rules（使用 v1.13+ action: hijack-dns / sniff）
	routeRules := []map[string]interface{}{
		{"inbound": []string{"dns-in"}, "action": "hijack-dns"},
		// 防回环铁闸：严禁透明重定向入口将裸回环连接或自身端口转发至 direct 造成无限自连风暴
		{"inbound": []string{"redirect-in"}, "ip_cidr": []string{"127.0.0.0/8", "::1/128"}, "action": "reject"},
		{"inbound": []string{"redirect-in"}, "port": proxyTCPPort, "ip_is_private": true, "action": "reject"},
		{"action": "sniff", "timeout": "100ms"},
		{"protocol": "dns", "action": "hijack-dns"},
	}
	if ipv6Mode != "direct" || opts.DnsTunnel {
		routeRules = append(routeRules,
			map[string]interface{}{
				"inbound": []string{"redirect-in"},
				"port":    853,
				"action":  "reject",
			},
			map[string]interface{}{
				"inbound": []string{"redirect-in"},
				"domain":  dohRejectDomains,
				"port":    []int{443, 853},
				"action":  "reject",
			},
			map[string]interface{}{
				"inbound": []string{"redirect-in"},
				"ip_cidr": dohRejectIPs,
				"port":    []int{443, 853},
				"action":  "reject",
			},
		)
	}
	routeRules = append(routeRules,
		map[string]interface{}{"ip_is_private": true, "outbound": "direct"},
		map[string]interface{}{
			"ip_cidr":  []string{proxyDNSCNUpstream + "/32", proxyDNSCNUpstream2 + "/32"},
			"outbound": "direct",
		},
	)
	if len(nodeDomains) > 0 {
		routeRules = append(routeRules, map[string]interface{}{
			"domain":   nodeDomains,
			"outbound": "direct",
		})
	}
	if opts.DnsTunnel {
		routeRules = append(routeRules, map[string]interface{}{
			"ip_cidr":  []string{proxyDNSIntlUpstream + "/32"},
			"outbound": finalOutboundTag,
		})
	}
	if len(customExactDomains) > 0 {
		routeRules = append(routeRules, map[string]interface{}{
			"domain":   customExactDomains,
			"outbound": "direct",
		})
	}
	if len(customSuffixDomains) > 0 {
		routeRules = append(routeRules, map[string]interface{}{
			"domain_suffix": customSuffixDomains,
			"outbound":      "direct",
		})
	}
	if len(customIPs) > 0 {
		routeRules = append(routeRules, map[string]interface{}{
			"ip_cidr":  customIPs,
			"outbound": "direct",
		})
	}
	if routingMode == "bypass_cn" {
		routeRules = append(routeRules,
			map[string]interface{}{
				"domain_suffix": buildChinaDomainSuffixes(),
				"outbound":      "direct",
			},
			map[string]interface{}{
				"ip_cidr":  chinaCIDRs,
				"outbound": "direct",
			},
		)
	}

	return map[string]interface{}{
		"log": map[string]interface{}{
			"level":     "warn",
			"timestamp": false,
		},
		"dns":      dnsCfg,
		"inbounds": inbounds,
		"outbounds": outbounds,
		"route": map[string]interface{}{
			"auto_detect_interface":   true,
			"default_domain_resolver": "dns-node",
			"rules":                   routeRules,
			"final":                   finalOutboundTag,
		},
		"experimental": map[string]interface{}{
			"clash_api": map[string]interface{}{
				"external_controller": fmt.Sprintf("127.0.0.1:%d", proxyClashAPIPort),
			},
		},
	}
}

// buildSingBoxDelayTestConfig 生成仅含 clash_api 与待测出站节点的零入站测试配置
func buildSingBoxDelayTestConfig(clashPort int, candidates []*ParsedOutbound) map[string]interface{} {
	outbounds := make([]map[string]interface{}, 0, len(candidates)+1)
	nodeDomains := make([]string, 0, len(candidates))
	seenDomain := make(map[string]bool)

	for i, c := range candidates {
		if c == nil || c.Config == nil {
			continue
		}
		ob := cloneDeepJSONMap(c.Config)
		ob["tag"] = fmt.Sprintf("t-%d", i)
		outbounds = append(outbounds, ob)
		srv := strings.TrimSpace(c.Server)
		if srv != "" && net.ParseIP(srv) == nil && !seenDomain[srv] {
			seenDomain[srv] = true
			nodeDomains = append(nodeDomains, srv)
		}
	}
	outbounds = append(outbounds, map[string]interface{}{
		"type": "direct",
		"tag":  "direct",
	})

	dnsRules := make([]map[string]interface{}, 0, 1)
	if len(nodeDomains) > 0 {
		dnsRules = append(dnsRules, map[string]interface{}{
			"domain": nodeDomains,
			"server": "dns-node",
		})
	}
	return map[string]interface{}{
		"log": map[string]interface{}{
			"level":     "error",
			"timestamp": false,
		},
		"dns": map[string]interface{}{
			"servers": []map[string]interface{}{
				{
					"type":   "udp",
					"tag":    "dns-cn",
					"server": proxyDNSCNUpstream,
				},
				{
					"type":   "tcp",
					"tag":    "dns-node",
					"server": proxyDNSCNUpstream,
				},
			},
			"rules":    dnsRules,
			"final":    "dns-node",
			"strategy": "ipv4_only",
		},
		"outbounds": outbounds,
		"route": map[string]interface{}{
			"auto_detect_interface":   true,
			"default_domain_resolver": "dns-node",
			"final":                   "direct",
		},
		"experimental": map[string]interface{}{
			"clash_api": map[string]interface{}{
				"external_controller": fmt.Sprintf("127.0.0.1:%d", clashPort),
			},
		},
	}
}

func isInsecureQuery(q url.Values) bool {
	for _, key := range []string{"insecure", "allowInsecure", "skip-cert-verify"} {
		v := strings.ToLower(strings.TrimSpace(q.Get(key)))
		if v == "1" || v == "true" || v == "yes" {
			return true
		}
	}
	return false
}

func parseALPNList(raw string) []string {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return nil
	}
	parts := strings.Split(raw, ",")
	out := make([]string, 0, len(parts))
	for _, p := range parts {
		p = strings.TrimSpace(p)
		if p != "" {
			out = append(out, p)
		}
	}
	return out
}

func makeSingBoxTLS(sni, fp string, insecure bool, alpn []string, useUTLS bool) map[string]interface{} {
	tlsCfg := map[string]interface{}{
		"enabled": true,
	}
	if sni != "" {
		tlsCfg["server_name"] = sni
	}
	if insecure {
		tlsCfg["insecure"] = true
	}
	if len(alpn) > 0 {
		tlsCfg["alpn"] = alpn
	}
	if useUTLS {
		tlsCfg["utls"] = map[string]interface{}{
			"enabled":     true,
			"fingerprint": normalizeFingerprint(fp),
		}
	}
	return tlsCfg
}

func buildSingBoxTransport(netType, host, path, serviceName string) map[string]interface{} {
	netType = strings.ToLower(strings.TrimSpace(netType))
	switch netType {
	case "", "tcp", "raw":
		return nil
	case "ws", "websocket":
		if path == "" {
			path = "/"
		}
		ws := map[string]interface{}{
			"type": "ws",
			"path": path,
		}
		if host != "" {
			ws["headers"] = map[string]interface{}{"Host": host}
		}
		return ws
	case "grpc":
		grpcCfg := map[string]interface{}{
			"type": "grpc",
		}
		if serviceName != "" {
			grpcCfg["service_name"] = serviceName
		}
		return grpcCfg
	case "httpupgrade":
		hu := map[string]interface{}{
			"type": "httpupgrade",
		}
		if host != "" {
			hu["host"] = host
		}
		if path != "" {
			hu["path"] = path
		}
		return hu
	case "http", "h2":
		h := map[string]interface{}{
			"type": "http",
		}
		if host != "" {
			h["host"] = []string{host}
		}
		if path != "" {
			h["path"] = path
		}
		return h
	default:
		return nil
	}
}

func parseAnyTLS(raw string) (*ParsedOutbound, error) {
	u, err := url.Parse(raw)
	if err != nil {
		return nil, fmt.Errorf("解析 AnyTLS 链接失败: %v", err)
	}
	password := ""
	if u.User != nil {
		password = u.User.Username()
		if pw, ok := u.User.Password(); ok && pw != "" {
			password = password + ":" + pw
		}
	}
	host := u.Hostname()
	port, err := strconv.Atoi(u.Port())
	if err != nil || port <= 0 {
		port = 443
	}
	if host == "" || password == "" {
		return nil, fmt.Errorf("无效的 AnyTLS 节点参数")
	}
	name := u.Fragment
	if name == "" {
		name = fmt.Sprintf("AnyTLS-%s:%d", host, port)
	} else {
		if unesc, uerr := url.QueryUnescape(name); uerr == nil {
			name = unesc
		}
	}
	q := u.Query()
	sni := q.Get("sni")
	if sni == "" {
		sni = host
	}
	insecure := isInsecureQuery(q)
	alpn := parseALPNList(q.Get("alpn"))
	fp := q.Get("fp")

	out := map[string]interface{}{
		"type":                        "anytls",
		"tag":                         "proxy",
		"server":                      host,
		"server_port":                 port,
		"password":                    password,
		"idle_session_check_interval": "30s",
		"idle_session_timeout":        "30s",
		"min_idle_session":            2,
		"tls":                         makeSingBoxTLS(sni, fp, insecure, alpn, true),
	}
	return &ParsedOutbound{
		Protocol: "anytls",
		Name:     name,
		Server:   host,
		Port:     port,
		Insecure: insecure,
		Config:   out,
	}, nil
}

func normalizeHy2ServerPorts(raw string) []string {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return nil
	}
	parts := strings.Split(raw, ",")
	out := make([]string, 0, len(parts))
	for _, p := range parts {
		p = strings.TrimSpace(p)
		if p == "" {
			continue
		}
		// sing-box Hysteria2 ServerPorts 支持 start:end 格式
		p = strings.ReplaceAll(p, "-", ":")
		out = append(out, p)
	}
	return out
}

func parseHysteria2(raw string) (*ParsedOutbound, error) {
	// 允许 hy2:// 与 hysteria2://
	normalized := raw
	if strings.HasPrefix(normalized, "hy2://") {
		normalized = "hysteria2://" + strings.TrimPrefix(normalized, "hy2://")
	}
	u, err := url.Parse(normalized)
	if err != nil {
		return nil, fmt.Errorf("解析 Hysteria2 链接失败: %v", err)
	}
	password := ""
	if u.User != nil {
		password = u.User.Username()
		if pw, ok := u.User.Password(); ok && pw != "" {
			password = password + ":" + pw
		}
	}
	host := u.Hostname()
	port, err := strconv.Atoi(u.Port())
	if err != nil || port <= 0 {
		port = 443
	}
	if host == "" || password == "" {
		return nil, fmt.Errorf("无效的 Hysteria2 节点参数")
	}
	name := u.Fragment
	if name == "" {
		name = fmt.Sprintf("Hy2-%s:%d", host, port)
	} else {
		if unesc, uerr := url.QueryUnescape(name); uerr == nil {
			name = unesc
		}
	}

	q := u.Query()
	sni := q.Get("sni")
	if sni == "" {
		sni = host
	}
	insecure := isInsecureQuery(q)
	alpn := parseALPNList(q.Get("alpn"))
	if len(alpn) == 0 {
		alpn = []string{"h3"}
	}

	// Hysteria2 基于 QUIC，不启用 utls
	out := map[string]interface{}{
		"type":        "hysteria2",
		"tag":         "proxy",
		"server":      host,
		"server_port": port,
		"password":    password,
		"tls":         makeSingBoxTLS(sni, "", insecure, alpn, false),
	}

	if mport := q.Get("mport"); mport != "" {
		if ports := normalizeHy2ServerPorts(mport); len(ports) > 0 {
			out["server_ports"] = ports
			out["hop_interval"] = "30s"
		}
	}
	if obfs := strings.ToLower(strings.TrimSpace(q.Get("obfs"))); obfs == "salamander" {
		obfsPass := q.Get("obfs-password")
		if obfsPass != "" {
			out["obfs"] = map[string]interface{}{
				"type":     "salamander",
				"password": obfsPass,
			}
		}
	}
	if upStr := q.Get("upmbps"); upStr != "" {
		cleanUp := strings.TrimSpace(strings.TrimSuffix(strings.ToLower(strings.TrimSpace(upStr)), "mbps"))
		if v, err := strconv.Atoi(cleanUp); err == nil && v > 0 {
			out["up_mbps"] = v
		}
	}
	if downStr := q.Get("downmbps"); downStr != "" {
		cleanDn := strings.TrimSpace(strings.TrimSuffix(strings.ToLower(strings.TrimSpace(downStr)), "mbps"))
		if v, err := strconv.Atoi(cleanDn); err == nil && v > 0 {
			out["down_mbps"] = v
		}
	}

	return &ParsedOutbound{
		Protocol: "hysteria2",
		Name:     name,
		Server:   host,
		Port:     port,
		Insecure: insecure,
		Config:   out,
	}, nil
}

// parseClashYAMLToLinks 提取 Clash/Mihomo YAML 订阅里的 proxies 列表并转为标准化分享链接
func parseClashYAMLToLinks(text string) []string {
	lines := strings.Split(strings.ReplaceAll(text, "\r\n", "\n"), "\n")
	inProxies := false
	proxiesIndent := -1
	var rawMaps []map[string]string

	flush := func(cur map[string]string) {
		if len(cur) > 0 && cur["type"] != "" && cur["server"] != "" {
			rawMaps = append(rawMaps, cur)
		}
	}

	var cur map[string]string
	for _, line := range lines {
		trimmed := strings.TrimSpace(line)
		if trimmed == "" || strings.HasPrefix(trimmed, "#") {
			continue
		}
		indent := len(line) - len(strings.TrimLeft(line, " \t"))

		if !inProxies {
			if strings.HasPrefix(trimmed, "proxies:") {
				inProxies = true
				proxiesIndent = indent
			}
			continue
		}

		// 如果退出了 proxies 顶层缩进且不是列表项
		if indent <= proxiesIndent && !strings.HasPrefix(trimmed, "-") {
			flush(cur)
			cur = nil
			inProxies = false
			continue
		}

		if strings.HasPrefix(trimmed, "-") {
			flush(cur)
			cur = make(map[string]string)
			rest := strings.TrimSpace(strings.TrimPrefix(trimmed, "-"))
			if strings.HasPrefix(rest, "{") && strings.HasSuffix(rest, "}") {
				// inline flow map: - {name: "...", type: ss, ...}
				parseClashInlineFields(rest[1:len(rest)-1], cur)
				flush(cur)
				cur = nil
			} else if rest != "" {
				parseClashKV(rest, cur)
			}
			continue
		}

		if cur != nil {
			parseClashKV(trimmed, cur)
		}
	}
	flush(cur)

	links := make([]string, 0, len(rawMaps))
	for _, p := range rawMaps {
		if link := clashMapToLink(p); link != "" {
			links = append(links, link)
		}
	}
	return links
}

func cleanYAMLValue(v string) string {
	v = strings.TrimSpace(v)
	// 去除行尾注释（简单处理未在引号内的 #）
	if !strings.HasPrefix(v, "\"") && !strings.HasPrefix(v, "'") {
		if idx := strings.Index(v, " #"); idx != -1 {
			v = strings.TrimSpace(v[:idx])
		}
	}
	if len(v) >= 2 && ((v[0] == '"' && v[len(v)-1] == '"') || (v[0] == '\'' && v[len(v)-1] == '\'')) {
		v = v[1 : len(v)-1]
	}
	return strings.TrimSpace(v)
}

func assignClashField(dst map[string]string, k, v string) {
	if v == "" || v == "{" || v == "[" {
		return
	}
	// 嵌套字段映射兼容 (ws-opts: path / Host, grpc-service-name, reality-opts: public-key)
	switch k {
	case "host":
		if _, ok := dst["ws-host"]; !ok {
			dst["host"] = v
		}
	case "path":
		dst["path"] = v
	case "public-key":
		dst["pbk"] = v
	case "short-id":
		dst["sid"] = v
	case "grpc-service-name":
		dst["servicename"] = v
	case "alpn":
		v = strings.Trim(v, "[]")
		dst["alpn"] = strings.ReplaceAll(strings.ReplaceAll(v, "\"", ""), "'", "")
	default:
		dst[k] = v
	}
}

func parseClashKV(line string, dst map[string]string) {
	idx := strings.Index(line, ":")
	if idx <= 0 {
		return
	}
	k := strings.ToLower(strings.TrimSpace(line[:idx]))
	v := cleanYAMLValue(line[idx+1:])
	assignClashField(dst, k, v)
}

func parseClashInlineFields(body string, dst map[string]string) {
	var parts []string
	var cur strings.Builder
	inSingle, inDouble := false, false
	braceDepth := 0
	for i := 0; i < len(body); i++ {
		ch := body[i]
		if ch == '\'' && !inDouble {
			inSingle = !inSingle
		} else if ch == '"' && !inSingle {
			inDouble = !inDouble
		} else if !inSingle && !inDouble {
			if ch == '{' || ch == '[' {
				braceDepth++
			} else if ch == '}' || ch == ']' {
				if braceDepth > 0 {
					braceDepth--
				}
			} else if ch == ',' && braceDepth == 0 {
				parts = append(parts, cur.String())
				cur.Reset()
				continue
			}
		}
		cur.WriteByte(ch)
	}
	if cur.Len() > 0 {
		parts = append(parts, cur.String())
	}

	for _, part := range parts {
		part = strings.TrimSpace(part)
		idx := strings.Index(part, ":")
		if idx <= 0 {
			continue
		}
		k := strings.ToLower(strings.TrimSpace(part[:idx]))
		valRaw := strings.TrimSpace(part[idx+1:])
		if strings.HasPrefix(valRaw, "{") && strings.HasSuffix(valRaw, "}") {
			parseClashInlineFields(valRaw[1:len(valRaw)-1], dst)
			continue
		}
		if strings.HasPrefix(valRaw, "[") && strings.HasSuffix(valRaw, "]") {
			valRaw = strings.Trim(valRaw, "[]")
			valRaw = strings.ReplaceAll(strings.ReplaceAll(valRaw, "\"", ""), "'", "")
			assignClashField(dst, k, strings.TrimSpace(valRaw))
			continue
		}
		assignClashField(dst, k, cleanYAMLValue(valRaw))
	}
}

func clashMapToLink(p map[string]string) string {
	proto := strings.ToLower(p["type"])
	server := p["server"]
	port := p["port"]
	if server == "" || port == "" {
		return ""
	}
	name := p["name"]
	if name == "" {
		name = server + ":" + port
	}
	q := url.Values{}
	if sni := p["sni"]; sni != "" {
		q.Set("sni", sni)
	} else if sn := p["servername"]; sn != "" {
		q.Set("sni", sn)
	}
	if v := strings.ToLower(p["skip-cert-verify"]); v == "true" || v == "1" {
		q.Set("insecure", "1")
	}
	if fp := p["client-fingerprint"]; fp != "" {
		q.Set("fp", fp)
	}
	if alpn := p["alpn"]; alpn != "" {
		q.Set("alpn", alpn)
	}

	hostPort := net.JoinHostPort(server, port)
	switch proto {
	case "anytls":
		pw := p["password"]
		if pw == "" {
			return ""
		}
		u := url.URL{
			Scheme:   "anytls",
			User:     url.User(pw),
			Host:     hostPort,
			RawQuery: q.Encode(),
			Fragment: name,
		}
		return u.String()
	case "hysteria2", "hy2":
		pw := p["password"]
		if pw == "" {
			pw = p["auth"]
		}
		if pw == "" {
			return ""
		}
		if obfs := p["obfs"]; obfs != "" {
			q.Set("obfs", obfs)
			if op := p["obfs-password"]; op != "" {
				q.Set("obfs-password", op)
			}
		}
		if ports := p["ports"]; ports != "" {
			q.Set("mport", ports)
		}
		if up := p["up"]; up != "" {
			q.Set("upmbps", up)
		}
		if dn := p["down"]; dn != "" {
			q.Set("downmbps", dn)
		}
		u := url.URL{
			Scheme:   "hysteria2",
			User:     url.User(pw),
			Host:     hostPort,
			RawQuery: q.Encode(),
			Fragment: name,
		}
		return u.String()
	case "vless":
		uuid := p["uuid"]
		if uuid == "" {
			return ""
		}
		netType := p["network"]
		if netType != "" {
			q.Set("type", netType)
		}
		if flow := p["flow"]; flow != "" {
			q.Set("flow", flow)
		}
		if pbk := p["pbk"]; pbk != "" {
			q.Set("security", "reality")
			q.Set("pbk", pbk)
			if sid := p["sid"]; sid != "" {
				q.Set("sid", sid)
			}
		} else if strings.ToLower(p["tls"]) == "true" {
			q.Set("security", "tls")
		}
		if path := p["path"]; path != "" {
			q.Set("path", path)
		}
		if host := p["host"]; host != "" {
			q.Set("host", host)
		}
		if sn := p["servicename"]; sn != "" {
			q.Set("serviceName", sn)
		}
		u := url.URL{
			Scheme:   "vless",
			User:     url.User(uuid),
			Host:     hostPort,
			RawQuery: q.Encode(),
			Fragment: name,
		}
		return u.String()
	case "trojan":
		pw := p["password"]
		if pw == "" {
			return ""
		}
		if netType := p["network"]; netType != "" {
			q.Set("type", netType)
		}
		if path := p["path"]; path != "" {
			q.Set("path", path)
		}
		if host := p["host"]; host != "" {
			q.Set("host", host)
		}
		u := url.URL{
			Scheme:   "trojan",
			User:     url.User(pw),
			Host:     hostPort,
			RawQuery: q.Encode(),
			Fragment: name,
		}
		return u.String()
	case "ss":
		cipher := p["cipher"]
		pw := p["password"]
		if cipher == "" || pw == "" {
			return ""
		}
		u := url.URL{
			Scheme:   "ss",
			User:     url.UserPassword(cipher, pw),
			Host:     hostPort,
			Fragment: name,
		}
		return u.String()
	case "vmess":
		uuid := p["uuid"]
		if uuid == "" {
			return ""
		}
		pNum, _ := strconv.Atoi(port)
		if pNum <= 0 {
			pNum = 443
		}
		vm := map[string]interface{}{
			"v":    "2",
			"ps":   name,
			"add":  server,
			"port": pNum,
			"id":   uuid,
			"aid":  0,
			"net":  p["network"],
			"host": p["host"],
			"path": p["path"],
			"sni":  q.Get("sni"),
			"fp":   q.Get("fp"),
		}
		if strings.ToLower(p["tls"]) == "true" {
			vm["tls"] = "tls"
		}
		if q.Get("insecure") == "1" {
			vm["insecure"] = "1"
		}
		if alpn := q.Get("alpn"); alpn != "" {
			vm["alpn"] = alpn
		}
		if cipher := p["cipher"]; cipher != "" {
			vm["scy"] = cipher
		}
		raw, _ := json.Marshal(vm)
		return "vmess://" + encodeBase64Std(raw)
	default:
		return ""
	}
}

func encodeBase64Std(b []byte) string {
	return base64.StdEncoding.EncodeToString(b)
}

func isLikelyClashYAML(text string) bool {
	if !strings.Contains(text, "proxies:") {
		return false
	}
	sc := bufio.NewScanner(strings.NewReader(text))
	for sc.Scan() {
		t := strings.TrimSpace(sc.Text())
		if strings.HasPrefix(t, "proxies:") {
			return true
		}
	}
	return false
}
