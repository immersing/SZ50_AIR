package main

import (
	"net"
	"bufio"
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

// canonicalIP 标准化 IPv4 与 IPv6 地址，消除 IPv6 前导 0 与大小写差异
func canonicalIP(raw string) string {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return ""
	}
	ip := net.ParseIP(raw)
	if ip == nil {
		return strings.ToLower(raw)
	}
	return ip.String()
}

var (
	routerNetMu       sync.Mutex
	routerNetCachedAt time.Time
	routerSelfIPs     map[string]bool
	routerLANv6Prefix string
)

func refreshRouterNetCache() {
	routerNetMu.Lock()
	defer routerNetMu.Unlock()
	if time.Since(routerNetCachedAt) < 30*time.Second && routerSelfIPs != nil {
		return
	}
	selfIPs := map[string]bool{
		"192.168.0.1": true,
		"127.0.0.1":   true,
		"::1":         true,
		"fe80::1":     true,
	}
	var lanV6Prefix string
	if ifaces, err := net.Interfaces(); err == nil {
		for _, iface := range ifaces {
			addrs, err := iface.Addrs()
			if err != nil {
				continue
			}
			for _, a := range addrs {
				ipNet, ok := a.(*net.IPNet)
				if !ok || ipNet.IP == nil {
					continue
				}
				ipStr := canonicalIP(ipNet.IP.String())
				if ipStr != "" {
					selfIPs[ipStr] = true
				}
				// 取 tether 网桥上的全局单播 IPv6 /64 前缀作为内网终端 IPv6 识别基准
				if iface.Name == "tether" && ipNet.IP.To4() == nil && ipNet.IP.IsGlobalUnicast() {
					ip16 := ipNet.IP.To16()
					if ip16 != nil && lanV6Prefix == "" {
						prefixNet := &net.IPNet{IP: ip16.Mask(net.CIDRMask(64, 128)), Mask: net.CIDRMask(64, 128)}
						lanV6Prefix = strings.TrimSuffix(prefixNet.IP.String(), "::")
					}
				}
			}
		}
	}
	routerSelfIPs = selfIPs
	routerLANv6Prefix = lanV6Prefix
	routerNetCachedAt = time.Now()
}

// isRouterSelfIP 判断是否为路由器本机系统 IP
func isRouterSelfIP(raw string) bool {
	clean := canonicalIP(raw)
	if clean == "" {
		return true
	}
	refreshRouterNetCache()
	routerNetMu.Lock()
	matched := routerSelfIPs[clean]
	routerNetMu.Unlock()
	return matched
}

// isLANClientIP 判断源 IP 是否属于合法的内网终端
func isLANClientIP(raw string) bool {
	clean := canonicalIP(raw)
	if isRouterSelfIP(clean) {
		return false
	}
	if strings.HasPrefix(clean, "192.168.0.") || strings.HasPrefix(clean, "fe80:") {
		return true
	}
	refreshRouterNetCache()
	routerNetMu.Lock()
	prefix := routerLANv6Prefix
	routerNetMu.Unlock()
	if prefix != "" && strings.HasPrefix(clean, prefix) {
		return true
	}
	return false
}



// SniffRecord 代表一次设备网络访问记录
type SniffRecord struct {
	ID         int64  `json:"id"`
	Time       string `json:"time"`        // 格式 "15:04:05"
	Timestamp  int64  `json:"timestamp"`   // Unix 秒
	ClientIP   string `json:"client_ip"`   // 内网设备 IP
	ClientMAC  string `json:"client_mac"`  // 内网设备 MAC
	ClientName string `json:"client_name"` // 内网设备备注或型号
	Domain     string `json:"domain"`      // 访问的主机名/域名 (如 api.bilibili.com)
	DstIP      string `json:"dst_ip"`      // 目标服务器 IP
	DstPort    int    `json:"dst_port"`    // 目标端口 (80, 443, 53...)
	Protocol   string `json:"protocol"`    // HTTPS / HTTP / DNS / TCP / UDP / QUIC
	Bytes      int64  `json:"bytes"`       // 流量大小
	State      string `json:"state"`       // 状态
	RawHex     string `json:"raw_hex,omitempty"`     // 原始链路/网络层报文 Hex (前 96~128 字节)
	PktSummary string `json:"pkt_summary,omitempty"` // 报文结构与 Flags 概要 (如 "TCP [SYN] Win=64240", "DNS Query")
}

// DomainStat 域名访问频次统计
type DomainStat struct {
	Domain string `json:"domain"`
	Count  int    `json:"count"`
}

// SniffDeviceItem 在线设备基本信息供筛选
type SniffDeviceItem struct {
	IP        string   `json:"ip"`
	MAC       string   `json:"mac"`
	Name      string   `json:"name"`
	Addresses []string `json:"addresses"`
}

// SniffFilter 抓包源头捕获过滤规则 (BPF / Capture Filter)
type SniffFilter struct {
	Device        string `json:"device"`          // 限制设备 MAC 或 IP (空表示全部)
	Protocol      string `json:"protocol"`        // 限制协议 (大写, 如 HTTPS, HTTP, DNS, QUIC, TCP, UDP)
	PacketType    string `json:"packet_type"`     // 报文分类: "all", "domain_only", "raw", "payload", "conntrack"
	RequireDomain bool   `json:"require_domain"`   // 必须已解析出 Host/域名 (过滤纯 IP / 未解析出主机的记录)
	Keyword       string `json:"keyword"`          // 关键词过滤
}

// SniffStatusResponse 接口返回格式
type SniffStatusResponse struct {
	Running       bool              `json:"running"`
	Filter        SniffFilter       `json:"filter"`
	TotalCaptured int               `json:"total_captured"`
	ActiveConns   int               `json:"active_conns"`
	Records       []SniffRecord     `json:"records"`
	TopDomains    []DomainStat      `json:"top_domains"`
	Devices       []SniffDeviceItem `json:"devices"`
}

type snifferService struct {
	mu           sync.RWMutex
	running      bool
	stopCh       chan struct{}
	recordIDSeq  int64
	records      []SniffRecord // 环形记录池，最大 600 条
	maxRecords   int
	ipToDomain   map[string]string // 目标 IP -> 域名的智能映射表
	domainCounts map[string]int    // 域名 -> 累计出现次数
	devService   *deviceService
	filter       SniffFilter       // 源头抓包过滤规则
}

const snifferStatePath = "/home/root/admin-auth/sniffer_state.json"

type snifferState struct {
	Running bool `json:"running"`
}

func loadSnifferRunning() bool {
	data, err := os.ReadFile(snifferStatePath)
	if err != nil {
		return false // 默认关闭，杜绝设备开机/重启后自动抓包
	}
	var state snifferState
	if err := json.Unmarshal(data, &state); err != nil {
		return false
	}
	return state.Running
}

func saveSnifferRunning(running bool) {
	state := snifferState{Running: running}
	if data, err := json.Marshal(state); err == nil {
		_ = writeFileAtomic(snifferStatePath, data, 0644)
	}
}

var globalSniffer *snifferService
var snifferOnce sync.Once

func getSnifferService(dev *deviceService) *snifferService {
	snifferOnce.Do(func() {
		globalSniffer = &snifferService{
			running:      loadSnifferRunning(), // 默认关闭，持久化记忆用户意图
			stopCh:       make(chan struct{}),
			records:      make([]SniffRecord, 0, 600),
			maxRecords:   600,
			ipToDomain:   make(map[string]string),
			domainCounts: make(map[string]int),
			devService:   dev,
		}
		globalSniffer.start()
	})
	return globalSniffer
}

// parseDNSQuestion 解析 DNS 报文中的请求域名与结束偏移量
func parseDNSQuestion(data []byte) (string, int) {
	if len(data) < 13 {
		return "", 0
	}
	offset := 12
	var parts []string
	for offset < len(data) {
		length := int(data[offset])
		if length == 0 {
			offset++
			break
		}
		if (length & 0xC0) == 0xC0 { // 指针压缩
			offset += 2
			break
		}
		offset++
		if offset+length > len(data) {
			break
		}
		part := string(data[offset : offset+length])
		// 校验字符合法性
		valid := true
		for _, ch := range part {
			if !((ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') || (ch >= '0' && ch <= '9') || ch == '-' || ch == '_') {
				valid = false
				break
			}
		}
		if valid && len(part) > 0 {
			parts = append(parts, part)
		}
		offset += length
	}
	// 跳过 QTYPE(2 字节) 和 QCLASS(2 字节)
	if offset+4 <= len(data) {
		offset += 4
	}
	if len(parts) >= 2 {
		return strings.ToLower(strings.Join(parts, ".")), offset
	}
	return "", offset
}

// parseDNSAnswers 从 DNS Response 报文提取域名和对应的 IP 地址列表
func parseDNSAnswers(data []byte) (string, []string) {
	if len(data) < 12 {
		return "", nil
	}
	// 校验 QR 标志 (第 2 字节最高位为 1 表示响应应答)
	if (data[2] & 0x80) == 0 {
		return "", nil
	}
	anCount := int(data[6])<<8 | int(data[7])
	if anCount == 0 {
		return "", nil
	}

	domain, offset := parseDNSQuestion(data)
	if offset == 0 || offset >= len(data) {
		return domain, nil
	}

	var ips []string
	for i := 0; i < anCount && offset < len(data) && i < 16; i++ {
		// 跳过 Name 字段 (可能是 0xC0 开头的压缩指针 2 字节，也可能是常规 label)
		if offset >= len(data) {
			break
		}
		if (data[offset] & 0xC0) == 0xC0 {
			offset += 2
		} else {
			for offset < len(data) {
				lenByte := int(data[offset])
				if lenByte == 0 {
					offset++
					break
				}
				if (lenByte & 0xC0) == 0xC0 {
					offset += 2
					break
				}
				offset += 1 + lenByte
			}
		}

		// 检查是否有足够的字节容纳 TYPE(2), CLASS(2), TTL(4), RDLENGTH(2)
		if offset+10 > len(data) {
			break
		}
		rtype := uint16(data[offset])<<8 | uint16(data[offset+1])
		rdLength := int(data[offset+8])<<8 | int(data[offset+9])
		offset += 10

		if offset+rdLength > len(data) {
			break
		}

		if rtype == 1 && rdLength == 4 { // Type A (IPv4)
			ip := net.IP(data[offset : offset+4]).String()
			ips = append(ips, ip)
		} else if rtype == 28 && rdLength == 16 { // Type AAAA (IPv6)
			ip := net.IP(data[offset : offset+16]).String()
			ips = append(ips, ip)
		}
		offset += rdLength
	}

	return domain, ips
}

// parseTLSSNI 解析 TLS Client Hello 中的 SNI 扩展名
func parseTLSSNI(data []byte) string {
	if len(data) < 43 {
		return ""
	}
	// TLS record header: content type 0x16 (handshake)
	if data[0] != 0x16 {
		return ""
	}
	// Handshake type 0x01 (Client Hello)
	if data[5] != 0x01 {
		return ""
	}
	pos := 5 + 4 + 2 + 32
	if pos >= len(data) {
		return ""
	}
	// Session ID length
	sessLen := int(data[pos])
	pos += 1 + sessLen
	if pos+2 > len(data) {
		return ""
	}
	// Cipher Suites length
	cipherLen := int(data[pos])<<8 | int(data[pos+1])
	pos += 2 + cipherLen
	if pos+1 > len(data) {
		return ""
	}
	// Compression methods length
	compLen := int(data[pos])
	pos += 1 + compLen
	if pos+2 > len(data) {
		return ""
	}
	// Extensions length
	extLen := int(data[pos])<<8 | int(data[pos+1])
	pos += 2
	extEnd := pos + extLen
	if extEnd > len(data) {
		extEnd = len(data)
	}

	for pos+4 <= extEnd {
		extType := int(data[pos])<<8 | int(data[pos+1])
		extDataLen := int(data[pos+2])<<8 | int(data[pos+3])
		pos += 4
		if extType == 0x0000 { // server_name extension
			if pos+5 <= extEnd {
				nameType := data[pos+2]
				if nameType == 0 { // host_name
					nameLen := int(data[pos+3])<<8 | int(data[pos+4])
					if pos+5+nameLen <= extEnd {
						sni := string(data[pos+5 : pos+5+nameLen])
						return strings.ToLower(sni)
					}
				}
			}
		}
		pos += extDataLen
	}
	return ""
}

// parseHTTPHost 从明文 HTTP 请求提取 Host
func parseHTTPHost(data []byte) (string, string) {
	s := string(data)
	if !strings.HasPrefix(s, "GET ") && !strings.HasPrefix(s, "POST ") && !strings.HasPrefix(s, "CONNECT ") && !strings.HasPrefix(s, "HEAD ") {
		return "", ""
	}
	lines := strings.SplitN(s, "\r\n", 8)
	var host, path string
	if len(lines) > 0 {
		parts := strings.Split(lines[0], " ")
		if len(parts) >= 2 {
			path = parts[1]
		}
	}
	for _, line := range lines {
		if strings.HasPrefix(strings.ToLower(line), "host:") {
			host = strings.TrimSpace(line[5:])
			if idx := strings.Index(host, ":"); idx != -1 {
				host = host[:idx]
			}
			return strings.ToLower(host), path
		}
	}
	return "", path
}

// addRecord 添加一条访问记录
func (s *snifferService) addRecord(clientIP, dstIP string, dstPort int, proto, domain, path, state string, bytesCount int64) {
	s.addRecordWithDetails("", clientIP, dstIP, dstPort, proto, domain, path, state, "", "", bytesCount)
}

func (s *snifferService) addRecordWithMAC(clientMAC, clientIP, dstIP string, dstPort int, proto, domain, path, state string, bytesCount int64) {
	s.addRecordWithDetails(clientMAC, clientIP, dstIP, dstPort, proto, domain, path, state, "", "", bytesCount)
}

// matchesFilter 判断报文是否符合当前源头抓取规则
func (s *snifferService) matchesFilter(clientMAC, clientIP, dstIP string, dstPort int, proto, domain, rawHex, pktSummary string, bytesCount int64) bool {
	f := s.filter

	// 1. 过滤未解析出 Host/域名的记录 (require_domain 为 true 或 packet_type 为 domain_only)
	if (f.RequireDomain || f.PacketType == "domain_only") && strings.TrimSpace(domain) == "" {
		return false
	}

	// 2. 设备过滤
	if f.Device != "" {
		devKey := strings.ToLower(strings.TrimSpace(f.Device))
		matched := false
		if clientMAC != "" && strings.ToLower(clientMAC) == devKey {
			matched = true
		} else if canonicalIP(clientIP) == devKey {
			matched = true
		}
		if !matched {
			return false
		}
	}

	// 3. 协议过滤
	if f.Protocol != "" {
		if strings.ToUpper(strings.TrimSpace(proto)) != strings.ToUpper(strings.TrimSpace(f.Protocol)) {
			return false
		}
	}

	// 4. 报文类别过滤
	if f.PacketType != "" && f.PacketType != "all" {
		switch f.PacketType {
		case "raw":
			if rawHex == "" {
				return false
			}
		case "payload":
			if rawHex == "" || bytesCount <= 0 {
				return false
			}
		case "conntrack":
			if rawHex != "" {
				return false
			}
		}
	}

	// 5. 关键词过滤
	if f.Keyword != "" {
		kw := strings.ToLower(strings.TrimSpace(f.Keyword))
		inDomain := strings.Contains(strings.ToLower(domain), kw)
		inSrc := strings.Contains(strings.ToLower(clientIP), kw)
		inDst := strings.Contains(strings.ToLower(dstIP), kw)
		inPort := strings.Contains(strconv.Itoa(dstPort), kw)
		inSummary := strings.Contains(strings.ToLower(pktSummary), kw)
		inHex := strings.Contains(strings.ToLower(rawHex), kw)
		if !inDomain && !inSrc && !inDst && !inPort && !inSummary && !inHex {
			return false
		}
	}

	return true
}

func (s *snifferService) addRecordWithDetails(clientMAC, clientIP, dstIP string, dstPort int, proto, domain, path, state, rawHex, pktSummary string, bytesCount int64) {
	s.mu.RLock()
	running := s.running
	s.mu.RUnlock()
	if !running {
		return
	}

	clientIP = canonicalIP(clientIP)
	dstIP = canonicalIP(dstIP)
	if clientIP == "" || isRouterSelfIP(clientIP) || strings.HasPrefix(clientIP, "ff") {
		return
	}
	// 彻底排除与路由器自身 192.168.0.1 的连接（包括访问后台管理界面的 HTTP/HTTPS 与反查域名）
	if dstIP == "192.168.0.1" || isRouterSelfIP(dstIP) {
		return
	}
	if domain == "192.168.0.1" || strings.HasPrefix(domain, "192.168.0.") || domain == "localhost" {
		return
	}
	// 严格确保客户端 IP 属于内网终端或已有对应 MAC
	if clientMAC == "" && !isLANClientIP(clientIP) {
		return
	}

	now := time.Now()
	id := atomic.AddInt64(&s.recordIDSeq, 1)

	// 查找内网设备的备注名称与 MAC（规范化 IP 比对）
	// 注意：在获取 sniffer 锁之前先查询并释放 devService 锁，彻底杜绝锁交叉
	clientName := clientIP
	if s.devService != nil {
		s.devService.mu.Lock()
		if clientMAC != "" {
			if dev, ok := s.devService.devices[clientMAC]; ok {
				if dev.Note != "" {
					clientName = dev.Note
				} else if dev.Source == "usb" {
					clientName = "USB 设备"
				}
				// 自动将新识别的合法 IPv6 登记入该设备地址池
				if clientIP != "" && isLANClientIP(clientIP) {
					hasAddr := false
					for _, a := range dev.Addresses {
						if canonicalIP(a) == clientIP {
							hasAddr = true
							break
						}
					}
					if !hasAddr {
						dev.Addresses = append(dev.Addresses, clientIP)
					}
				}
			}
		}
		// 若未能通过 MAC 命中，通过设备地址池规范比对反查设备（优先匹配在线且有备注的设备，避免撞上过期离线随机 MAC）
		if clientName == clientIP {
			var bestMAC string
			var bestDev *wifiDevice
			for mac, dev := range s.devService.devices {
				for _, addr := range dev.Addresses {
					if canonicalIP(addr) == clientIP {
						dCopy := dev
						if bestDev == nil || (dCopy.Online && !bestDev.Online) || (dCopy.Online == bestDev.Online && dCopy.Note != "" && bestDev.Note == "") {
							bestMAC = mac
							bestDev = &dCopy
						}
						break
					}
				}
			}
			if bestDev != nil {
				clientMAC = bestMAC
				if bestDev.Note != "" {
					clientName = bestDev.Note
				} else if bestDev.Source == "usb" {
					clientName = "USB 设备"
				} else if bestDev.Name != "" {
					clientName = bestDev.Name
				}
			}
		}
		s.devService.mu.Unlock()
	}

	s.mu.Lock()
	defer s.mu.Unlock()
	if !s.running {
		return
	}

	// 记录并缓存 IP 域名映射
	if domain != "" && dstIP != "" {
		s.ipToDomain[dstIP] = domain
		s.domainCounts[domain]++
	} else if domain == "" && dstIP != "" {
		if cached, ok := s.ipToDomain[dstIP]; ok {
			domain = cached
		}
	}

	// === 源头抓包过滤器：仅符合当前抓取规则的报文入库 600 条记录池 ===
	if !s.matchesFilter(clientMAC, clientIP, dstIP, dstPort, proto, domain, rawHex, pktSummary, bytesCount) {
		return
	}

	record := SniffRecord{
		ID:         id,
		Time:       now.Format("15:04:05"),
		Timestamp:  now.Unix(),
		ClientIP:   clientIP,
		ClientMAC:  clientMAC,
		ClientName: clientName,
		Domain:     domain,
		DstIP:      dstIP,
		DstPort:    dstPort,
		Protocol:   proto,
		Bytes:      bytesCount,
		State:      state,
		RawHex:     rawHex,
		PktSummary: pktSummary,
	}

	// 插入列表首部
	s.records = append([]SniffRecord{record}, s.records...)
	if len(s.records) > s.maxRecords {
		s.records = s.records[:s.maxRecords]
	}
}

// pollConntrack 从 /proc/net/nf_conntrack 解析活跃连接
func (s *snifferService) pollConntrack() int {
	f, err := os.Open("/proc/net/nf_conntrack")
	if err != nil {
		f, err = os.Open("/proc/net/ip_conntrack")
		if err != nil {
			return 0
		}
	}
	defer f.Close()

	activeCount := 0
	scanner := bufio.NewScanner(f)
	for scanner.Scan() {
		line := scanner.Text()
		// 仅关注内网终端发出的出站连接
		hasV4LAN := strings.Contains(line, "src=192.168.0.")
		hasV6LAN := strings.Contains(line, "src=fe80:")
		if !hasV4LAN && !hasV6LAN {
			refreshRouterNetCache()
			routerNetMu.Lock()
			v6prefix := routerLANv6Prefix
			routerNetMu.Unlock()
			if v6prefix != "" && strings.Contains(line, "src=") {
				hasV6LAN = true // 交由下方 isLANClientIP(canonicalIP(raw)) 精确校验
			}
		}
		if !hasV4LAN && !hasV6LAN {
			continue
		}

		fields := strings.Fields(line)
		var proto, srcIP, dstIP, state string
		var dport int
		var bytesCount int64

		if len(fields) > 2 {
			proto = strings.ToUpper(fields[2])
		}

		// 严格取第一段（请求发起方向元组）
		for _, f := range fields {
			if strings.HasPrefix(f, "src=") && srcIP == "" {
				raw := strings.TrimPrefix(f, "src=")
				c := canonicalIP(raw)
				if isLANClientIP(c) {
					srcIP = c
				}
			} else if strings.HasPrefix(f, "dst=") && dstIP == "" {
				dstIP = canonicalIP(strings.TrimPrefix(f, "dst="))
			} else if strings.HasPrefix(f, "dport=") && dport == 0 {
				dport, _ = strconv.Atoi(strings.TrimPrefix(f, "dport="))
			} else if strings.HasPrefix(f, "bytes=") {
				bytesCount, _ = strconv.ParseInt(strings.TrimPrefix(f, "bytes="), 10, 64)
			} else if f == "ESTABLISHED" || f == "TIME_WAIT" || f == "CLOSE" || f == "SYN_SENT" {
				state = f
			}
		}

		if srcIP != "" && dstIP != "" && !isRouterSelfIP(dstIP) && !strings.HasPrefix(dstIP, "ff") {
			activeCount++
			protoName := proto
			if dport == 443 {
				protoName = "HTTPS"
			} else if dport == 80 {
				protoName = "HTTP"
			} else if dport == 53 {
				protoName = "DNS"
			}
			summary := fmt.Sprintf("内核连接跟踪 (%s)", state)
			s.addRecordWithDetails("", srcIP, dstIP, dport, protoName, "", "", state, "", summary, bytesCount)
		}
	}
	return activeCount
}

func (s *snifferService) start() {
	go s.startPacketCapture()

	// 定期轮询 /proc/net/nf_conntrack，确保抓包与活跃连接无缝互补
	go func() {
		ticker := time.NewTicker(2 * time.Second)
		defer ticker.Stop()
		for {
			select {
			case <-s.stopCh:
				return
			case <-ticker.C:
				s.mu.RLock()
				running := s.running
				s.mu.RUnlock()
				if running {
					s.pollConntrack()
				}
			}
		}
	}()
}

// ServeHTTP 提供抓包与访问分析 REST 接口
func (s *snifferService) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Cache-Control", "no-store")

	path := r.URL.Path

	// 1. 切换开关与控制抓包（支持 POST /air-api/devices/sniff 及 /toggle）
	if (path == "/air-api/devices/sniff" || path == "/air-api/devices/sniff/toggle") && r.Method == http.MethodPost {
		var payload struct {
			Running *bool `json:"running"`
		}
		s.mu.Lock()
		if r.Body != nil {
			_ = json.NewDecoder(r.Body).Decode(&payload)
		}
		if payload.Running != nil {
			s.running = *payload.Running
		} else {
			s.running = !s.running
		}
		status := s.running
		saveSnifferRunning(status)
		s.mu.Unlock()
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":      true,
			"running": status,
		})
		return
	}

	// 2. 清空记录
	if path == "/air-api/devices/sniff" && r.Method == http.MethodDelete {
		s.mu.Lock()
		s.records = make([]SniffRecord, 0, s.maxRecords)
		s.domainCounts = make(map[string]int)
		s.mu.Unlock()
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":      true,
			"cleared": true,
		})
		return
	}

	// 3. 更新抓包源头捕获过滤规则 (Capture Filter: 下沉至底层，仅抓符合条件的记录入库)
	if path == "/air-api/devices/sniff/filter" && r.Method == http.MethodPost {
		var newFilter SniffFilter
		if r.Body != nil {
			_ = json.NewDecoder(r.Body).Decode(&newFilter)
		}
		s.mu.Lock()
		s.filter = newFilter
		s.mu.Unlock()
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":     true,
			"filter": newFilter,
		})
		return
	}

	// 3. 查询抓包列表与访问分析统计
	if path == "/air-api/devices/sniff" && r.Method == http.MethodGet {
		deviceIP := r.URL.Query().Get("device_ip")
		search := strings.ToLower(strings.TrimSpace(r.URL.Query().Get("search")))
		limitStr := r.URL.Query().Get("limit")
		limit := 120
		if l, err := strconv.Atoi(limitStr); err == nil && l > 0 && l <= 500 {
			limit = l
		}

		s.mu.RLock()
		running := s.running
		var filtered []SniffRecord

		for _, rec := range s.records {
			if deviceIP != "" && rec.ClientIP != deviceIP {
				continue
			}
			if search != "" {
				match := strings.Contains(strings.ToLower(rec.Domain), search) ||
					strings.Contains(rec.ClientIP, search) ||
					strings.Contains(rec.DstIP, search) ||
					strings.Contains(strings.ToLower(rec.ClientName), search) ||
					strings.Contains(strings.ToLower(rec.Protocol), search)
				if !match {
					continue
				}
			}
			filtered = append(filtered, rec)
			if len(filtered) >= limit {
				break
			}
		}

		type domCount struct {
			domain string
			count  int
		}
		var topList []domCount
		for dom, count := range s.domainCounts {
			if dom != "" {
				topList = append(topList, domCount{dom, count})
			}
		}
		sort.Slice(topList, func(i, j int) bool {
			return topList[i].count > topList[j].count
		})

		var topDomains []DomainStat
		for i := 0; i < len(topList) && i < 10; i++ {
			topDomains = append(topDomains, DomainStat{
				Domain: topList[i].domain,
				Count:  topList[i].count,
			})
		}
		totalCaptured := len(s.records)
		s.mu.RUnlock()

		var devItems []SniffDeviceItem
		if s.devService != nil {
			s.devService.mu.Lock()
			onlineIPs := make(map[string]bool)
			for _, d := range s.devService.devices {
				if d.Online {
					for _, ip := range d.Addresses {
						onlineIPs[canonicalIP(ip)] = true
					}
				}
			}
			for mac, d := range s.devService.devices {
				primaryIP := ""
				for _, ip := range d.Addresses {
					if strings.HasPrefix(ip, "192.168.0.") {
						primaryIP = ip
						break
					}
				}
				if primaryIP == "" && len(d.Addresses) > 0 {
					primaryIP = d.Addresses[0]
				}
				// 离线且无备注、或者其 IP 已被当前在线设备接管的旧记录，不再混入抓包筛选下拉框
				if !d.Online && (d.Note == "" || (primaryIP != "" && onlineIPs[canonicalIP(primaryIP)])) {
					continue
				}
				name := d.Note
				if name == "" {
					if d.Source == "usb" {
						name = "USB 设备"
					} else if d.Name != "" {
						name = d.Name
					} else {
						name = "未命名设备"
					}
				}

				displayName := name
				if primaryIP != "" {
					displayName = fmt.Sprintf("%s (%s)", name, primaryIP)
				}

				devItems = append(devItems, SniffDeviceItem{
					IP:        primaryIP,
					MAC:       mac,
					Name:      displayName,
					Addresses: d.Addresses,
				})
			}
			s.devService.mu.Unlock()
		}

		resp := SniffStatusResponse{
			Running:       running,
			Filter:        s.filter,
			TotalCaptured: totalCaptured,
			ActiveConns:   len(filtered),
			Records:       filtered,
			TopDomains:    topDomains,
			Devices:       devItems,
		}
		_ = json.NewEncoder(w).Encode(resp)
		return
	}

	http.NotFound(w, r)
}
