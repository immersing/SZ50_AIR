package main

import (
	"bufio"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/url"
	"os"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
)

// DiagCheckItem 单节点链路体检结果
type DiagCheckItem struct {
	ID     string `json:"id"`
	Stage  string `json:"stage"`  // "entry" | "dns" | "egress" | "core"
	Kind   string `json:"kind"`   // "local" | "net"
	Name   string `json:"name"`
	Status string `json:"status"` // "ok" | "warn" | "fail"
	Value  string `json:"value"`
	Detail string `json:"detail"`
	MS     int64  `json:"ms,omitempty"` // 仅网络探针项(kind=="net")填充真实网络耗时
}

// DiagSnapshot 设备与代理运行期即时快照
type DiagSnapshot struct {
	Engine         string  `json:"engine"`
	Enabled        bool    `json:"enabled"`
	NodeName       string  `json:"node_name"`
	Server         string  `json:"server"`
	MemAvailMB     float64 `json:"mem_avail_mb"`
	SwapUsedMB     float64 `json:"swap_used_mb"`
	UserdataFreeMB float64 `json:"userdata_free_mb"`
	ConntrackCount int     `json:"conntrack_count"`
	ConntrackMax   int     `json:"conntrack_max"`
	CoreRSSKB      int     `json:"core_rss_kb"`
	CoreFDCount    int     `json:"core_fd_count"`
	SocTempC       float64 `json:"soc_temp_c"`
	BatTempC       float64 `json:"bat_temp_c"`
}

// DiagResponse /air-api/proxy/diag 响应体
type DiagResponse struct {
	OK        bool            `json:"ok"`
	CheckedAt string          `json:"checked_at"`
	Overall   string          `json:"overall"` // "ok" | "warn" | "fail"
	Summary   string          `json:"summary"`
	Checks    []DiagCheckItem `json:"checks"`
	Snapshot  DiagSnapshot    `json:"snapshot"`
}

var (
	diagLogSourceFiles = map[string]string{
		"gateway": "/var/volatile/admin-auth.log",
		"system":  "/var/volatile/yocto.log",
	}
	reSensitiveKV = regexp.MustCompile(`(?i)\b(password|passwd|secret|token|psk|auth|authorization|cookie)\s*([=:])\s*([^\s,;'"&]+)`)
	reAuthHeader  = regexp.MustCompile(`(?i)(authorization\s*:\s*(?:bearer|basic)\s+)([^\s,;'"&]+)`)
	reSensitiveJS = regexp.MustCompile(`(?i)"(password|passwd|secret|token|uuid|auth|private_key)"\s*:\s*"([^"]*)"`)
	reNodeURI     = regexp.MustCompile(`(?i)(vmess|vless|trojan|ss|ssr|hy2|hysteria2|anytls)://[^\s'"<>]+`)
)

// sanitizeLogLine 对日志行内的凭据、UUID、订阅/节点 URI 与授权头做掩码脱敏
func sanitizeLogLine(line string) string {
	s := reNodeURI.ReplaceAllStringFunc(line, func(m string) string {
		if idx := strings.Index(m, "://"); idx > 0 {
			return m[:idx+3] + "***"
		}
		return "***"
	})
	s = reAuthHeader.ReplaceAllString(s, `${1}***`)
	s = reSensitiveJS.ReplaceAllString(s, `"$1":"***"`)
	s = reSensitiveKV.ReplaceAllString(s, `$1$2***`)
	return s
}

// isProcUDPBound 通过读取 /proc/net/udp 与 /proc/net/udp6 检查本地 UDP 端口是否已绑定
func isProcUDPBound(port int) bool {
	if port <= 0 || port > 65535 {
		return false
	}
	hexSuffix := fmt.Sprintf(":%04X", port)
	for _, procPath := range []string{"/proc/net/udp", "/proc/net/udp6"} {
		data, err := os.ReadFile(procPath)
		if err != nil {
			continue
		}
		for _, line := range strings.Split(string(data), "\n") {
			fields := strings.Fields(line)
			if len(fields) >= 4 && strings.HasSuffix(strings.ToUpper(fields[1]), hexSuffix) {
				if fields[3] == "07" || fields[3] == "01" {
					return true
				}
			}
		}
	}
	return false
}

func readProcInt(path string) int {
	b, err := os.ReadFile(path)
	if err != nil {
		return 0
	}
	v, _ := strconv.Atoi(strings.TrimSpace(string(b)))
	return v
}

func readMemAvailAndSwapUsedMB() (float64, float64) {
	f, err := os.Open("/proc/meminfo")
	if err != nil {
		return 0, 0
	}
	defer f.Close()
	var memAvailKB, swapTotalKB, swapFreeKB float64
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		fields := strings.Fields(sc.Text())
		if len(fields) < 2 {
			continue
		}
		val, _ := strconv.ParseFloat(fields[1], 64)
		switch strings.TrimSuffix(fields[0], ":") {
		case "MemAvailable":
			memAvailKB = val
		case "SwapTotal":
			swapTotalKB = val
		case "SwapFree":
			swapFreeKB = val
		}
	}
	swapUsedKB := swapTotalKB - swapFreeKB
	if swapUsedKB < 0 {
		swapUsedKB = 0
	}
	return float64(int(memAvailKB/1024.0*10+0.5)) / 10.0, float64(int(swapUsedKB/1024.0*10+0.5)) / 10.0
}

func readConntrackMetrics() (total int, maxCap int) {
	maxCap = readProcInt("/proc/sys/net/netfilter/nf_conntrack_max")
	f, err := os.Open("/proc/net/nf_conntrack")
	if err != nil {
		return 0, maxCap
	}
	defer f.Close()
	sc := bufio.NewScanner(f)
	buf := make([]byte, 0, 16*1024)
	sc.Buffer(buf, 128*1024)
	for sc.Scan() {
		total++
	}
	return total, maxCap
}

func readUserdataFreeMB() float64 {
	out, err := runCmdTimeout(3*time.Second, "df", "-k", "/mnt/userdata")
	if err != nil {
		return 0
	}
	lines := strings.Split(strings.TrimSpace(string(out)), "\n")
	if len(lines) < 2 {
		return 0
	}
	fields := strings.Fields(lines[len(lines)-1])
	if len(fields) < 4 {
		return 0
	}
	availKB, err := strconv.ParseFloat(fields[3], 64)
	if err != nil {
		return 0
	}
	return float64(int(availKB/1024.0*10+0.5)) / 10.0
}

func readActiveCoreStats(engine string) (rssKB int, fds int) {
	procName := "xray"
	if engine == "singbox" {
		procName = "sing-box"
	}
	out, err := runCmdTimeout(3*time.Second, "pidof", procName)
	if err != nil {
		return 0, 0
	}
	pids := strings.Fields(strings.TrimSpace(string(out)))
	if len(pids) == 0 {
		return 0, 0
	}
	pid := pids[0]
	if st, err := os.ReadFile("/proc/" + pid + "/status"); err == nil {
		for _, line := range strings.Split(string(st), "\n") {
			if strings.HasPrefix(line, "VmRSS:") {
				fields := strings.Fields(line)
				if len(fields) >= 2 {
					rssKB, _ = strconv.Atoi(fields[1])
				}
				break
			}
		}
	}
	if entries, err := os.ReadDir("/proc/" + pid + "/fd"); err == nil {
		fds = len(entries)
	}
	return rssKB, fds
}

type diagRuntimeCtx struct {
	engine       string
	enabled      bool
	dnsTunnel    bool
	routingMode  string
	ipv6Mode     string
	nodeName     string
	protocol     string
	server       string
	port         int
	chainEnabled bool
	chainName    string
	chainProto   string
	chainServer  string
	chainPort    int
	snap         DiagSnapshot
}

func isInterfaceUpFlag(name string) bool {
	ifi, err := net.InterfaceByName(name)
	return err == nil && ifi.Flags&net.FlagUp != 0
}

func diagCheckWAN() DiagCheckItem {
	item := DiagCheckItem{ID: "wan", Stage: "entry", Kind: "local", Name: "蜂窝网卡与 IP"}
	iface, err := net.InterfaceByName("sipa_eth0")
	if err != nil {
		item.Status = "fail"
		item.Value = "网卡缺失"
		item.Detail = fmt.Sprintf("未检测到 sipa_eth0: %v", err)
		return item
	}
	isUp := iface.Flags&net.FlagUp != 0
	addrs, _ := iface.Addrs()
	var v4s, v6s []string
	for _, a := range addrs {
		ipNet, ok := a.(*net.IPNet)
		if !ok || ipNet.IP == nil {
			continue
		}
		if ip4 := ipNet.IP.To4(); ip4 != nil {
			v4s = append(v4s, ip4.String())
		} else if ipNet.IP.IsGlobalUnicast() {
			v6s = append(v6s, ipNet.IP.String())
		}
	}
	if !isUp || len(v4s) == 0 {
		item.Status = "fail"
		item.Value = "无 IPv4 地址"
		item.Detail = fmt.Sprintf("sipa_eth0 UP=%v, IPv4=%d, IPv6=%d", isUp, len(v4s), len(v6s))
		return item
	}
	item.Status = "ok"
	item.Value = v4s[0]
	if len(v6s) > 0 {
		item.Detail = fmt.Sprintf("UP · IPv4 %s · IPv6 已获取 (%d 个公网地址)", v4s[0], len(v6s))
	} else {
		item.Detail = fmt.Sprintf("UP · IPv4 %s · 当前无公网 IPv6", v4s[0])
	}
	return item
}

func checkTCPPortOpen(port int) bool {
	found, _ := isProcTCPListening(port)
	return found
}

func diagCheckEntryPorts(rc diagRuntimeCtx) DiagCheckItem {
	item := DiagCheckItem{ID: "entry_ports", Stage: "entry", Kind: "local", Name: "入口端口与网桥"}
	tetherUp := isInterfaceUpFlag("tether")
	p12345 := checkTCPPortOpen(proxyTCPPort)
	p10808 := checkTCPPortOpen(proxySOCKSPort)
	p1054TCP := checkTCPPortOpen(proxyDNSPort)
	p1054UDP := isProcUDPBound(proxyDNSPort)
	p9090 := true
	if rc.engine == "singbox" {
		p9090 = checkTCPPortOpen(proxyClashAPIPort)
	}
	detail := fmt.Sprintf("tether=%v · 12345=%v · 10808=%v · 1054(TCP/UDP)=%v/%v", tetherUp, p12345, p10808, p1054TCP, p1054UDP)
	if rc.engine == "singbox" {
		detail += fmt.Sprintf(" · 9090=%v", p9090)
	}
	item.Detail = detail
	if !rc.enabled {
		if !p12345 && !p10808 {
			item.Status = "warn"
			item.Value = "代理未启用"
		} else {
			item.Status = "warn"
			item.Value = "存在残留监听"
		}
		return item
	}
	if p12345 && p10808 && (p1054TCP || p1054UDP) && p9090 {
		if !tetherUp {
			item.Status = "warn"
			item.Value = "tether 未就绪"
			return item
		}
		item.Status = "ok"
		item.Value = "全入口就绪"
		return item
	}
	item.Status = "fail"
	item.Value = "监听端口缺失"
	return item
}

func diagCheckFirewall(rc diagRuntimeCtx) DiagCheckItem {
	item := DiagCheckItem{ID: "firewall", Stage: "entry", Kind: "local", Name: "防火墙与隔离边界"}
	natOut, natErr := runCmdTimeout(6*time.Second, "iptables", "-w", "5", "-t", "nat", "-S")
	fltOut, fltErr := runCmdTimeout(6*time.Second, "iptables", "-w", "5", "-t", "filter", "-S")
	mngOut, mngErr := runCmdTimeout(6*time.Second, "iptables", "-w", "5", "-t", "mangle", "-S")
	v6Out, v6Err := runCmdTimeout(6*time.Second, "ip6tables", "-w", "5", "-t", "filter", "-S")
	v6NatOut, v6NatErr := runCmdTimeout(6*time.Second, "ip6tables", "-w", "5", "-t", "nat", "-S")
	if natErr != nil || fltErr != nil || mngErr != nil {
		item.Status = "warn"
		item.Value = "规则读取受限"
		item.Detail = fmt.Sprintf("nat=%v filter=%v mangle=%v", natErr, fltErr, mngErr)
		return item
	}
	natTxt, fltTxt, mngTxt, v6Txt := string(natOut), string(fltOut), string(mngOut), string(v6Out)
	hasNatProxy := strings.Contains(natTxt, "-A PREROUTING -i tether -j AIR_PROXY")
	hasLocalDNS4 := strings.Contains(natTxt, "-j AIR_LOCAL_DNS")
	hasLocalDNS6 := v6NatErr == nil && strings.Contains(string(v6NatOut), "-j AIR_LOCAL_DNS")
	hasGuard := strings.Contains(fltTxt, "-A INPUT -j AIR_PORT_GUARD") && strings.Contains(fltTxt, "--dport 10808 -j DROP")
	hasFwd := strings.Contains(fltTxt, "-A FORWARD -i tether -j AIR_PROXY_FWD")
	hasMangle10808 := strings.Contains(mngTxt, "-i sipa_eth+") && strings.Contains(mngTxt, "10808")
	hasV6Guard := v6Err == nil && strings.Contains(v6Txt, "-A INPUT -j AIR_PORT_GUARD")
	hasV6Reject := v6Err == nil && strings.Contains(v6Txt, "AIR_PROXY6")
	statsAccept := false
	for _, line := range strings.Split(fltTxt, "\n") {
		if strings.HasPrefix(line, "-A AIR_PROXY_STATS") && strings.HasSuffix(strings.TrimSpace(line), "-j ACCEPT") {
			statsAccept = true
			break
		}
	}
	item.Detail = fmt.Sprintf("AIR_PROXY=%v · AIR_PROXY_FWD=%v · 本地DNS(v4/v6)=%v/%v · 端口防线(v4/v6)=%v/%v · 蜂窝封堵=%v · IPv6策略=%s(链=%v) · STATS无越权=%v",
		hasNatProxy, hasFwd, hasLocalDNS4, hasLocalDNS6, hasGuard, hasV6Guard, hasMangle10808, rc.ipv6Mode, hasV6Reject, !statsAccept)

	if statsAccept || (rc.enabled && !hasNatProxy) {
		item.Status = "fail"
		if statsAccept {
			item.Value = "统计链越权"
		} else {
			item.Value = "劫持链缺失"
		}
		return item
	}
	if !hasGuard || !hasV6Guard || !hasMangle10808 || !hasLocalDNS4 || !hasLocalDNS6 || (rc.enabled && !hasFwd) || (rc.enabled && rc.ipv6Mode == "reject" && !hasV6Reject) {
		item.Status = "warn"
		item.Value = "部分边界待同步"
		return item
	}
	item.Status = "ok"
	item.Value = "双栈边界完整"
	return item
}

func resolveUDP4WithAddr(dnsServerAddr, domain string, timeout time.Duration) ([]net.IP, int64, error) {
	r := &net.Resolver{
		PreferGo: true,
		Dial: func(ctx context.Context, network, address string) (net.Conn, error) {
			return (&net.Dialer{Timeout: timeout}).DialContext(ctx, "udp", dnsServerAddr)
		},
	}
	ctx, cancel := context.WithTimeout(context.Background(), timeout+500*time.Millisecond)
	defer cancel()
	t0 := time.Now()
	ips, err := r.LookupIP(ctx, "ip4", domain)
	ms := time.Since(t0).Milliseconds()
	if ms == 0 {
		ms = 1
	}
	return ips, ms, err
}

func diagCheckDNSDirect() DiagCheckItem {
	item := DiagCheckItem{ID: "dns_direct", Stage: "dns", Kind: "net", Name: "本省竞速 DNS (:1053)"}
	localAddr := fmt.Sprintf("127.0.0.1:%d", localDNSPort)
	upstreams := localDNSService.getUpstreams()
	if checkTCPPortOpen(localDNSPort) || isProcUDPBound(localDNSPort) {
		ips, ms, err := resolveUDP4WithAddr(localAddr, "www.baidu.com", 2*time.Second)
		item.MS = ms
		if err != nil || len(ips) == 0 {
			item.Status = "fail"
			item.Value = "1053 解析失败"
			item.Detail = fmt.Sprintf("%s 查询 www.baidu.com 失败 (upstreams=%v): %v", localAddr, upstreams, err)
			return item
		}
		item.Status = "ok"
		item.Value = fmt.Sprintf("%d ms", ms)
		item.Detail = fmt.Sprintf("%s → www.baidu.com 返回 %s（本省上游: %s）", localAddr, ips[0].String(), strings.Join(upstreams, ", "))
		return item
	}

	ips, ms, err := resolveUDP4WithAddr(proxyDNSCNUpstream+":53", "www.baidu.com", 2*time.Second)
	item.MS = ms
	if err != nil || len(ips) == 0 {
		item.Status = "fail"
		item.Value = "1053 未启动且直连失败"
		item.Detail = fmt.Sprintf(":%d 未监听且直连 %s:53 失败: %v", localDNSPort, proxyDNSCNUpstream, err)
		return item
	}
	item.Status = "warn"
	item.Value = fmt.Sprintf("1053 离线 (%d ms)", ms)
	item.Detail = fmt.Sprintf(":%d 暂未监听，兜底直连 %s:53 → www.baidu.com 返回 %s", localDNSPort, proxyDNSCNUpstream, ips[0].String())
	return item
}

func diagCheckDNSLocalCN(rc diagRuntimeCtx) DiagCheckItem {
	item := DiagCheckItem{ID: "dns_local_cn", Stage: "dns", Kind: "net", Name: "分流国内 DNS (:1054)"}
	if !rc.enabled {
		item.Status = "warn"
		item.Value = "已跳过"
		item.Detail = "代理未开启，1054 本地 DNS 分流器未启用"
		return item
	}
	if !checkTCPPortOpen(proxyDNSPort) && !isProcUDPBound(proxyDNSPort) {
		item.Status = "fail"
		item.Value = "1054 未绑定"
		item.Detail = "透明代理已启用，但 :1054 DNS 入口未处于监听状态"
		return item
	}
	ips, ms, err := resolveUDP4WithAddr("127.0.0.1:1054", "www.bilibili.com", 2500*time.Millisecond)
	item.MS = ms
	if err != nil || len(ips) == 0 {
		item.Status = "fail"
		item.Value = "解析超时/失败"
		item.Detail = fmt.Sprintf("经 127.0.0.1:1054 查询 www.bilibili.com 失败: %v", err)
		return item
	}
	item.Status = "ok"
	item.Value = fmt.Sprintf("%d ms", ms)
	item.Detail = fmt.Sprintf("127.0.0.1:1054 → www.bilibili.com (dns-cn) 返回 %s", ips[0].String())
	return item
}

func diagCheckDNSLocalIntl(rc diagRuntimeCtx) DiagCheckItem {
	item := DiagCheckItem{ID: "dns_local_intl", Stage: "dns", Kind: "net", Name: "境外代理 DNS (:1054)"}
	if !rc.enabled {
		item.Status = "warn"
		item.Value = "已跳过"
		item.Detail = "代理未开启，无需检测 1054 境外域名解析"
		return item
	}
	if !checkTCPPortOpen(proxyDNSPort) && !isProcUDPBound(proxyDNSPort) {
		item.Status = "fail"
		item.Value = "1054 未绑定"
		item.Detail = "透明代理已启用，但 :1054 DNS 入口未处于监听状态"
		return item
	}
	ips, ms, err := resolveUDP4WithAddr("127.0.0.1:1054", "www.gstatic.com", 3500*time.Millisecond)
	item.MS = ms
	modeTag := "本地直连解析 (dns_tunnel=off)"
	if rc.dnsTunnel {
		modeTag = "隧道解析 (1.1.1.1 via proxy)"
	}
	if err != nil || len(ips) == 0 {
		item.Status = "fail"
		item.Value = "解析超时/失败"
		item.Detail = fmt.Sprintf("127.0.0.1:1054 查询 www.gstatic.com [%s] 失败: %v", modeTag, err)
		return item
	}
	item.Status = "ok"
	item.Value = fmt.Sprintf("%d ms", ms)
	item.Detail = fmt.Sprintf("127.0.0.1:1054 → www.gstatic.com [%s] 返回 %s", modeTag, ips[0].String())
	return item
}

func diagCheckEgressDirect() DiagCheckItem {
	item := DiagCheckItem{ID: "egress_direct", Stage: "egress", Kind: "net", Name: "蜂窝直连 204"}
	tr := &http.Transport{
		Proxy:             nil,
		DisableKeepAlives: true,
		DialContext:       (&net.Dialer{Timeout: 3 * time.Second}).DialContext,
	}
	defer tr.CloseIdleConnections()
	client := &http.Client{
		Transport: tr,
		Timeout:   3500 * time.Millisecond,
		CheckRedirect: func(req *http.Request, via []*http.Request) error {
			return http.ErrUseLastResponse
		},
	}
	targets := []string{
		"http://connect.rom.miui.com/generate_204",
		"http://connectivitycheck.platform.hicloud.com/generate_204",
	}
	var lastErr error
	var lastCode int
	var lastURL string
	var lastMS int64
	for _, u := range targets {
		t0 := time.Now()
		resp, err := client.Get(u)
		ms := time.Since(t0).Milliseconds()
		if ms == 0 {
			ms = 1
		}
		lastMS = ms
		lastURL = u
		if err != nil {
			lastErr = err
			continue
		}
		_ = resp.Body.Close()
		lastCode = resp.StatusCode
		lastErr = nil
		if resp.StatusCode == http.StatusNoContent || resp.StatusCode == http.StatusOK {
			item.Status = "ok"
			item.MS = ms
			item.Value = fmt.Sprintf("HTTP %d", resp.StatusCode)
			item.Detail = fmt.Sprintf("蜂窝直连请求 %s 成功（耗时 %d ms）", u, ms)
			return item
		}
	}
	item.MS = lastMS
	if lastErr != nil {
		item.Status = "fail"
		item.Value = "直连超时/失败"
		item.Detail = fmt.Sprintf("蜂窝直连访问 %s 失败: %v", lastURL, lastErr)
		return item
	}
	item.Status = "warn"
	item.Value = fmt.Sprintf("HTTP %d", lastCode)
	item.Detail = fmt.Sprintf("蜂窝直连访问 %s 返回非预期状态码 %d（注意运营商是否重定向/欠费）", lastURL, lastCode)
	return item
}

func diagCheckNodeConnect(rc diagRuntimeCtx) DiagCheckItem {
	item := DiagCheckItem{ID: "node_connect", Stage: "egress", Kind: "net", Name: "出站节点握手"}
	if !rc.enabled {
		item.Status = "warn"
		item.Value = "已跳过"
		item.Detail = "代理当前未开启，无需测试节点握手"
		return item
	}
	targetHost, targetPort, targetProto, targetName := rc.server, rc.port, strings.ToLower(rc.protocol), rc.nodeName
	hopNote := "直出落地节点"
	if rc.chainEnabled && rc.chainServer != "" && rc.chainPort > 0 {
		targetHost = rc.chainServer
		targetPort = rc.chainPort
		targetProto = strings.ToLower(rc.chainProto)
		targetName = rc.chainName
		hopNote = fmt.Sprintf("链式前置跳板 (%s → %s)", targetName, rc.nodeName)
	}
	if targetHost == "" || targetPort <= 0 {
		item.Status = "warn"
		item.Value = "未选择节点"
		item.Detail = "尚未配置有效出站节点"
		return item
	}
	dialHost := targetHost
	var dnsMS int64
	if net.ParseIP(targetHost) == nil {
		dnsTarget := proxyDNSCNUpstream + ":53"
		if isProcUDPBound(localDNSPort) || checkTCPPortOpen(localDNSPort) {
			dnsTarget = fmt.Sprintf("127.0.0.1:%d", localDNSPort)
		}
		ips, dms, err := resolveUDP4WithAddr(dnsTarget, targetHost, 2500*time.Millisecond)
		if (err != nil || len(ips) == 0) && dnsTarget != proxyDNSCNUpstream+":53" {
			dnsTarget = proxyDNSCNUpstream + ":53"
			ips, dms, err = resolveUDP4WithAddr(dnsTarget, targetHost, 2500*time.Millisecond)
		}
		if err != nil || len(ips) == 0 {
			item.MS = dms
			item.Status = "fail"
			item.Value = "节点解析失败"
			item.Detail = fmt.Sprintf("%s 域名解析失败 (%s): %v", hopNote, dnsTarget, err)
			return item
		}
		dialHost = ips[0].String()
		dnsMS = dms
	}
	if targetProto == "hysteria2" || targetProto == "hy2" {
		item.MS = dnsMS
		item.Status = "ok"
		if dnsMS > 0 {
			item.Value = "UDP/QUIC 就绪"
		} else {
			item.Value = "IP 已就绪 (UDP)"
		}
		item.Detail = fmt.Sprintf("%s · 协议 %s (%s:%d) 为 UDP/QUIC 传输无 TCP 握手，请结合右侧「代理出口 204」判断转发",
			hopNote, strings.ToUpper(targetProto), dialHost, targetPort)
		return item
	}
	t0 := time.Now()
	conn, err := net.DialTimeout("tcp", net.JoinHostPort(dialHost, strconv.Itoa(targetPort)), 3*time.Second)
	ms := time.Since(t0).Milliseconds()
	if ms == 0 {
		ms = 1
	}
	item.MS = ms
	if err != nil {
		item.Status = "fail"
		item.Value = "TCP 握手失败"
		item.Detail = fmt.Sprintf("%s (%s %s:%d) TCP 连接超时或被拒: %v", hopNote, strings.ToUpper(targetProto), dialHost, targetPort, err)
		return item
	}
	_ = conn.Close()
	item.Status = "ok"
	item.Value = fmt.Sprintf("TCP %d ms", ms)
	item.Detail = fmt.Sprintf("%s · %s %s:%d TCP 握手成功（耗时 %d ms）", hopNote, strings.ToUpper(targetProto), dialHost, targetPort, ms)
	return item
}

func diagCheckProxyEgress(rc diagRuntimeCtx) DiagCheckItem {
	item := DiagCheckItem{ID: "egress_proxy", Stage: "egress", Kind: "net", Name: "代理出口 204"}
	if !rc.enabled {
		item.Status = "warn"
		item.Value = "已跳过"
		item.Detail = "代理当前未开启，无需检测 10808 代理出站"
		return item
	}
	if !checkTCPPortOpen(proxySOCKSPort) {
		item.Status = "fail"
		item.Value = "10808 未监听"
		item.Detail = "透明代理已启用，但混合代理端口 10808 未处于 LISTEN 状态"
		return item
	}
	proxyURL, _ := url.Parse(fmt.Sprintf("http://127.0.0.1:%d", proxySOCKSPort))
	tr := &http.Transport{
		Proxy:               http.ProxyURL(proxyURL),
		DisableKeepAlives:   true,
		DialContext:         (&net.Dialer{Timeout: 3 * time.Second}).DialContext,
		TLSHandshakeTimeout: 3 * time.Second,
	}
	defer tr.CloseIdleConnections()
	client := &http.Client{
		Transport: tr,
		Timeout:   4500 * time.Millisecond,
		CheckRedirect: func(req *http.Request, via []*http.Request) error {
			return http.ErrUseLastResponse
		},
	}
	t0 := time.Now()
	resp, err := client.Get("http://www.gstatic.com/generate_204")
	ms := time.Since(t0).Milliseconds()
	if ms == 0 {
		ms = 1
	}
	item.MS = ms
	if err != nil {
		item.Status = "fail"
		item.Value = "穿透超时/失败"
		item.Detail = fmt.Sprintf("经 127.0.0.1:%d 访问 generate_204 失败: %v", proxySOCKSPort, err)
		return item
	}
	_ = resp.Body.Close()
	if resp.StatusCode == http.StatusNoContent || resp.StatusCode == http.StatusOK {
		item.Status = "ok"
		item.Value = fmt.Sprintf("HTTP %d", resp.StatusCode)
		item.Detail = fmt.Sprintf("经 127.0.0.1:%d 访问 www.gstatic.com/generate_204 穿透成功（%d ms）", proxySOCKSPort, ms)
		return item
	}
	item.Status = "warn"
	item.Value = fmt.Sprintf("HTTP %d", resp.StatusCode)
	item.Detail = fmt.Sprintf("收到非预期状态码 %d（耗时 %d ms）", resp.StatusCode, ms)
	return item
}

func diagCheckResources(snap DiagSnapshot) DiagCheckItem {
	item := DiagCheckItem{ID: "resources", Stage: "core", Kind: "local", Name: "系统资源与连接跟踪"}
	item.Detail = fmt.Sprintf("可用内存 %.1f MB · Swap已用 %.1f MB · 闪存余量 %.1f MB · conntrack %d/%d · 核心RSS %.1f MB (%d FD) · 温度 %.1f/%.1f°C",
		snap.MemAvailMB, snap.SwapUsedMB, snap.UserdataFreeMB, snap.ConntrackCount, snap.ConntrackMax,
		float64(snap.CoreRSSKB)/1024.0, snap.CoreFDCount, snap.SocTempC, snap.BatTempC)

	if snap.MemAvailMB > 0 && snap.MemAvailMB < 18.0 {
		item.Status = "fail"
		item.Value = fmt.Sprintf("内存紧张 (%.1f MB)", snap.MemAvailMB)
		return item
	}
	if (snap.UserdataFreeMB > 0 && snap.UserdataFreeMB < 3.0) || snap.CoreFDCount > 400 || (snap.ConntrackMax > 0 && snap.ConntrackCount*100/snap.ConntrackMax > 70) {
		item.Status = "warn"
		if snap.UserdataFreeMB > 0 && snap.UserdataFreeMB < 3.0 {
			item.Value = fmt.Sprintf("闪存不足 (%.1f MB)", snap.UserdataFreeMB)
		} else {
			item.Value = fmt.Sprintf("负载偏高 (%d FD / %d 连接)", snap.CoreFDCount, snap.ConntrackCount)
		}
		return item
	}
	item.Status = "ok"
	item.Value = fmt.Sprintf("可用 %.1f MB · %d 连接", snap.MemAvailMB, snap.ConntrackCount)
	return item
}

var diagNodeOrder = []string{
	"wan",
	"entry_ports",
	"firewall",
	"dns_direct",
	"dns_local_cn",
	"dns_local_intl",
	"egress_direct",
	"node_connect",
	"egress_proxy",
	"resources",
}

func (m *proxyManager) collectDiagRuntimeCtx() diagRuntimeCtx {
	m.mu.RLock()
	eng := m.effectiveEngineLocked()
	enabled := m.state.Enabled
	dnsTunnel := m.dnsTunnelEnabled()
	routingMode := m.state.RoutingMode
	ipv6Mode := m.ipv6ModeEffective()
	nodeName := m.state.NodeName
	proto := m.state.Protocol
	server := m.state.Server
	port := m.state.Port
	if active := m.getActiveNodeLocked(); active != nil {
		if nodeName == "" {
			nodeName = active.Name
		}
		if proto == "" {
			proto = active.Protocol
		}
		if server == "" {
			server = active.Server
		}
		if port == 0 {
			port = active.Port
		}
	}
	chainEnabled := m.state.ChainEnabled
	var chainName, chainProto, chainServer string
	var chainPort int
	if chainEnabled && m.state.ChainNodeID != "" {
		if cn := m.findNodeByIDLocked(m.state.ChainNodeID); cn != nil {
			chainName = cn.Name
			chainProto = cn.Protocol
			chainServer = cn.Server
			chainPort = cn.Port
		}
	}
	m.mu.RUnlock()

	memAvailMB, swapUsedMB := readMemAvailAndSwapUsedMB()
	ctTotal, ctMax := readConntrackMetrics()
	userdataFreeMB := readUserdataFreeMB()
	rssKB, fds := readActiveCoreStats(eng)
	socTemp := readThermalZoneC("/sys/class/thermal/thermal_zone0/temp")
	batTemp := readThermalZoneC("/sys/class/thermal/thermal_zone9/temp")

	return diagRuntimeCtx{
		engine:       eng,
		enabled:      enabled,
		dnsTunnel:    dnsTunnel,
		routingMode:  routingMode,
		ipv6Mode:     ipv6Mode,
		nodeName:     nodeName,
		protocol:     proto,
		server:       server,
		port:         port,
		chainEnabled: chainEnabled,
		chainName:    chainName,
		chainProto:   chainProto,
		chainServer:  chainServer,
		chainPort:    chainPort,
		snap: DiagSnapshot{
			Engine:         eng,
			Enabled:        enabled,
			NodeName:       nodeName,
			Server:         server,
			MemAvailMB:     memAvailMB,
			SwapUsedMB:     swapUsedMB,
			UserdataFreeMB: userdataFreeMB,
			ConntrackCount: ctTotal,
			ConntrackMax:   ctMax,
			CoreRSSKB:      rssKB,
			CoreFDCount:    fds,
			SocTempC:       socTemp,
			BatTempC:       batTemp,
		},
	}
}

func runDiagNodeByID(id string, rc diagRuntimeCtx) (DiagCheckItem, bool) {
	switch id {
	case "wan":
		return diagCheckWAN(), true
	case "entry_ports":
		return diagCheckEntryPorts(rc), true
	case "firewall":
		return diagCheckFirewall(rc), true
	case "dns_direct":
		return diagCheckDNSDirect(), true
	case "dns_local_cn":
		return diagCheckDNSLocalCN(rc), true
	case "dns_local_intl":
		return diagCheckDNSLocalIntl(rc), true
	case "egress_direct":
		return diagCheckEgressDirect(), true
	case "node_connect":
		return diagCheckNodeConnect(rc), true
	case "egress_proxy":
		return diagCheckProxyEgress(rc), true
	case "resources":
		return diagCheckResources(rc.snap), true
	default:
		return DiagCheckItem{}, false
	}
}

func summarizeDiagChecks(checks []DiagCheckItem) (string, string) {
	overall := "ok"
	okCount, warnCount, failCount := 0, 0, 0
	for _, c := range checks {
		switch c.Status {
		case "fail":
			failCount++
			overall = "fail"
		case "warn":
			warnCount++
			if overall == "ok" {
				overall = "warn"
			}
		default:
			okCount++
		}
	}
	summary := fmt.Sprintf("共 %d 项：%d 正常 · %d 警告 · %d 异常", len(checks), okCount, warnCount, failCount)
	return overall, summary
}

func (m *proxyManager) handleDiagHTTP(w http.ResponseWriter, r *http.Request) {
	node := strings.TrimSpace(r.URL.Query().Get("node"))
	rc := m.collectDiagRuntimeCtx()
	nowStr := time.Now().Format("2006-01-02 15:04:05")

	if node != "" && node != "all" {
		item, ok := runDiagNodeByID(node, rc)
		if !ok {
			writeProxyJSONError(w, 400, "不支持的诊断节点: "+node)
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":         true,
			"checked_at": nowStr,
			"node":       node,
			"item":       item,
			"snapshot":   rc.snap,
		})
		return
	}

	results := make([]DiagCheckItem, len(diagNodeOrder))
	var wg sync.WaitGroup
	for idx, id := range diagNodeOrder {
		wg.Add(1)
		go func(i int, nodeID string) {
			defer wg.Done()
			item, _ := runDiagNodeByID(nodeID, rc)
			results[i] = item
		}(idx, id)
	}
	wg.Wait()

	overall, summary := summarizeDiagChecks(results)
	_ = json.NewEncoder(w).Encode(DiagResponse{
		OK:        true,
		CheckedAt: nowStr,
		Overall:   overall,
		Summary:   summary,
		Checks:    results,
		Snapshot:  rc.snap,
	})
}

func readTailLines(path string, maxBytes int64, maxLines int) ([]string, int64, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, 0, err
	}
	defer f.Close()
	st, err := f.Stat()
	if err != nil {
		return nil, 0, err
	}
	size := st.Size()
	if maxBytes <= 0 {
		maxBytes = 128 * 1024
	}
	offset := int64(0)
	truncatedHead := false
	if size > maxBytes {
		offset = size - maxBytes
		truncatedHead = true
	}
	if _, err := f.Seek(offset, io.SeekStart); err != nil {
		return nil, size, err
	}
	raw, err := io.ReadAll(io.LimitReader(f, maxBytes))
	if err != nil {
		return nil, size, err
	}
	text := strings.ReplaceAll(string(raw), "\r\n", "\n")
	parts := strings.Split(text, "\n")
	if truncatedHead && len(parts) > 1 {
		parts = parts[1:]
	}
	lines := make([]string, 0, len(parts))
	for _, l := range parts {
		if strings.TrimSpace(l) != "" {
			lines = append(lines, sanitizeLogLine(l))
		}
	}
	if len(lines) > maxLines {
		lines = lines[len(lines)-maxLines:]
	}
	return lines, size, nil
}

func (m *proxyManager) resolveProxyLogPath() string {
	m.mu.RLock()
	eng := m.effectiveEngineLocked()
	dir := m.dir
	m.mu.RUnlock()
	if dir == "" {
		dir = "/home/root/admin-auth/proxy"
	}
	candidates := []string{
		dir + "/singbox.log",
		"/var/volatile/singbox.log",
		dir + "/xray.log",
		"/var/volatile/xray.log",
	}
	if eng != "singbox" {
		candidates = []string{
			dir + "/xray.log",
			"/var/volatile/xray.log",
			dir + "/singbox.log",
			"/var/volatile/singbox.log",
		}
	}
	for _, p := range candidates {
		if st, err := os.Stat(p); err == nil && st.Size() > 0 {
			return p
		}
	}
	return candidates[0]
}

func (m *proxyManager) buildProxyRuntimeDigest(maxLines int) ([]string, int64) {
	m.mu.RLock()
	eng := m.effectiveEngineLocked()
	enabled := m.state.Enabled
	nodeName := m.state.NodeName
	lastErr := m.lastError
	m.mu.RUnlock()
	rssKB, fds := readActiveCoreStats(eng)
	header := []string{
		fmt.Sprintf("[核心摘要] engine=%s enabled=%v node=%s core_rss=%.1fMB core_fds=%d", eng, enabled, nodeName, float64(rssKB)/1024.0, fds),
		"[说明] 为减少 209MB 设备内存与 Flash 磨损，代理核心默认静默输出；以下附带网关记录的代理调度事件：",
	}
	if lastErr != "" {
		header = append(header, "[最近错误] "+sanitizeLogLine(lastErr))
	}
	gwLines, sz, gerr := readTailLines(diagLogSourceFiles["gateway"], 128*1024, 300)
	if gerr == nil {
		var matched []string
		for _, l := range gwLines {
			low := strings.ToLower(l)
			if strings.Contains(low, "proxy") || strings.Contains(low, "singbox") || strings.Contains(low, "xray") ||
				strings.Contains(low, "memguard") || strings.Contains(low, "failopen") || strings.Contains(low, "iptables") ||
				strings.Contains(low, "dns") {
				matched = append(matched, l)
			}
		}
		if len(matched) > maxLines {
			matched = matched[len(matched)-maxLines:]
		}
		header = append(header, matched...)
		return header, sz
	}
	return header, 0
}

func (m *proxyManager) handleLogsHTTP(w http.ResponseWriter, r *http.Request) {
	source := strings.ToLower(strings.TrimSpace(r.URL.Query().Get("source")))
	if source == "" {
		source = "gateway"
	}
	linesReq := 100
	if rawN := strings.TrimSpace(r.URL.Query().Get("lines")); rawN != "" {
		if n, err := strconv.Atoi(rawN); err == nil {
			linesReq = n
		}
	}
	if linesReq < 20 {
		linesReq = 20
	} else if linesReq > 300 {
		linesReq = 300
	}

	var (
		targetPath string
		lines      []string
		fileSize   int64
		err        error
	)

	switch source {
	case "gateway", "system":
		targetPath = diagLogSourceFiles[source]
		lines, fileSize, err = readTailLines(targetPath, 128*1024, linesReq)
	case "proxy":
		targetPath = m.resolveProxyLogPath()
		lines, fileSize, err = readTailLines(targetPath, 128*1024, linesReq)
		if err != nil || len(lines) == 0 {
			lines, fileSize = m.buildProxyRuntimeDigest(linesReq)
			targetPath = targetPath + " (静默模式 · 代理事件摘要)"
			err = nil
		}
	case "kernel":
		targetPath = "dmesg"
		var out []byte
		out, err = runCmdTimeout(5*time.Second, "dmesg")
		if err != nil {
			targetPath = "/var/volatile/cirt.log"
			lines, fileSize, err = readTailLines(targetPath, 128*1024, linesReq)
		} else {
			fileSize = int64(len(out))
			rawLines := strings.Split(strings.ReplaceAll(string(out), "\r\n", "\n"), "\n")
			lines = make([]string, 0, linesReq)
			for _, l := range rawLines {
				if strings.TrimSpace(l) != "" {
					lines = append(lines, sanitizeLogLine(l))
				}
			}
			if len(lines) > linesReq {
				lines = lines[len(lines)-linesReq:]
			}
		}
	default:
		writeProxyJSONError(w, 400, "不支持的日志源: "+source)
		return
	}

	if err != nil {
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":      true,
			"source":  source,
			"path":    targetPath,
			"size":    0,
			"lines":   []string{},
			"message": fmt.Sprintf("日志文件暂无可读内容或尚未生成 (%v)", err),
		})
		return
	}
	if lines == nil {
		lines = []string{}
	}
	_ = json.NewEncoder(w).Encode(map[string]interface{}{
		"ok":         true,
		"source":     source,
		"path":       targetPath,
		"size":       fileSize,
		"line_count": len(lines),
		"updated_at": time.Now().Format("15:04:05"),
		"lines":      lines,
	})
}
