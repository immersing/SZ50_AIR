package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

var proxyNodeSeq int64

// 透明代理本地端口。
// proxyTCPPort 同时硬编码在 proxy_iptables.sh 中（REDIRECT --to-ports 12345 与统计链），改一处必须同步另一处。
const (
	proxyTCPPort   = 12345 // 透明 TCP 重定向入口（dokodemo-door）
	proxyDNSPort   = 1054  // DNS 劫持目标：内置 DNS 模块入口
	proxySOCKSPort = 10808 // 仅设备本机可用的 SOCKS 入口
	// DNS 上游：命中 chinaDomains 的域名走直连的中立解析器，其余走隧道内的境外解析器。
	// skipFallback 保证境外域名不会被送给国内解析器（不泄露查询域名）。
	proxyDNSCNUpstream   = "223.5.5.5"
	proxyDNSCNUpstream2  = "119.29.29.29"
	proxyDNSIntlUpstream = "1.1.1.1"
)


type ProxyDayRecord struct {
	Date       string `json:"date"`
	RxBytes    uint64 `json:"rx_bytes"`
	TxBytes    uint64 `json:"tx_bytes"`
	TotalBytes uint64 `json:"total_bytes"`
}

type ProxySubscription struct {
	ID        string    `json:"id"`                   // 订阅唯一标识，如 "sub-1730000000-1"
	Name      string    `json:"name"`                 // 订阅自定义备注名称，如 "香港专线"
	URL       string    `json:"url"`                  // 订阅拉取 URL
	UpdatedAt time.Time `json:"updated_at"`           // 上次更新成功时间
	NodeCount int       `json:"node_count,omitempty"` // 该订阅下的节点数
}

type ProxyNode struct {
	ID        string    `json:"id"`
	Name      string    `json:"name"`
	Protocol  string    `json:"protocol"`
	Server    string    `json:"server"`
	Port      int       `json:"port"`
	Link      string    `json:"link"`
	LatencyMS int       `json:"latency_ms"`
	AddedAt   time.Time `json:"added_at"`
	Source    string    `json:"source,omitempty"`  // "custom" or "subscription"
	SubID     string    `json:"sub_id,omitempty"`  // 所属订阅 ID
	SubURL    string    `json:"sub_url,omitempty"` // 所属订阅地址
}

type NetworkSpeedPoint struct {
	At            time.Time `json:"at"`
	TotalDownBps  uint64    `json:"total_down_bps"`
	TotalUpBps    uint64    `json:"total_up_bps"`
	ProxyDownBps  uint64    `json:"proxy_down_bps"`
	ProxyUpBps    uint64    `json:"proxy_up_bps"`
	DirectDownBps uint64    `json:"direct_down_bps"`
	DirectUpBps   uint64    `json:"direct_up_bps"`
}

type proxyState struct {
	Enabled       bool        `json:"enabled"`
	RoutingMode   string      `json:"routing_mode"` // "bypass_cn" or "global"
	ActiveNodeID  string      `json:"active_node_id"`
	Nodes         []ProxyNode `json:"nodes"`
	BypassList    []string    `json:"bypass_list,omitempty"`
	BypassEnabled *bool       `json:"bypass_enabled,omitempty"` // 排除名单总开关（缺省 = 启用）
	Subscriptions []ProxySubscription `json:"subscriptions,omitempty"` // 多订阅源并列列表
	SubURL        string      `json:"sub_url,omitempty"`        // 兼容保留：最近使用的订阅链接
	SubUpdatedAt  time.Time   `json:"sub_updated_at,omitempty"` // 兼容保留：上次订阅更新时间
	AutoSelectBest *bool      `json:"auto_select_best,omitempty"` // 自动选优主开关（缺省 = 开启）

	// UDP 策略（各自独立开关）
	QuicBlock    bool  `json:"quic_block"`               // 下游 UDP 443 拒止（QUIC 收口，逼回 TCP 走代理）
	IPv6UDPBlock *bool `json:"ipv6_udp_block,omitempty"` // IPv6 拒止链是否连同 UDP 一起拒（缺省 = 是）
	IPv6Reject   *bool `json:"ipv6_reject,omitempty"`    // 是否拒止下游 IPv6（缺省 = 拒止；不随代理总开关变化）
	UDPStrict    *bool `json:"udp_strict,omitempty"`     // UDP 全量拒止：拒止下游全部 UDP（含 WebRTC/游戏/QUIC）
	DnsTunnel    *bool `json:"dns_tunnel,omitempty"`     // 境外域名解析是否经隧道（缺省 = 经隧道；国内域名始终本地直连解析）

	// 链式代理（前置中转跳 -> 当前落地节点）
	ChainEnabled bool   `json:"chain_enabled"`
	ChainNodeID  string `json:"chain_node_id,omitempty"`


	// Legacy backward compatibility fields
	NodeLink  string    `json:"node_link"`
	NodeName  string    `json:"node_name"`
	Protocol  string    `json:"protocol"`
	Server    string    `json:"server"`
	Port      int       `json:"port"`
	UpdatedAt time.Time `json:"updated_at"`
}

type proxyStatus struct {
	Enabled       bool        `json:"enabled"`
	Running       bool        `json:"running"`
	RoutingMode   string      `json:"routing_mode"`
	ActiveNodeID  string      `json:"active_node_id"`
	Nodes         []ProxyNode `json:"nodes"`
	BypassList    []string    `json:"bypass_list"`
	BypassEnabled bool        `json:"bypass_enabled"`
	Subscriptions []ProxySubscription `json:"subscriptions,omitempty"`
	SubURL        string      `json:"sub_url,omitempty"`
	SubUpdatedAt  string      `json:"sub_updated_at,omitempty"`
	AutoSelectBest bool       `json:"auto_select_best"`
	QuicBlock     bool        `json:"quic_block"`
	IPv6UDPBlock  bool        `json:"ipv6_udp_block"`
	IPv6Reject    bool        `json:"ipv6_reject"`
	UDPStrict     bool        `json:"udp_strict"`
	DnsTunnel     bool        `json:"dns_tunnel"`
	ChainEnabled  bool        `json:"chain_enabled"`
	ChainNodeID   string      `json:"chain_node_id,omitempty"`
	ChainNodeName string      `json:"chain_node_name,omitempty"`
	NodeName      string      `json:"node_name"`
	Protocol      string      `json:"protocol"`
	Server        string      `json:"server"`
	Port          int         `json:"port"`
	NodeLink      string      `json:"node_link"`
	MemoryRSSKB   int         `json:"memory_rss_kb"`
	LatencyMS     int         `json:"latency_ms"`
	LastError     string      `json:"last_error"`
	UpdatedAt     string      `json:"updated_at"`
}

type proxyManager struct {
	mu         sync.RWMutex
	state      proxyState
	statePath  string
	dir        string
	xrayBin    string
	xrayPID    string
	iptables   string
	configPath string
	lastError  string

	// Real-time network speed ring buffer
	speedSamples []NetworkSpeedPoint
	lastSampleAt time.Time
	lastTotalRx  uint64
	lastTotalTx  uint64
	lastProxyRx  uint64
	lastProxyTx  uint64

	// 30-day daily proxy traffic store
	dailyRecordPath   string
	dailyProxyRecords []ProxyDayRecord
	lastDailySave     time.Time

	// 蜂窝网卡基准偏移（用于「清空统计」时对底层网卡累计流量做差值，实现真正清零）
	cellularBasePath   string
	cellularBaseDate   string
	cellularBaseRx     uint64
	cellularBaseTx     uint64
	lastAutoRecover    time.Time
	lastBypassIPs      string
	lastIPSync         time.Time
}

var proxyService = &proxyManager{
	dir:               "/home/root/admin-auth/proxy",
	statePath:         "/home/root/admin-auth/proxy/state.json",
	configPath:        "/home/root/admin-auth/proxy/config.json",
	dailyRecordPath:   "/home/root/admin-auth/proxy/daily_traffic.json",
	cellularBasePath:  "/home/root/admin-auth/proxy/cellular_base.json",
	xrayBin:           "/home/root/admin-auth/xray",
	xrayPID:           "/var/run/xray.pid",
	iptables:          "/home/root/admin-auth/proxy_iptables.sh",
	speedSamples:      make([]NetworkSpeedPoint, 0, 30),
	dailyProxyRecords: make([]ProxyDayRecord, 0),
}

func (m *proxyManager) start() {
	m.mu.Lock()
	_ = os.MkdirAll(m.dir, 0755)
	m.loadState()
	m.loadDailyRecordsLocked()
	if m.state.Enabled && m.getActiveNodeLocked() != nil {
		if err := m.applyLocked(); err != nil {
			m.lastError = err.Error()
		}
	} else {
		// Ensure clean iptables state
		_ = exec.Command(m.iptables, "stop").Run()
	}
	m.loadCellularBaseLocked()
	m.mu.Unlock()

	// Start background speed sampler
	go m.speedSamplerLoop()
}

func (m *proxyManager) loadCellularBaseLocked() {
	if m.cellularBasePath == "" {
		m.cellularBasePath = "/home/root/admin-auth/proxy/cellular_base.json"
	}
	data, err := os.ReadFile(m.cellularBasePath)
	if err == nil {
		var base struct {
			Date string `json:"date"`
			Rx   uint64 `json:"rx"`
			Tx   uint64 `json:"tx"`
		}
		if json.Unmarshal(data, &base) == nil {
			m.cellularBaseDate = base.Date
			m.cellularBaseRx = base.Rx
			m.cellularBaseTx = base.Tx
		}
	}
}

func (m *proxyManager) saveCellularBaseLocked() {
	if m.cellularBasePath == "" {
		m.cellularBasePath = "/home/root/admin-auth/proxy/cellular_base.json"
	}
	_ = os.MkdirAll(filepath.Dir(m.cellularBasePath), 0755)
	data, err := json.Marshal(map[string]interface{}{
		"date": m.cellularBaseDate,
		"rx":   m.cellularBaseRx,
		"tx":   m.cellularBaseTx,
	})
	if err == nil {
		_ = os.WriteFile(m.cellularBasePath, data, 0644)
	}
}

func (m *proxyManager) loadDailyRecordsLocked() {
	if m.dailyRecordPath == "" {
		m.dailyRecordPath = "/home/root/admin-auth/proxy/daily_traffic.json"
	}
	data, err := os.ReadFile(m.dailyRecordPath)
	if err != nil {
		m.dailyProxyRecords = make([]ProxyDayRecord, 0)
		return
	}
	var records []ProxyDayRecord
	if err := json.Unmarshal(data, &records); err == nil {
		// 历史脏数据自愈：单日代理流量不可能超过 500GB（本设备几个月总物理流量也不超过 100GB）
		// 若发现被历史跳变注入的 TB 级别异常脏数据，自动修正清洗，杜绝永久污染前端
		dirtyFixed := false
		for i := range records {
			if records[i].TotalBytes > 500*1024*1024*1024 {
				records[i].RxBytes = 0
				records[i].TxBytes = 0
				records[i].TotalBytes = 0
				dirtyFixed = true
			}
		}
		m.dailyProxyRecords = records
		if dirtyFixed {
			m.saveDailyRecordsLocked()
		}
	} else {
		m.dailyProxyRecords = make([]ProxyDayRecord, 0)
	}
}

func (m *proxyManager) saveDailyRecordsLocked() {
	if m.dailyRecordPath == "" {
		m.dailyRecordPath = "/home/root/admin-auth/proxy/daily_traffic.json"
	}
	_ = os.MkdirAll(filepath.Dir(m.dailyRecordPath), 0755)
	data, err := json.MarshalIndent(m.dailyProxyRecords, "", "  ")
	if err != nil {
		return
	}
	tmp := m.dailyRecordPath + ".tmp"
	if err := os.WriteFile(tmp, data, 0644); err == nil {
		_ = os.Rename(tmp, m.dailyRecordPath)
	}
}

func (m *proxyManager) recordProxyTrafficDeltaLocked(deltaRx, deltaTx uint64) {
	if deltaRx == 0 && deltaTx == 0 {
		return
	}
	today := time.Now().Format("2006-01-02")
	found := false
	for i := range m.dailyProxyRecords {
		if m.dailyProxyRecords[i].Date == today {
			m.dailyProxyRecords[i].RxBytes += deltaRx
			m.dailyProxyRecords[i].TxBytes += deltaTx
			m.dailyProxyRecords[i].TotalBytes = m.dailyProxyRecords[i].RxBytes + m.dailyProxyRecords[i].TxBytes
			found = true
			break
		}
	}
	if !found {
		m.dailyProxyRecords = append(m.dailyProxyRecords, ProxyDayRecord{
			Date:       today,
			RxBytes:    deltaRx,
			TxBytes:    deltaTx,
			TotalBytes: deltaRx + deltaTx,
		})
	}
	if len(m.dailyProxyRecords) > 30 {
		m.dailyProxyRecords = m.dailyProxyRecords[len(m.dailyProxyRecords)-30:]
	}
	if time.Since(m.lastDailySave) > 30*time.Second {
		m.saveDailyRecordsLocked()
		m.lastDailySave = time.Now()
	}
}

func deriveSubscriptionName(subURL string, seq int) string {
	u, err := url.Parse(subURL)
	if err == nil && u.Hostname() != "" {
		host := u.Hostname()
		parts := strings.Split(host, ".")
		if len(parts) >= 2 {
			mainDomain := strings.Join(parts[len(parts)-2:], ".")
			return fmt.Sprintf("订阅 %d (%s)", seq, mainDomain)
		}
		return fmt.Sprintf("订阅 %d (%s)", seq, host)
	}
	return fmt.Sprintf("订阅 %d", seq)
}

func (m *proxyManager) loadState() {
	data, err := os.ReadFile(m.statePath)
	if err != nil {
		if m.state.RoutingMode == "" {
			m.state.RoutingMode = "bypass_cn"
		}
		return
	}
	_ = json.Unmarshal(data, &m.state)

	if m.state.RoutingMode == "" {
		m.state.RoutingMode = "bypass_cn"
	}
	if m.state.BypassList == nil {
		m.state.BypassList = []string{}
	}
	if m.state.IPv6UDPBlock == nil {
		def := true
		m.state.IPv6UDPBlock = &def
	}

	// Migrate legacy single node to Nodes slice if needed
	if len(m.state.Nodes) == 0 && m.state.NodeLink != "" {
		out, err := parseProxyLink(m.state.NodeLink)
		name := m.state.NodeName
		proto := m.state.Protocol
		server := m.state.Server
		port := m.state.Port
		if err == nil && out != nil {
			if name == "" {
				name = out.Name
			}
			if proto == "" {
				proto = out.Protocol
			}
			if server == "" {
				server = out.Server
			}
			if port == 0 {
				port = out.Port
			}
		}
		node := ProxyNode{
			ID:       "node-1",
			Name:     name,
			Protocol: proto,
			Server:   server,
			Port:     port,
			Link:     m.state.NodeLink,
			AddedAt:  time.Now(),
		}
		m.state.Nodes = []ProxyNode{node}
		m.state.ActiveNodeID = "node-1"
	}

		// 节点 ID 全局唯一性自愈：杜绝多订阅更新时秒级时间戳撞车导致 ID 冲突
	seenIDs := make(map[string]bool)
	idChanged := false
	for i := range m.state.Nodes {
		id := m.state.Nodes[i].ID
		if id == "" || seenIDs[id] {
			prefix := "node"
			if m.state.Nodes[i].SubID != "" {
				prefix = m.state.Nodes[i].SubID
			}
			newID := fmt.Sprintf("%s-%d-%03d", prefix, time.Now().UnixNano()%100000000, i+1)
			m.state.Nodes[i].ID = newID
			seenIDs[newID] = true
			idChanged = true
		} else {
			seenIDs[id] = true
		}
	}
	if idChanged {
		_ = m.saveState()
	}

// Ensure ActiveNodeID is valid
	if m.state.ActiveNodeID == "" && len(m.state.Nodes) > 0 {
		m.state.ActiveNodeID = m.state.Nodes[0].ID
	}

	// 历史节点数据兼容迁移：补全 Source 分类
	for i := range m.state.Nodes {
		if m.state.Nodes[i].Source == "" {
			if m.state.Nodes[i].SubURL != "" || strings.HasPrefix(m.state.Nodes[i].ID, "node-1793518575-") {
				m.state.Nodes[i].Source = "subscription"
			} else {
				m.state.Nodes[i].Source = "custom"
			}
		}
	}

	// 历史单订阅平滑迁移为 Subscriptions 列表
	if len(m.state.Subscriptions) == 0 && m.state.SubURL != "" {
		subID := "sub-default"
		subName := deriveSubscriptionName(m.state.SubURL, 1)
		m.state.Subscriptions = []ProxySubscription{
			{
				ID:        subID,
				Name:      subName,
				URL:       m.state.SubURL,
				UpdatedAt: m.state.SubUpdatedAt,
			},
		}
		for i := range m.state.Nodes {
			if m.state.Nodes[i].Source == "subscription" {
				if m.state.Nodes[i].SubID == "" {
					m.state.Nodes[i].SubID = subID
				}
				if m.state.Nodes[i].SubURL == "" {
					m.state.Nodes[i].SubURL = m.state.SubURL
				}
			}
		}
	} else if len(m.state.Subscriptions) > 0 {
		for i := range m.state.Nodes {
			if m.state.Nodes[i].Source == "subscription" && m.state.Nodes[i].SubID == "" {
				for _, sub := range m.state.Subscriptions {
					if sub.URL == m.state.Nodes[i].SubURL {
						m.state.Nodes[i].SubID = sub.ID
						break
					}
				}
				if m.state.Nodes[i].SubID == "" && len(m.state.Subscriptions) > 0 {
					m.state.Nodes[i].SubID = m.state.Subscriptions[0].ID
				}
			}
		}
	}

	m.syncActiveNodeFieldsLocked()
}

func (m *proxyManager) syncActiveNodeFieldsLocked() {
	active := m.getActiveNodeLocked()
	if active != nil {
		m.state.NodeLink = active.Link
		m.state.NodeName = active.Name
		m.state.Protocol = active.Protocol
		m.state.Server = active.Server
		m.state.Port = active.Port
	} else {
		m.state.NodeLink = ""
		m.state.NodeName = ""
		m.state.Protocol = ""
		m.state.Server = ""
		m.state.Port = 0
	}
}

func (m *proxyManager) getActiveNodeLocked() *ProxyNode {
	if m.state.ActiveNodeID != "" {
		for i := range m.state.Nodes {
			if m.state.Nodes[i].ID == m.state.ActiveNodeID {
				return &m.state.Nodes[i]
			}
		}
	}
	if len(m.state.Nodes) > 0 {
		m.state.ActiveNodeID = m.state.Nodes[0].ID
		return &m.state.Nodes[0]
	}
	return nil
}

func (m *proxyManager) findNodeByIDLocked(id string) *ProxyNode {
	if id == "" {
		return nil
	}
	for i := range m.state.Nodes {
		if m.state.Nodes[i].ID == id {
			return &m.state.Nodes[i]
		}
	}
	return nil
}

func nextSubIDLocked(subs []ProxySubscription) string {
	exists := func(id string) bool {
		for _, s := range subs {
			if s.ID == id {
				return true
			}
		}
		return false
	}
	base := time.Now().UnixNano()
	for i := 0; ; i++ {
		id := fmt.Sprintf("sub-%d", base+int64(i))
		if !exists(id) {
			return id
		}
	}
}

// bypassEnabled 报告代理排除名单是否生效；字段缺省视为启用。
func (m *proxyManager) autoSelectBestEnabled() bool {
	if m.state.AutoSelectBest == nil {
		return true
	}
	return *m.state.AutoSelectBest
}

func (m *proxyManager) bypassEnabled() bool {
	if m.state.BypassEnabled == nil {
		return true
	}
	return *m.state.BypassEnabled
}

// ipv6RejectEnabled 报告配置上是否拒止下游 IPv6。
// 未显式设置时默认拒止：境外双栈站点若走 IPv6 会绕开代理，既慢又暴露真实地址，可由用户手动覆盖。
// 该值只反映配置本身，不随代理总开关变化（关代理不再把开关状态一起改掉）、也不随分流模式变化；
// 是否真正生效取决于代理是否在运行（规则整链在代理停止时被清理），这一层由前端卡片的状态栏呈现。
func (m *proxyManager) ipv6RejectEnabled() bool {
	if m.state.IPv6Reject != nil {
		return *m.state.IPv6Reject
	}
	return true
}

// udpStrictEnabled 报告是否启用UDP 全量拒止（拒止下游全部 UDP）。
// 缺省关闭；开启后 WebRTC（STUN/TURN）、联机游戏、QUIC 等一切 UDP 都会被拒（客户端回退 TCP）。
// 不影响：局域网 DHCP（二层广播走 INPUT）、本地 DNS 解析（已被 nat 劫持到 1054，不经 FORWARD）、设备管理页（INPUT）。
func (m *proxyManager) udpStrictEnabled() bool {
	if m.state.UDPStrict == nil {
		return false
	}
	return *m.state.UDPStrict
}

// dnsTunnelEnabled 报告境外域名的 DNS 解析是否经代理隧道。
// 字段缺省视为开启（保持既有行为）；国内域名始终由本地解析器直连解析。
func (m *proxyManager) dnsTunnelEnabled() bool {
	if m.state.DnsTunnel == nil {
		return true
	}
	return *m.state.DnsTunnel
}


// ipv6UDPBlocked 报告 IPv6 拒止链是否连同 UDP 一起拒止；字段缺省视为开启（保持既有行为）。
func (m *proxyManager) ipv6UDPBlocked() bool {
	if m.state.IPv6UDPBlock == nil {
		return true
	}
	return *m.state.IPv6UDPBlock
}

func (m *proxyManager) saveState() error {
	m.syncActiveNodeFieldsLocked()
	m.state.UpdatedAt = time.Now()
	data, err := json.MarshalIndent(m.state, "", "  ")
	if err != nil {
		return err
	}
	return os.WriteFile(m.statePath, data, 0600)
}

// ParsedOutbound represents a single node outbound config for Xray
type ParsedOutbound struct {
	Protocol string
	Name     string
	Server   string
	Port     int
	Config   map[string]interface{}
}

func parseProxyLink(raw string) (*ParsedOutbound, error) {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return nil, fmt.Errorf("节点链接不能为空")
	}

	if strings.HasPrefix(raw, "vmess://") {
		return parseVMess(raw)
	} else if strings.HasPrefix(raw, "vless://") {
		return parseVLESS(raw)
	} else if strings.HasPrefix(raw, "trojan://") {
		return parseTrojan(raw)
	} else if strings.HasPrefix(raw, "ss://") {
		return parseShadowsocks(raw)
	}
	return nil, fmt.Errorf("不支持的代理链接格式，仅支持 vless://, vmess://, trojan://, ss://")
}

func normalizeFingerprint(fp string) string {
	fp = strings.TrimSpace(fp)
	if fp == "" {
		return "chrome"
	}
	return fp
}

func makeTLSSettings(sni, fp string) map[string]interface{} {
	return map[string]interface{}{
		"serverName":    sni,
		"allowInsecure": false,
		"fingerprint":   normalizeFingerprint(fp),
	}
}

func parseVLESS(raw string) (*ParsedOutbound, error) {
	u, err := url.Parse(raw)
	if err != nil {
		return nil, fmt.Errorf("解析 VLESS 链接失败: %v", err)
	}

	uuid := u.User.Username()
	host := u.Hostname()
	port, err := strconv.Atoi(u.Port())
	if err != nil || port <= 0 {
		port = 443
	}

	name := u.Fragment
	if name == "" {
		name = fmt.Sprintf("VLESS-%s:%d", host, port)
	} else {
		name, _ = url.QueryUnescape(name)
	}

	query := u.Query()
	security := query.Get("security")
	netType := query.Get("type")
	if netType == "" {
		netType = "tcp"
	}
	sni := query.Get("sni")
	if sni == "" {
		sni = host
	}

	streamSettings := map[string]interface{}{
		"network": netType,
	}

	if security == "tls" || security == "reality" {
		streamSettings["security"] = security
		fp := normalizeFingerprint(query.Get("fp"))
		if security == "tls" {
			streamSettings["tlsSettings"] = makeTLSSettings(sni, fp)
		} else if security == "reality" {
			reality := map[string]interface{}{
				"show":        false,
				"fingerprint": fp,
				"serverName":  sni,
				"publicKey":   query.Get("pbk"),
				"shortId":     query.Get("sid"),
				"spiderX":     query.Get("spx"),
			}
			streamSettings["realitySettings"] = reality
		}
	}

	if netType == "ws" {
		wsPath := query.Get("path")
		if wsPath == "" {
			wsPath = "/"
		}
		streamSettings["wsSettings"] = map[string]interface{}{
			"path": wsPath,
			"headers": map[string]string{
				"Host": query.Get("host"),
			},
		}
	} else if netType == "grpc" {
		streamSettings["grpcSettings"] = map[string]interface{}{
			"serviceName": query.Get("serviceName"),
		}
	}

	out := map[string]interface{}{
		"tag":            "proxy",
		"protocol":       "vless",
		"streamSettings": streamSettings,
		"settings": map[string]interface{}{
			"vnext": []map[string]interface{}{
				{
					"address": host,
					"port":    port,
					"users": []map[string]interface{}{
						{
							"id":         uuid,
							"encryption": "none",
							"flow":       query.Get("flow"),
						},
					},
				},
			},
		},
	}

	return &ParsedOutbound{
		Protocol: "vless",
		Name:     name,
		Server:   host,
		Port:     port,
		Config:   out,
	}, nil
}

func parseVMess(raw string) (*ParsedOutbound, error) {
	b64Part := strings.TrimPrefix(raw, "vmess://")
	decoded, err := decodeBase64Flexible(b64Part)
	if err != nil {
		return nil, fmt.Errorf("解析 VMess base64 失败: %v", err)
	}

	var data map[string]interface{}
	if err := json.Unmarshal(decoded, &data); err != nil {
		return nil, fmt.Errorf("解析 VMess JSON 失败: %v", err)
	}

	host, _ := data["add"].(string)
	var port int
	switch p := data["port"].(type) {
	case float64:
		port = int(p)
	case string:
		port, _ = strconv.Atoi(p)
	}
	if port <= 0 {
		port = 443
	}

	uuid, _ := data["id"].(string)
	name, _ := data["ps"].(string)
	if name == "" {
		name = fmt.Sprintf("VMess-%s:%d", host, port)
	}

	netType, _ := data["net"].(string)
	if netType == "" {
		netType = "tcp"
	}
	security, _ := data["tls"].(string)
	sni, _ := data["sni"].(string)
	if sni == "" {
		sni, _ = data["host"].(string)
	}
	if sni == "" {
		sni = host
	}

	streamSettings := map[string]interface{}{
		"network": netType,
	}
	if security == "tls" {
		fp, _ := data["fp"].(string)
		streamSettings["security"] = "tls"
		streamSettings["tlsSettings"] = makeTLSSettings(sni, fp)
	}
	if netType == "ws" {
		wsPath, _ := data["path"].(string)
		if wsPath == "" {
			wsPath = "/"
		}
		h, _ := data["host"].(string)
		streamSettings["wsSettings"] = map[string]interface{}{
			"path": wsPath,
			"headers": map[string]string{
				"Host": h,
			},
		}
	}

	out := map[string]interface{}{
		"tag":            "proxy",
		"protocol":       "vmess",
		"streamSettings": streamSettings,
		"settings": map[string]interface{}{
			"vnext": []map[string]interface{}{
				{
					"address": host,
					"port":    port,
					"users": []map[string]interface{}{
						{
							"id":       uuid,
							"alterId":  0,
							"security": "auto",
						},
					},
				},
			},
		},
	}

	return &ParsedOutbound{
		Protocol: "vmess",
		Name:     name,
		Server:   host,
		Port:     port,
		Config:   out,
	}, nil
}

func parseTrojan(raw string) (*ParsedOutbound, error) {
	u, err := url.Parse(raw)
	if err != nil {
		return nil, fmt.Errorf("解析 Trojan 链接失败: %v", err)
	}

	password := u.User.Username()
	host := u.Hostname()
	port, err := strconv.Atoi(u.Port())
	if err != nil || port <= 0 {
		port = 443
	}

	name := u.Fragment
	if name == "" {
		name = fmt.Sprintf("Trojan-%s:%d", host, port)
	} else {
		name, _ = url.QueryUnescape(name)
	}

	query := u.Query()
	sni := query.Get("sni")
	if sni == "" {
		sni = host
	}

	netType := query.Get("type")
	if netType == "" {
		netType = "tcp"
	}

	streamSettings := map[string]interface{}{
		"network":     netType,
		"security":    "tls",
		"tlsSettings": makeTLSSettings(sni, query.Get("fp")),
	}

	if netType == "ws" {
		wsPath := query.Get("path")
		if wsPath == "" {
			wsPath = "/"
		}
		streamSettings["wsSettings"] = map[string]interface{}{
			"path": wsPath,
			"headers": map[string]string{
				"Host": query.Get("host"),
			},
		}
	}

	out := map[string]interface{}{
		"tag":            "proxy",
		"protocol":       "trojan",
		"streamSettings": streamSettings,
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

	return &ParsedOutbound{
		Protocol: "trojan",
		Name:     name,
		Server:   host,
		Port:     port,
		Config:   out,
	}, nil
}

func parseShadowsocks(raw string) (*ParsedOutbound, error) {
	u, err := url.Parse(raw)
	if err != nil {
		return nil, fmt.Errorf("解析 Shadowsocks 链接失败: %v", err)
	}

	var method, password, host string
	var port int

	name := u.Fragment
	if name != "" {
		name, _ = url.QueryUnescape(name)
	}

	if u.User != nil {
		method = u.User.Username()
		password, _ = u.User.Password()
		host = u.Hostname()
		port, _ = strconv.Atoi(u.Port())
	}

	if method == "" || password == "" || host == "" {
		b64Part := strings.TrimPrefix(raw, "ss://")
		if idx := strings.Index(b64Part, "#"); idx != -1 {
			b64Part = b64Part[:idx]
		}
		if atIdx := strings.Index(b64Part, "@"); atIdx != -1 {
			userBytes, err := decodeBase64Flexible(b64Part[:atIdx])
			if err == nil {
				parts := strings.SplitN(string(userBytes), ":", 2)
				if len(parts) == 2 {
					method = parts[0]
					password = parts[1]
				}
			}
			hostPort := b64Part[atIdx+1:]
			hp := strings.Split(hostPort, ":")
			if len(hp) == 2 {
				host = hp[0]
				port, _ = strconv.Atoi(hp[1])
			}
		} else {
			decoded, err := decodeBase64Flexible(b64Part)
			if err == nil {
				str := string(decoded)
				atIdx := strings.Index(str, "@")
				if atIdx != -1 {
					mp := strings.SplitN(str[:atIdx], ":", 2)
					if len(mp) == 2 {
						method = mp[0]
						password = mp[1]
					}
					hp := strings.Split(str[atIdx+1:], ":")
					if len(hp) == 2 {
						host = hp[0]
						port, _ = strconv.Atoi(hp[1])
					}
				}
			}
		}
	}

	if host == "" || port <= 0 || method == "" {
		return nil, fmt.Errorf("无效的 Shadowsocks 节点参数")
	}

	if name == "" {
		name = fmt.Sprintf("SS-%s:%d", host, port)
	}

	out := map[string]interface{}{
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

	return &ParsedOutbound{
		Protocol: "shadowsocks",
		Name:     name,
		Server:   host,
		Port:     port,
		Config:   out,
	}, nil
}

func decodeBase64Flexible(s string) ([]byte, error) {
	s = strings.TrimSpace(s)
	// Try standard
	if b, err := base64.StdEncoding.DecodeString(s); err == nil {
		return b, nil
	}
	// Try RawStdEncoding
	if b, err := base64.RawStdEncoding.DecodeString(s); err == nil {
		return b, nil
	}
	// Try URLEncoding
	if b, err := base64.URLEncoding.DecodeString(s); err == nil {
		return b, nil
	}
	// Try RawURLEncoding
	if b, err := base64.RawURLEncoding.DecodeString(s); err == nil {
		return b, nil
	}
	// Try adding padding
	if m := len(s) % 4; m != 0 {
		s += strings.Repeat("=", 4-m)
		if b, err := base64.StdEncoding.DecodeString(s); err == nil {
			return b, nil
		}
		if b, err := base64.URLEncoding.DecodeString(s); err == nil {
			return b, nil
		}
	}
	return nil, fmt.Errorf("base64 解码失败")
}

func parseSubscriptionText(text string) ([]ProxyNode, error) {
	text = strings.TrimSpace(text)
	if text == "" {
		return nil, fmt.Errorf("内容为空")
	}

	// Try base64 decoding the whole content
	if decoded, err := decodeBase64Flexible(text); err == nil && len(decoded) > 0 {
		decStr := string(decoded)
		if strings.Contains(decStr, "://") {
			text = decStr
		}
	}

	scanner := bufio.NewScanner(strings.NewReader(text))
	scanner.Buffer(make([]byte, 64*1024), 256*1024)
	var nodes []ProxyNode
	now := time.Now()
	idx := 0

	for scanner.Scan() {
		line := strings.TrimSpace(scanner.Text())
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		out, err := parseProxyLink(line)
		if err != nil {
			continue
		}
		idx++
		nodeID := fmt.Sprintf("node-%d-%d-%04d", time.Now().UnixNano(), atomic.AddInt64(&proxyNodeSeq, 1), idx)
		nodes = append(nodes, ProxyNode{
			ID:       nodeID,
			Name:     out.Name,
			Protocol: out.Protocol,
			Server:   out.Server,
			Port:     out.Port,
			Link:     line,
			AddedAt:  now,
		})
	}

	if len(nodes) == 0 {
		return nil, fmt.Errorf("未从内容中解析出有效的节点链接")
	}
	return nodes, nil
}

func fetchSubscription(subURL string) ([]ProxyNode, error) {
	subURL = strings.TrimSpace(subURL)
	if !strings.HasPrefix(subURL, "http://") && !strings.HasPrefix(subURL, "https://") {
		return nil, fmt.Errorf("无效的订阅链接，必须以 http:// 或 https:// 开头")
	}

	doFetch := func(transport http.RoundTripper, timeout time.Duration) ([]byte, error) {
		client := &http.Client{
			Timeout: timeout,
		}
		if transport != nil {
			client.Transport = transport
		}
		req, err := http.NewRequest("GET", subURL, nil)
		if err != nil {
			return nil, err
		}
		req.Header.Set("User-Agent", "v2rayN/6.23 Clash/1.18.0 (SZ50-AIR)")

		resp, err := client.Do(req)
		if err != nil {
			return nil, err
		}
		defer resp.Body.Close()

		if resp.StatusCode != 200 {
			return nil, fmt.Errorf("订阅服务器返回 HTTP %d", resp.StatusCode)
		}

		body, err := io.ReadAll(io.LimitReader(resp.Body, 2<<20)) // 2MB max
		if err != nil {
			return nil, fmt.Errorf("读取订阅内容失败: %v", err)
		}
		return body, nil
	}

	// 1. 先尝试直连（6秒超时）
	body, directErr := doFetch(nil, 6*time.Second)
	if directErr == nil && len(body) > 0 {
		return parseSubscriptionText(string(body))
	}

	// 2. 直连失败时，若设备本机代理 (10808) 处于监听状态，尝试通过本地 SOCKS5 代理通道拉取（10秒超时）
	socksAddr := fmt.Sprintf("127.0.0.1:%d", proxySOCKSPort)
	if conn, err := net.DialTimeout("tcp", socksAddr, 500*time.Millisecond); err == nil {
		_ = conn.Close()
		if socksURL, err := url.Parse("socks5://" + socksAddr); err == nil {
			socksTransport := &http.Transport{
				Proxy: http.ProxyURL(socksURL),
			}
			if proxyBody, proxyErr := doFetch(socksTransport, 10*time.Second); proxyErr == nil && len(proxyBody) > 0 {
				return parseSubscriptionText(string(proxyBody))
			}
		}
	}

	if directErr != nil {
		errStr := strings.ToLower(directErr.Error())
		hint := ""
		if strings.Contains(errStr, "reset") || strings.Contains(errStr, "timeout") || strings.Contains(errStr, "deadline") || strings.Contains(errStr, "refused") || strings.Contains(errStr, "no such host") {
			hint = "（该订阅链接可能已被防火墙拦截或连接超时；若已有可用节点，请开启代理开关后再点击全量更新）"
		}
		if hint != "" {
			return nil, fmt.Errorf("拉取订阅失败: %v %s", directErr, hint)
		}
		return nil, fmt.Errorf("拉取订阅失败: %v", directErr)
	}
	return nil, fmt.Errorf("未获取到有效的订阅内容")
}

func buildXrayConfig(outbound *ParsedOutbound, routingMode string, bypassList []string, dnsTunnel bool) map[string]interface{} {
	return buildXrayConfigWithChain(outbound, nil, routingMode, bypassList, dnsTunnel)
}

func cloneShallowMap(src map[string]interface{}) map[string]interface{} {
	dst := make(map[string]interface{}, len(src))
	for k, v := range src {
		dst[k] = v
	}
	return dst
}

func buildXrayConfigWithChain(outbound *ParsedOutbound, chainOutbound *ParsedOutbound, routingMode string, bypassList []string, dnsTunnel bool) map[string]interface{} {
	if routingMode == "" {
		routingMode = "bypass_cn"
	}

	// DNS 上游走向：开隧道时引入境外解析器（境外域名经隧道解析），关隧道时只留国内解析器。
	dnsInUpstream := proxyDNSCNUpstream
	dnsServers := []map[string]interface{}{}
	if dnsTunnel {
		dnsInUpstream = proxyDNSIntlUpstream
		dnsServers = append(dnsServers,
			map[string]interface{}{
				"address":      proxyDNSCNUpstream,
				"domains":      chinaDomains,
				"skipFallback": true,
			},
			map[string]interface{}{
				// 使用 tcp:// 走 TCP 53 经代理隧道解析，避免宝云等不支持/禁用 UDP 转发的节点导致境外 DNS 查询黑洞超时
				"address": "tcp://" + proxyDNSIntlUpstream,
				"port":    53,
			},
		)
	} else {
		dnsServers = append(dnsServers,
			map[string]interface{}{
				"address": proxyDNSCNUpstream,
			},
			map[string]interface{}{
				"address": proxyDNSCNUpstream2,
			},
		)
	}

	// Base routing rules：下游 DNS 查询一律交给内置 DNS 模块；国内解析器直接出网。
	rules := []map[string]interface{}{
		{
			"type":        "field",
			"inboundTag":  []string{"dns-in"},
			"outboundTag": "dns-out",
		},
		{
			"type":        "field",
			"ip":          []string{proxyDNSCNUpstream + "/32"},
			"outboundTag": "direct",
		},
		{
			"type":        "field",
			"ip":          []string{proxyDNSCNUpstream2 + "/32"},
			"outboundTag": "direct",
		},
	}
	if dnsTunnel {
		// 境外解析器走隧道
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

	// User Custom Bypass List (Force direct in ALL modes: both bypass_cn and global)
	var customDomains []string
	var customIPs []string
	for _, item := range bypassList {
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

	// If bypass_cn (smart split routing), bypass China domains and CIDRs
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

	// Final catch-all: all TCP/UDP goes to proxy
	rules = append(rules, map[string]interface{}{
		"type":        "field",
		"network":     "tcp,udp",
		"outboundTag": "proxy",
	})

	mainOut := cloneShallowMap(outbound.Config)
	outbounds := []map[string]interface{}{mainOut}
	if chainOutbound != nil {
		ss := map[string]interface{}{}
		if rawSS, ok := mainOut["streamSettings"].(map[string]interface{}); ok && rawSS != nil {
			ss = cloneShallowMap(rawSS)
		}
		sockopt := map[string]interface{}{}
		if rawSock, ok := ss["sockopt"].(map[string]interface{}); ok && rawSock != nil {
			sockopt = cloneShallowMap(rawSock)
		}
		sockopt["dialerProxy"] = "proxy-hop"
		ss["sockopt"] = sockopt
		mainOut["streamSettings"] = ss

		hopOut := cloneShallowMap(chainOutbound.Config)
		hopOut["tag"] = "proxy-hop"
		outbounds = append(outbounds, hopOut)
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
			"settings": map[string]interface{}{},
		},
		map[string]interface{}{
			"tag":      "block",
			"protocol": "blackhole",
			"settings": map[string]interface{}{},
		},
	)

	return map[string]interface{}{
		"log": map[string]interface{}{
			"loglevel": "warning",
		},
		// 内置 DNS 模块：按域名选择上游解析器。
		// 关键优化：queryStrategy 设为 UseIPv4。
		// 绝大多数透明代理环境下，境外站点若返回 IPv6（AAAA），因透明代理只接管 IPv4，
		// 手机/PC 客户端会优先直连境外 IPv6 并遭遇 GFW 黑洞阻断，导致整整 3~5 秒的 Happy Eyeballs 超时后才回退到 IPv4！
		// 设为 UseIPv4 屏蔽境外 AAAA 返回，客户端直接以 IPv4 发起连接，零回退等待，瞬间秒开！
		"dns": map[string]interface{}{
			"queryStrategy": "UseIPv4",
			"cacheTTL":      900,
			"servers":       dnsServers,
		},
		// 限制并发缓冲与空闲连接：缓冲区调至 64KB 兼顾高吞吐与 209MB 内存安全，长连接空闲保持 45 秒
		"policy": map[string]interface{}{
			"levels": map[string]interface{}{
				"0": map[string]interface{}{
					"handshake": 4,
					"connIdle":  45,
					"buffer":    64,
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
			// DNS 劫持入口。开隧道时 A/AAAA 查询由内置 DNS 模块按域名分流，其余查询类型
			// （nonIPQuery=skip）按下面的固定目标转发到境外解析器；关隧道时这里就是统一上游。
			{
				"tag":      "dns-in",
				"listen":   "0.0.0.0",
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
				"listen":   "127.0.0.1",
				"port":     proxySOCKSPort,
				"protocol": "socks",
				"settings": map[string]interface{}{
					"auth": "noauth",
					"udp":  true,
				},
			},
		},
		"outbounds": outbounds,
		// 关键性能与稳健性核心：使用 AsIs 策略。
		// 在透明代理中，客户端发出的每一个 TCP 连接本来就携带着真实的原始目的 IP。
		// 如果设为 IPIfNonMatch，只要嗅探出的域名不在狭窄的 chinaDomains 列表中，
		// Xray 就会强行中断该连接并去发起一次昂贵的异步反向 DNS 解析，导致国内大量网站首次打开卡顿数秒！
		// 改为 AsIs 后，嗅探出的域名先匹配域名规则，未命中的直接取当前连接本身的原始目标 IP 匹配 chinaCIDRs；
		// 属于国内 IP 的连接直接判定走 direct 直连，绝不发起任何多余反向 DNS 查询，实现零停顿秒开！
		"routing": map[string]interface{}{
			"domainStrategy": "AsIs",
			"rules":          rules,
		},
	}
}

// localPortOpen 探测本机回环端口是否有进程监听（Xray 入口就绪判定用）
func localPortOpen(port int) bool {
	conn, err := net.DialTimeout("tcp", fmt.Sprintf("127.0.0.1:%d", port), 200*time.Millisecond)
	if err != nil {
		return false
	}
	_ = conn.Close()
	return true
}

func (m *proxyManager) isRunning() bool {
	pidBytes, err := os.ReadFile(m.xrayPID)
	if err != nil {
		return false
	}
	pidStr := strings.TrimSpace(string(pidBytes))
	if pidStr == "" {
		return false
	}
	_, err = os.Stat(fmt.Sprintf("/proc/%s", pidStr))
	return err == nil
}

func (m *proxyManager) getMemoryRSS() int {
	pidBytes, err := os.ReadFile(m.xrayPID)
	if err != nil {
		return 0
	}
	pidStr := strings.TrimSpace(string(pidBytes))
	data, err := os.ReadFile(fmt.Sprintf("/proc/%s/status", pidStr))
	if err != nil {
		return 0
	}
	for _, line := range strings.Split(string(data), "\n") {
		if strings.HasPrefix(line, "VmRSS:") {
			fields := strings.Fields(line)
			if len(fields) >= 2 {
				kb, _ := strconv.Atoi(fields[1])
				return kb
			}
		}
	}
	return 0
}

func (m *proxyManager) applyLocked() error {
	if !m.state.Enabled {
		// Stop transparent proxy iptables first
		_ = exec.Command(m.iptables, "stop").Run()
		go trafficStats.refresh()
		// Stop proxy core
		_ = exec.Command("/sbin/start-stop-daemon", "-K", "-p", m.xrayPID, "-x", m.xrayBin).Run()
		_ = exec.Command("/sbin/start-stop-daemon", "-K", "-p", m.xrayPID, "-x", "/home/root/admin-auth/sing-box").Run()
		return nil
	}

	active := m.getActiveNodeLocked()
	if active == nil {
		_ = exec.Command(m.iptables, "stop").Run()
		go trafficStats.refresh()
		_ = exec.Command("/sbin/start-stop-daemon", "-K", "-p", m.xrayPID, "-x", m.xrayBin).Run()
		_ = exec.Command("/sbin/start-stop-daemon", "-K", "-p", m.xrayPID, "-x", "/home/root/admin-auth/sing-box").Run()
		return fmt.Errorf("未选择可用代理节点")
	}

	outbound, err := parseProxyLink(active.Link)
	if err != nil {
		return err
	}

	var chainOutbound *ParsedOutbound
	if m.state.ChainEnabled {
		if m.state.ChainNodeID == "" {
			return fmt.Errorf("已开启链式代理，但未选择前置中转节点")
		}
		if m.state.ChainNodeID == active.ID {
			return fmt.Errorf("前置中转节点不能与当前落地节点相同")
		}
		chainNode := m.findNodeByIDLocked(m.state.ChainNodeID)
		if chainNode == nil {
			return fmt.Errorf("前置中转节点不存在，请重新选择")
		}
		chainOutbound, err = parseProxyLink(chainNode.Link)
		if err != nil {
			return fmt.Errorf("前置中转节点配置无效: %v", err)
		}
	}

	m.state.NodeName = outbound.Name
	m.state.Protocol = outbound.Protocol
	m.state.Server = outbound.Server
	m.state.Port = outbound.Port

	// 排除名单总开关关闭时，名单保留但不参与路由（不生成强制直连规则）
	bypassListForConfig := m.state.BypassList
	if !m.bypassEnabled() {
		bypassListForConfig = nil
	}
	cfg := buildXrayConfigWithChain(outbound, chainOutbound, m.state.RoutingMode, bypassListForConfig, m.dnsTunnelEnabled())
	cfgBytes, err := json.MarshalIndent(cfg, "", "  ")
	if err != nil {
		return err
	}

	// DNS 劫持目标两种分流模式共用（国内中立 DNS 直连解析）。
	// global     → 向下游拒止 IPv6（杜绝"假全局"与真实 IP 泄露）
	// bypass_cn 保留 IPv6 原生直通。
	dnsPort := proxyDNSPort
	ipv6Reject := "0"
	if m.ipv6RejectEnabled() {
		ipv6Reject = "1"
	}
	// IPv6 拒止链里的 UDP 部分可单独关闭（放行 IPv6 QUIC 直连）
	ipv6UDPReject := "0"
	if ipv6Reject == "1" && m.ipv6UDPBlocked() {
		ipv6UDPReject = "1"
	}
	// QUIC 收口：拒止下游 UDP 443，迫使 QUIC 回退 TCP 落进代理
	quicReject := "0"
	if m.state.QuicBlock {
		quicReject = "1"
	}
	// UDP 全量拒止：拒止下游全部 UDP（WebRTC / 游戏 / QUIC 一并拦下）
	udpStrict := "0"
	if m.udpStrictEnabled() {
		udpStrict = "1"
	}

	// 本设备内核熵池常年吃紧（实测 entropy_avail 仅个位数），Xray 冷启动可能卡在 crypto/rand 达 60 秒。
	// 因此配置未变且进程健康时优先复用现有实例，只有配置真的变了才重启 Xray。
	reuse := false
	if oldCfg, rerr := os.ReadFile(m.configPath); rerr == nil && bytes.Equal(oldCfg, cfgBytes) {
		if m.isRunning() && localPortOpen(proxyTCPPort) && localPortOpen(dnsPort) {
			reuse = true
		}
	}

	if !reuse {
		if err := os.WriteFile(m.configPath, cfgBytes, 0644); err != nil {
			return fmt.Errorf("写入配置失败: %v", err)
		}

		// 关键防死机治理：坚决杜绝在旧实例存活时再跑重型测试！
		// 配置在代码内已由 Go 结构完成序列化，在 209MB 物理内存设备上，
		binPath := m.xrayBin

		// 任何多余的测试进程都会引起双实例并发驻留，极易引爆 Linux 内核 OOM-killer 或硬件看门狗复位。
		// 先杀旧实例彻底释放内存：
		_ = exec.Command("/sbin/start-stop-daemon", "-K", "-p", m.xrayPID, "-x", binPath).Run()
		time.Sleep(200 * time.Millisecond)

		// Start proxy core in background with start-stop-daemon and memory/CPU limits
		startCmd := exec.Command("/sbin/start-stop-daemon", "-S", "-b", "-m", "-p", m.xrayPID, "-x", binPath, "--", "run", "-c", m.configPath)
		startCmd.Env = append(os.Environ(),
			"GOGC=8",                 // 积极垃圾回收，压低 209MB 设备的 RSS 峰值
			"GOMEMLIMIT=16MiB",       // 软上限设为 16MiB，严控常驻物理内存远离 60MB 强杀线
			"GOMAXPROCS=1",           // 单核并发
			"GODEBUG=madvdontneed=1", // 关键：释放堆内存时强制向 Linux 内核立即归还物理页，避免 RSS 虚高停留
			"xray.ray.buffer.size=4", // 射线流控缓冲 4KB
			"XRAY_RAY_BUFFER_SIZE=4",
			"xray.buf.pool.size=32",
			"XRAY_BUF_POOL_SIZE=32",
		)
		if err := startCmd.Run(); err != nil {
			return fmt.Errorf("启动 Xray 进程失败: %v", err)
		}
	}

	// 等透明 TCP 入口与 DNS 上游端口全部就绪再下发规则，
	// 否则 DNS 劫持会把下游解析直接打到没人监听的端口上。
	ready := false
	// 最长等 30 秒（正常 200ms~1s 就绪，开机冷启动或高负载时可达 10~20s），避免并发 HTTP 挤爆系统
	for i := 0; i < 60; i++ {
		time.Sleep(500 * time.Millisecond)
		if localPortOpen(proxyTCPPort) && localPortOpen(dnsPort) {
			ready = true
			break
		}
	}
	if !ready {
		if !reuse {
			_ = exec.Command("/sbin/start-stop-daemon", "-K", "-p", m.xrayPID, "-x", m.xrayBin).Run()
		}
		return fmt.Errorf("Xray 启动后未在指定端口监听")
	}

	// Resolve server IP for iptables bypass (include chain hop server if enabled)
	serverIP := resolveServerIPs(outbound.Server)
	if chainOutbound != nil && chainOutbound.Server != "" {
		serverIP = mergeServerIPStrings(serverIP, resolveServerIPs(chainOutbound.Server))
	}

	// Apply iptables redirection（DNS 上游端口与 IPv6 策略按当前分流模式下发）
	if err := exec.Command(m.iptables, "start", serverIP, strconv.Itoa(dnsPort), ipv6Reject, ipv6UDPReject, quicReject, udpStrict).Run(); err != nil {
		_ = exec.Command(m.iptables, "stop").Run()
		_ = exec.Command("/sbin/start-stop-daemon", "-K", "-p", m.xrayPID, "-x", m.xrayBin).Run()
		return fmt.Errorf("启用透明代理 iptables 规则失败: %v", err)
	}
	m.lastBypassIPs = serverIP
	m.lastIPSync = time.Now()
	go trafficStats.refresh()
	if extrasManager != nil {
		go extrasManager.syncLED()
	}

	m.lastError = ""
	return nil
}

func resolveServerIPs(server string) string {
	server = strings.TrimSpace(server)
	if server == "" {
		return ""
	}
	if ip := net.ParseIP(server); ip != nil {
		if v4 := ip.To4(); v4 != nil {
			return v4.String()
		}
		// 纯 IPv6 地址不能传给 IPv4 iptables -d，否则会报 exit status 2
		return ""
	}
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	ips, err := (&net.Resolver{}).LookupIP(ctx, "ip4", server)
	if err != nil || len(ips) == 0 {
		// 断网或解析超时时绝不返回原域名字符串，防止 iptables 卡死或报 exit status 2
		return ""
	}
	seen := make(map[string]bool)
	var ipStrs []string
	for _, ip := range ips {
		if v4 := ip.To4(); v4 != nil {
			s := v4.String()
			if !seen[s] {
				seen[s] = true
				ipStrs = append(ipStrs, s)
			}
		}
	}
	if len(ipStrs) == 0 {
		return ""
	}
	return strings.Join(ipStrs, " ")
}

// iptablesArgsLocked 构造当前代理防火墙参数
func (m *proxyManager) iptablesArgsLocked(serverIP string) []string {
	ipv6Reject := "0"
	if m.ipv6RejectEnabled() {
		ipv6Reject = "1"
	}
	ipv6UDPReject := "0"
	if ipv6Reject == "1" && m.ipv6UDPBlocked() {
		ipv6UDPReject = "1"
	}
	quicReject := "0"
	if m.state.QuicBlock {
		quicReject = "1"
	}
	udpStrict := "0"
	if m.udpStrictEnabled() {
		udpStrict = "1"
	}
	return []string{"start", serverIP, strconv.Itoa(proxyDNSPort), ipv6Reject, ipv6UDPReject, quicReject, udpStrict}
}

func mergeServerIPStrings(lists ...string) string {
	seen := make(map[string]bool)
	var out []string
	for _, list := range lists {
		for _, tok := range strings.Fields(list) {
			if !seen[tok] {
				seen[tok] = true
				out = append(out, tok)
			}
		}
	}
	return strings.Join(out, " ")
}

// ensureIptablesLinked 在网卡重连事件后检查 AIR_PROXY 规则是否被系统网络服务覆盖，缺失则自愈补齐
func (m *proxyManager) ensureIptablesLinked() {
	m.mu.Lock()
	defer m.mu.Unlock()
	if !m.state.Enabled || m.getActiveNodeLocked() == nil || !m.isRunning() {
		return
	}
	if exec.Command("iptables", "-t", "nat", "-C", "PREROUTING", "-i", "tether", "-j", "AIR_PROXY").Run() == nil {
		return
	}
	server := m.state.Server
	if server == "" {
		if active := m.getActiveNodeLocked(); active != nil {
			server = active.Server
		}
	}
	if server == "" {
		return
	}
	serverIP := resolveServerIPs(server)
	if m.state.ChainEnabled && m.state.ChainNodeID != "" {
		if cn := m.findNodeByIDLocked(m.state.ChainNodeID); cn != nil && cn.Server != "" {
			serverIP = mergeServerIPStrings(serverIP, resolveServerIPs(cn.Server))
		}
	}
	args := m.iptablesArgsLocked(serverIP)
	if err := exec.Command(m.iptables, args...).Run(); err == nil {
		m.lastBypassIPs = serverIP
		m.lastIPSync = time.Now()
		log.Printf("[NetlinkBridge] Detected missing AIR_PROXY iptables rule, re-applied successfully")
	}
}

// syncBypassIPsIfNeeded 定期检查节点域名是否发生 IP 漂移，若变化则热刷新白名单并重载 Xray，避免旧 IP/旧连接失效
func (m *proxyManager) syncBypassIPsIfNeeded() {
	m.mu.RLock()
	enabled := m.state.Enabled
	server := m.state.Server
	chainEnabled := m.state.ChainEnabled
	chainNodeID := m.state.ChainNodeID
	lastIPs := m.lastBypassIPs
	lastSync := m.lastIPSync
	running := m.isRunning()
	m.mu.RUnlock()

	if !enabled || !running || server == "" || net.ParseIP(server) != nil {
		return
	}
	if time.Since(lastSync) < 60*time.Second {
		return
	}
	newIPs := resolveServerIPs(server)
	if chainEnabled && chainNodeID != "" {
		m.mu.RLock()
		cn := m.findNodeByIDLocked(chainNodeID)
		m.mu.RUnlock()
		if cn != nil && cn.Server != "" {
			newIPs = mergeServerIPStrings(newIPs, resolveServerIPs(cn.Server))
		}
	}

	m.mu.Lock()
	defer m.mu.Unlock()
	m.lastIPSync = time.Now()
	if !m.state.Enabled || !m.isRunning() || m.state.Server != server {
		return
	}
	if newIPs == "" || newIPs == server || newIPs == lastIPs || newIPs == m.lastBypassIPs {
		return
	}
	args := m.iptablesArgsLocked(newIPs)
	if err := exec.Command(m.iptables, args...).Run(); err == nil {
		log.Printf("[Proxy-DNS] 检测到节点域名 %s IP 漂移 (%s -> %s)，已刷新 AIR_PROXY 白名单并重载 Xray", server, m.lastBypassIPs, newIPs)
		m.lastBypassIPs = newIPs
		// 强制重启 Xray 清理旧连接/旧 DNS 缓存，确保立刻使用新 IP 建连
		_ = exec.Command("/sbin/start-stop-daemon", "-K", "-p", m.xrayPID, "-x", m.xrayBin).Run()
		time.Sleep(200 * time.Millisecond)
		_ = m.applyLocked()
	}
}

func resolvePreferredHost(server string) string {
	if net.ParseIP(server) != nil {
		return server
	}
	ips, err := net.LookupIP(server)
	if err != nil || len(ips) == 0 {
		return server
	}
	for _, ip := range ips {
		if v4 := ip.To4(); v4 != nil {
			return v4.String()
		}
	}
	return ips[0].String()
}

type nodePingResult struct {
	id      string
	node    ProxyNode
	latency int
	err     error
}

// batchTestLatency 预解析去重节点域名并以受控并发批量测速，防止同时向同一主机发起大量 SYN 触发限流或压垮本地 DNS
func (m *proxyManager) batchTestLatency(nodes []ProxyNode) []nodePingResult {
	resolvedHost := make(map[string]string)
	for _, n := range nodes {
		if n.Server == "" {
			continue
		}
		if _, ok := resolvedHost[n.Server]; !ok {
			resolvedHost[n.Server] = resolvePreferredHost(n.Server)
		}
	}

	globalSem := make(chan struct{}, 6)
	hostSems := make(map[string]chan struct{})
	for _, target := range resolvedHost {
		if _, ok := hostSems[target]; !ok {
			hostSems[target] = make(chan struct{}, 2)
		}
	}

	var wg sync.WaitGroup
	ch := make(chan nodePingResult, len(nodes))
	for _, n := range nodes {
		wg.Add(1)
		go func(node ProxyNode) {
			defer wg.Done()
			target := resolvedHost[node.Server]
			if target == "" {
				target = node.Server
			}
			if hSem := hostSems[target]; hSem != nil {
				hSem <- struct{}{}
				defer func() { <-hSem }()
			}
			globalSem <- struct{}{}
			defer func() { <-globalSem }()

			lat, err := m.testLatency(target, node.Port)
			ch <- nodePingResult{id: node.ID, node: node, latency: lat, err: err}
		}(n)
	}
	wg.Wait()
	close(ch)

	resList := make([]nodePingResult, 0, len(nodes))
	for r := range ch {
		resList = append(resList, r)
	}
	return resList
}

func isSubscriptionInfoNode(name string) bool {
	for _, kw := range []string{"剩余流量", "距离下次重置", "套餐到期", "永久官网", "过滤掉"} {
		if strings.Contains(name, kw) {
			return true
		}
	}
	return false
}

func (m *proxyManager) testLatency(server string, port int) (int, error) {
	if server == "" || port == 0 {
		return 0, fmt.Errorf("未配置代理节点")
	}

	addr := net.JoinHostPort(server, strconv.Itoa(port))
	start := time.Now()
	conn, err := net.DialTimeout("tcp", addr, 3*time.Second)
	if err != nil {
		return 0, fmt.Errorf("节点连接测试失败: %v", err)
	}
	conn.Close()
	return int(time.Since(start).Milliseconds()), nil
}

// checkAutoRecover 定期检查代理守护状态：若配置为开启但进程未在运行，自动尝试自愈拉起
func (m *proxyManager) checkAutoRecover() {
	m.mu.RLock()
	enabled := m.state.Enabled
	hasNode := m.getActiveNodeLocked() != nil
	running := m.isRunning()
	lastRecover := m.lastAutoRecover
	m.mu.RUnlock()

	if !enabled || !hasNode || running {
		return
	}
	if time.Since(lastRecover) < 25*time.Second {
		return
	}

	go func() {
		m.mu.Lock()
		defer m.mu.Unlock()
		if !m.state.Enabled || m.getActiveNodeLocked() == nil || m.isRunning() {
			return
		}
		if time.Since(m.lastAutoRecover) < 25*time.Second {
			return
		}
		m.lastAutoRecover = time.Now()
		log.Printf("[Proxy-Watchdog] 检测到代理已启用但未在运行，正在尝试自愈拉起...")
		if err := m.applyLocked(); err != nil {
			log.Printf("[Proxy-Watchdog] 代理自愈拉起失败: %v", err)
			m.lastError = err.Error()
			// 拉起失败后拉长冷却至 60s，避免在无网状态下高频抢占 m.mu 锁拖死后台
			m.lastAutoRecover = time.Now().Add(35 * time.Second)
		} else {
			log.Printf("[Proxy-Watchdog] 代理自愈拉起成功！")
			m.lastError = ""
		}
	}()
}

// Background network speed sampler loop
func (m *proxyManager) speedSamplerLoop() {
	ticker := time.NewTicker(2 * time.Second)
	defer ticker.Stop()

	tickCount := 0
	for range ticker.C {
		if systemManager == nil || !systemManager.shouldPauseAllPolling() {
			m.sampleSpeed()
		}
		tickCount++
		if tickCount >= 5 {
			tickCount = 0
			m.checkAutoRecover()
			go m.syncBypassIPsIfNeeded()
		}
	}
}

func (m *proxyManager) sampleSpeed() {
	now := time.Now()

	// 1. Read WAN bytes (/proc/net/dev for sipa_eth0)
	totalRx, totalTx := readNetDevWAN()

	// 2. Read proxy bytes (AIR_PROXY_STATS iptables)
	var proxyRx, proxyTx uint64
	m.mu.RLock()
	proxyEnabled := m.state.Enabled
	serverHost := m.state.Server
	m.mu.RUnlock()

	if proxyEnabled && m.isRunning() {
		proxyRx, proxyTx = readIptablesProxyBytes(m.iptables, serverHost)
	}

	m.mu.Lock()
	defer m.mu.Unlock()

	if m.lastSampleAt.IsZero() {
		m.lastSampleAt = now
		m.lastTotalRx = totalRx
		m.lastTotalTx = totalTx
		m.lastProxyRx = proxyRx
		m.lastProxyTx = proxyTx
		return
	}

	elapsed := now.Sub(m.lastSampleAt).Seconds()
	if elapsed <= 0.1 {
		return
	}

	var totalDownBps, totalUpBps uint64
	var deltaTotalRx, deltaTotalTx uint64
	if totalRx >= m.lastTotalRx {
		deltaTotalRx = totalRx - m.lastTotalRx
		totalDownBps = uint64(float64(deltaTotalRx) * 8.0 / elapsed)
	}
	if totalTx >= m.lastTotalTx {
		deltaTotalTx = totalTx - m.lastTotalTx
		totalUpBps = uint64(float64(deltaTotalTx) * 8.0 / elapsed)
	}

	var proxyDownBps, proxyUpBps uint64
	var deltaProxyRx, deltaProxyTx uint64
	if proxyRx >= m.lastProxyRx {
		deltaProxyRx = proxyRx - m.lastProxyRx
	}
	if proxyTx >= m.lastProxyTx {
		deltaProxyTx = proxyTx - m.lastProxyTx
	}

	// 关键物理熔断保护（Sanity Check & Jump Defense）：
	// 1. 代理流量承载于蜂窝物理 WAN 口之上，单次采样的代理增量绝不可能大幅超出 WAN 口物理吞吐！
	//    容忍 2MB 的本地环回或统计采样时间差。
	// 2. SZ50-Air 的物理带宽极限为 150Mbps（约 18MB/s），单次 2 秒采样增量绝对不会超过 100MB。
	// 若超出，说明发生进程重启未对齐、iptables 计数器突变或下溢，立即熔断丢弃该异常增量，仅对齐基准。
	maxAllowedRx := deltaTotalRx + 2*1024*1024
	maxAllowedTx := deltaTotalTx + 2*1024*1024
	const absoluteCap = 100 * 1024 * 1024 // 100MB

	if deltaProxyRx > maxAllowedRx || deltaProxyRx > absoluteCap {
		deltaProxyRx = 0
	}
	if deltaProxyTx > maxAllowedTx || deltaProxyTx > absoluteCap {
		deltaProxyTx = 0
	}

	if deltaProxyRx > 0 {
		proxyDownBps = uint64(float64(deltaProxyRx) * 8.0 / elapsed)
	}
	if deltaProxyTx > 0 {
		proxyUpBps = uint64(float64(deltaProxyTx) * 8.0 / elapsed)
	}
	if deltaProxyRx > 0 || deltaProxyTx > 0 {
		m.recordProxyTrafficDeltaLocked(deltaProxyRx, deltaProxyTx)
	}

	// Calculate direct non-proxy bytes
	var directDownBps, directUpBps uint64
	if totalDownBps > proxyDownBps {
		directDownBps = totalDownBps - proxyDownBps
	}
	if totalUpBps > proxyUpBps {
		directUpBps = totalUpBps - proxyUpBps
	}

	m.lastSampleAt = now
	m.lastTotalRx = totalRx
	m.lastTotalTx = totalTx
	m.lastProxyRx = proxyRx
	m.lastProxyTx = proxyTx

	point := NetworkSpeedPoint{
		At:            now,
		TotalDownBps:  totalDownBps,
		TotalUpBps:    totalUpBps,
		ProxyDownBps:  proxyDownBps,
		ProxyUpBps:    proxyUpBps,
		DirectDownBps: directDownBps,
		DirectUpBps:   directUpBps,
	}

	if len(m.speedSamples) >= 30 {
		m.speedSamples = append(m.speedSamples[1:], point)
	} else {
		m.speedSamples = append(m.speedSamples, point)
	}
}

func readNetDevWAN() (rx uint64, tx uint64) {
	data, err := os.ReadFile("/proc/net/dev")
	if err != nil {
		return 0, 0
	}
	for _, target := range []string{"sipa_eth0:", "seth_lte0:", "usb0:", "eth0:"} {
		for _, line := range strings.Split(string(data), "\n") {
			line = strings.TrimSpace(line)
			if strings.HasPrefix(line, target) {
				fields := strings.Fields(line[len(target):])
				if len(fields) >= 9 {
					r, _ := strconv.ParseUint(fields[0], 10, 64)
					t, _ := strconv.ParseUint(fields[8], 10, 64)
					if r > 0 || t > 0 {
						return r, t
					}
				}
			}
		}
	}
	return 0, 0
}

func (m *proxyManager) getRealProxyBytes() (rx uint64, tx uint64) {
	m.mu.RLock()
	serverHost := m.state.Server
	enabled := m.state.Enabled
	iptables := m.iptables
	m.mu.RUnlock()
	if !enabled || !m.isRunning() {
		return 0, 0
	}
	return readIptablesProxyBytes(iptables, serverHost)
}

func readIptablesProxyBytes(iptablesPath string, serverHost string) (rx uint64, tx uint64) {
	ctx, cancel := context.WithTimeout(context.Background(), 1*time.Second)
	defer cancel()
	out, err := exec.CommandContext(ctx, "iptables", "-t", "filter", "-L", "AIR_PROXY_STATS", "-v", "-n", "-x").Output()
	if err != nil {
		return 0, 0
	}
	lines := strings.Split(string(out), "\n")
	var ipRx, ipTx uint64
	var foundIPRule bool
	var portRx, portTx uint64

	// 准备针对代理节点 IP 的匹配目标
	matchTargets := make(map[string]bool)
	if serverHost != "" {
		matchTargets[serverHost] = true
		if ip := net.ParseIP(serverHost); ip != nil {
			matchTargets[ip.String()] = true
		} else {
			// serverHost 是域名时，解析出对应的 IPv4 地址加入匹配
			if ips, err := net.LookupIP(serverHost); err == nil {
				for _, ip := range ips {
					if ip.To4() != nil {
						matchTargets[ip.String()] = true
					}
				}
			}
		}
	}

	var anyExternalIPRx, anyExternalIPTx uint64
	var foundAnyExternalIP bool

	for _, l := range lines {
		l = strings.TrimSpace(l)
		fields := strings.Fields(l)
		if len(fields) < 9 {
			continue
		}
		bytesVal, err := strconv.ParseUint(fields[1], 10, 64)
		if err != nil {
			continue
		}

		target := fields[2]
		src := fields[7]
		dst := fields[8]

		// 核心判定：识别针对外部具体代理节点 IP 的 ACCEPT 规则（过滤掉通配 0.0.0.0/0 与端口规则）
		if target == "ACCEPT" && !strings.Contains(l, "12345") {
			// 1. 如果能精确匹配 matchTargets (serverHost 或其解析 IP)
			if len(matchTargets) > 0 {
				if matchTargets[src] {
					ipRx += bytesVal
					foundIPRule = true
				}
				if matchTargets[dst] {
					ipTx += bytesVal
					foundIPRule = true
				}
			}

			// 2. 兜底记录：任何明确的非 0.0.0.0/0 和非 127.0.0.1 的外部节点 IP 流量
			if src != "0.0.0.0/0" && src != "127.0.0.1" && src != "" {
				anyExternalIPRx += bytesVal
				foundAnyExternalIP = true
			}
			if dst != "0.0.0.0/0" && dst != "127.0.0.1" && dst != "" {
				anyExternalIPTx += bytesVal
				foundAnyExternalIP = true
			}
		}

		if strings.Contains(l, "spt:12345") {
			portRx = bytesVal
		} else if strings.Contains(l, "dpt:12345") {
			portTx = bytesVal
		}
	}

	// 优先返回精准匹配的节点专属流量；若域名暂未解析出 IP 但链中存在具体节点 IP 规则，也严格返回节点 IP 流量
	// 严禁在有节点外部 IP 规则时 fallback 到 12345 端口把国内分流直连（如 B站/百度）错算成代理流量！
	if foundIPRule {
		return ipRx, ipTx
	}
	if foundAnyExternalIP {
		return anyExternalIPRx, anyExternalIPTx
	}
	return portRx, portTx
}

func (m *proxyManager) ServeDailyVnstat(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")

	if r.Method == http.MethodDelete {
		m.mu.Lock()
		m.dailyProxyRecords = []ProxyDayRecord{}
		m.saveDailyRecordsLocked()

		// 记录当前底层网卡计数值为基准零点，实现真正清空直连流量统计
		wanCurRx, wanCurTx := readNetDevWAN()
		m.cellularBaseDate = time.Now().Format("2006-01-02")
		m.cellularBaseRx = wanCurRx
		m.cellularBaseTx = wanCurTx
		m.saveCellularBaseLocked()
		m.mu.Unlock()

		// 重置 vnstat 数据库，停止 vnstatd 并删除数据文件
		_ = exec.Command("pkill", "vnstatd").Run()
		_ = os.Remove("/var/lib/vnstat/vnstat.db")
		_ = os.Remove("/var/lib/vnstat/sipa_eth0")
		// 重新拉起 vnstatd 初始化空白库
		go func() {
			time.Sleep(500 * time.Millisecond)
			_ = exec.Command("/webui/vnstatd", "-d").Run()
		}()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{"ok": true, "message": "全机与直连流量统计已清空"})
		return
	}

	days := make([]map[string]interface{}, 0)
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()

	cmd := exec.CommandContext(ctx, "/webui/vnstat", "-i", "sipa_eth0", "--json", "d", "30")
	out, err := cmd.Output()
	if err == nil {
		var raw map[string]interface{}
		if json.Unmarshal(out, &raw) == nil {
			if ifaces, ok := raw["interfaces"].([]interface{}); ok && len(ifaces) > 0 {
				if iface, ok := ifaces[0].(map[string]interface{}); ok {
					if traffic, ok := iface["traffic"].(map[string]interface{}); ok {
						if dayList, ok := traffic["day"].([]interface{}); ok {
							for _, d := range dayList {
								if dMap, ok := d.(map[string]interface{}); ok {
									dateMap, _ := dMap["date"].(map[string]interface{})
									year, _ := dateMap["year"].(float64)
									month, _ := dateMap["month"].(float64)
									day, _ := dateMap["day"].(float64)
									rx, _ := dMap["rx"].(float64)
									tx, _ := dMap["tx"].(float64)
									dateStr := fmt.Sprintf("%04d-%02d-%02d", int(year), int(month), int(day))
									days = append(days, map[string]interface{}{
										"date":        dateStr,
										"rx_bytes":    uint64(rx),
										"tx_bytes":    uint64(tx),
										"total_bytes": uint64(rx + tx),
									})
								}
							}
						}
					}
				}
			}
		}
	}

	// 若带 -i sipa_eth0 没拿到数据，尝试不带 -i 参数读取默认数据库
	if len(days) == 0 {
		cmdFallback := exec.CommandContext(ctx, "/webui/vnstat", "--json", "d", "30")
		if outFallback, errFallback := cmdFallback.Output(); errFallback == nil {
			var rawFallback map[string]interface{}
			if json.Unmarshal(outFallback, &rawFallback) == nil {
				if ifaces, ok := rawFallback["interfaces"].([]interface{}); ok && len(ifaces) > 0 {
					if iface, ok := ifaces[0].(map[string]interface{}); ok {
						if traffic, ok := iface["traffic"].(map[string]interface{}); ok {
							if dayList, ok := traffic["day"].([]interface{}); ok {
								for _, d := range dayList {
									if dMap, ok := d.(map[string]interface{}); ok {
										dateMap, _ := dMap["date"].(map[string]interface{})
										year, _ := dateMap["year"].(float64)
										month, _ := dateMap["month"].(float64)
										day, _ := dateMap["day"].(float64)
										rx, _ := dMap["rx"].(float64)
										tx, _ := dMap["tx"].(float64)
										dateStr := fmt.Sprintf("%04d-%02d-%02d", int(year), int(month), int(day))
										days = append(days, map[string]interface{}{
											"date":        dateStr,
											"rx_bytes":    uint64(rx),
											"tx_bytes":    uint64(tx),
											"total_bytes": uint64(rx + tx),
										})
									}
								}
							}
						}
					}
				}
			}
		}
	}

	todayStr := time.Now().Format("2006-01-02")
	monthPrefix := time.Now().Format("2006-01")

	// 底层网卡硬件流量兜底：减去基准偏移量（用户点清空统计时设定的当前值）
	wanRx, wanTx := readNetDevWAN()
	m.mu.RLock()
	baseDate := m.cellularBaseDate
	baseRx := m.cellularBaseRx
	baseTx := m.cellularBaseTx
	m.mu.RUnlock()

	effWanRx, effWanTx := wanRx, wanTx
	if baseDate == todayStr {
		if effWanRx >= baseRx {
			effWanRx -= baseRx
		} else {
			effWanRx = 0
		}
		if effWanTx >= baseTx {
			effWanTx -= baseTx
		} else {
			effWanTx = 0
		}
	}

	foundTodayInDays := false
	for _, d := range days {
		if dDate, _ := d["date"].(string); dDate == todayStr {
			foundTodayInDays = true
			if baseDate == todayStr {
				// 用户今日清空过统计，直接以扣除基准偏移量后的实时值作为今日蜂窝量
				d["rx_bytes"] = effWanRx
				d["tx_bytes"] = effWanTx
				d["total_bytes"] = effWanRx + effWanTx
			} else if tot, _ := d["total_bytes"].(uint64); tot == 0 && (effWanRx > 0 || effWanTx > 0) {
				d["rx_bytes"] = effWanRx
				d["tx_bytes"] = effWanTx
				d["total_bytes"] = effWanRx + effWanTx
			}
			break
		}
	}
	if !foundTodayInDays {
		days = append(days, map[string]interface{}{
			"date":        todayStr,
			"rx_bytes":    effWanRx,
			"tx_bytes":    effWanTx,
			"total_bytes": effWanRx + effWanTx,
		})
	}

	m.mu.RLock()
	proxyDays := make([]ProxyDayRecord, len(m.dailyProxyRecords))
	copy(proxyDays, m.dailyProxyRecords)
	m.mu.RUnlock()

	var proxyToday ProxyDayRecord
	proxyToday.Date = todayStr
	var proxyMonth ProxyDayRecord
	proxyMonth.Date = monthPrefix

	for _, d := range proxyDays {
		if d.Date == todayStr {
			proxyToday.RxBytes = d.RxBytes
			proxyToday.TxBytes = d.TxBytes
			proxyToday.TotalBytes = d.TotalBytes
		}
		if strings.HasPrefix(d.Date, monthPrefix) {
			proxyMonth.RxBytes += d.RxBytes
			proxyMonth.TxBytes += d.TxBytes
			proxyMonth.TotalBytes += d.TotalBytes
		}
	}

	// 在服务端直接计算今日与当月的蜂窝和直连总数，解决前端 UTC 时区跨天错位及空数据问题
	var cTodayRx, cTodayTx, cTodayTotal uint64
	var cMonthRx, cMonthTx, cMonthTotal uint64
	for _, d := range days {
		dDate, _ := d["date"].(string)
		rx, _ := d["rx_bytes"].(uint64)
		tx, _ := d["tx_bytes"].(uint64)
		tot, _ := d["total_bytes"].(uint64)

		if dDate == todayStr {
			cTodayRx = rx
			cTodayTx = tx
			cTodayTotal = tot
		}
		if strings.HasPrefix(dDate, monthPrefix) {
			cMonthRx += rx
			cMonthTx += tx
			cMonthTotal += tot
		}
	}

	// 物理合理性防护：代理流量严禁反超全机蜂窝总物理流量
	if cTodayTotal > 0 && proxyToday.TotalBytes > cTodayTotal {
		if proxyToday.RxBytes > cTodayRx {
			proxyToday.RxBytes = cTodayRx
		}
		if proxyToday.TxBytes > cTodayTx {
			proxyToday.TxBytes = cTodayTx
		}
		proxyToday.TotalBytes = proxyToday.RxBytes + proxyToday.TxBytes
	}
	if cMonthTotal > 0 && proxyMonth.TotalBytes > cMonthTotal {
		if proxyMonth.RxBytes > cMonthRx {
			proxyMonth.RxBytes = cMonthRx
		}
		if proxyMonth.TxBytes > cMonthTx {
			proxyMonth.TxBytes = cMonthTx
		}
		proxyMonth.TotalBytes = proxyMonth.RxBytes + proxyMonth.TxBytes
	}

	var dTodayRx, dTodayTx, dTodayTotal uint64
	if cTodayRx > proxyToday.RxBytes {
		dTodayRx = cTodayRx - proxyToday.RxBytes
	}
	if cTodayTx > proxyToday.TxBytes {
		dTodayTx = cTodayTx - proxyToday.TxBytes
	}

	cliDirectDown, cliDirectUp, _, _ := trafficStats.getClientDirectTotals()
	if dTodayTx == 0 && cliDirectUp > 0 {
		dTodayTx = cliDirectUp
	}
	if dTodayRx == 0 && cliDirectDown > 0 {
		dTodayRx = cliDirectDown
	}
	dTodayTotal = dTodayRx + dTodayTx

	var dMonthRx, dMonthTx, dMonthTotal uint64
	if cMonthRx > proxyMonth.RxBytes {
		dMonthRx = cMonthRx - proxyMonth.RxBytes
	}
	if cMonthTx > proxyMonth.TxBytes {
		dMonthTx = cMonthTx - proxyMonth.TxBytes
	}
	if dMonthTx == 0 && cliDirectUp > 0 {
		dMonthTx = cliDirectUp
	}
	if dMonthRx == 0 && cliDirectDown > 0 {
		dMonthRx = cliDirectDown
	}
	dMonthTotal = dMonthRx + dMonthTx

	_ = json.NewEncoder(w).Encode(map[string]interface{}{
		"ok":          true,
		"days":        days,
		"proxy_days":  proxyDays,
		"proxy_today": proxyToday,
		"proxy_month": proxyMonth,
		"cellular_today": map[string]interface{}{
			"rx_bytes":    cTodayRx,
			"tx_bytes":    cTodayTx,
			"total_bytes": cTodayTotal,
		},
		"cellular_month": map[string]interface{}{
			"rx_bytes":    cMonthRx,
			"tx_bytes":    cMonthTx,
			"total_bytes": cMonthTotal,
		},
		"direct_today": map[string]interface{}{
			"rx_bytes":    dTodayRx,
			"tx_bytes":    dTodayTx,
			"total_bytes": dTodayTotal,
		},
		"direct_month": map[string]interface{}{
			"rx_bytes":    dMonthRx,
			"tx_bytes":    dMonthTx,
			"total_bytes": dMonthTotal,
		},
	})
}

func writeProxyJSONError(w http.ResponseWriter, status int, msg string) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(map[string]interface{}{
		"ok":    false,
		"error": msg,
	})
}

func (m *proxyManager) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	path := r.URL.Path

	// Route network speed API
	if path == "/air-api/network/speed" || path == "/air-api/proxy/speed" {
		if r.Method != "GET" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		m.mu.RLock()
		running := m.isRunning()
		enabled := m.state.Enabled && running
		samplesCopy := make([]NetworkSpeedPoint, len(m.speedSamples))
		copy(samplesCopy, m.speedSamples)
		m.mu.RUnlock()

		var last NetworkSpeedPoint
		if len(samplesCopy) > 0 {
			last = samplesCopy[len(samplesCopy)-1]
		}
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":            true,
			"proxy_enabled": enabled,
			"samples":       samplesCopy,
			"last":          last,
		})
		return
	}

	subpath := strings.TrimPrefix(path, "/air-api/proxy")

	switch subpath {
	case "/auto-best/toggle":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			Enabled bool `json:"enabled"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeProxyJSONError(w, 400, "Invalid JSON")
			return
		}
		m.mu.Lock()
		en := req.Enabled
		m.state.AutoSelectBest = &en
		_ = m.saveState()
		m.mu.Unlock()
		_ = json.NewEncoder(w).Encode(map[string]interface{}{"ok": true, "auto_select_best": en})
		return
	case "", "/":
		if r.Method != "GET" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		m.mu.RLock()
		running := m.isRunning()
		rss := 0
		if running {
			rss = m.getMemoryRSS()
		}
		active := m.getActiveNodeLocked()
		mode := m.state.RoutingMode
		if mode == "" {
			mode = "bypass_cn"
		}
		bypassList := m.state.BypassList
		if bypassList == nil {
			bypassList = []string{}
		}
		subUpdated := ""
		if !m.state.SubUpdatedAt.IsZero() {
			subUpdated = m.state.SubUpdatedAt.Format(time.RFC3339)
		}
		subsCopy := make([]ProxySubscription, len(m.state.Subscriptions))
		copy(subsCopy, m.state.Subscriptions)
		for i := range subsCopy {
			cnt := 0
			for _, n := range m.state.Nodes {
				if n.Source == "subscription" && (n.SubID == subsCopy[i].ID || (n.SubID == "" && n.SubURL == subsCopy[i].URL)) {
					cnt++
				}
			}
			subsCopy[i].NodeCount = cnt
		}

		chainNodeName := ""
		if m.state.ChainNodeID != "" {
			if cn := m.findNodeByIDLocked(m.state.ChainNodeID); cn != nil {
				chainNodeName = cn.Name
			}
		}

		status := proxyStatus{
			Enabled:       m.state.Enabled,
			Running:       running,
			RoutingMode:   mode,
			ActiveNodeID:  m.state.ActiveNodeID,
			Nodes:         m.state.Nodes,
			BypassList:    bypassList,
			BypassEnabled: m.bypassEnabled(),
			Subscriptions: subsCopy,
			SubURL:        m.state.SubURL,
			SubUpdatedAt:  subUpdated,
			AutoSelectBest: m.autoSelectBestEnabled(),
			NodeName:      m.state.NodeName,
			Protocol:      m.state.Protocol,
			Server:        m.state.Server,
			Port:          m.state.Port,
			NodeLink:      m.state.NodeLink,
			MemoryRSSKB:   rss,
			QuicBlock:     m.state.QuicBlock,
			IPv6UDPBlock:  m.ipv6UDPBlocked(),
			UDPStrict:     m.udpStrictEnabled(),
			DnsTunnel:     m.dnsTunnelEnabled(),
			IPv6Reject:    m.ipv6RejectEnabled(),
			ChainEnabled:  m.state.ChainEnabled,
			ChainNodeID:   m.state.ChainNodeID,
			ChainNodeName: chainNodeName,
			LastError:     m.lastError,
			UpdatedAt:     m.state.UpdatedAt.Format(time.RFC3339),
		}
		if active != nil {
			status.LatencyMS = active.LatencyMS
		}
		m.mu.RUnlock()
		_ = json.NewEncoder(w).Encode(status)

	case "/toggle":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			Enabled bool `json:"enabled"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeProxyJSONError(w, 400, fmt.Sprintf("无效的请求参数: %v", err))
			return
		}

		m.mu.Lock()
		m.state.Enabled = req.Enabled
		var err error
		if err = m.applyLocked(); err != nil {
			m.lastError = err.Error()
		} else {
			m.lastError = ""
		}
		_ = m.saveState()
		m.mu.Unlock()

		if err != nil {
			writeProxyJSONError(w, 500, fmt.Sprintf("操作失败: %v", err))
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]interface{}{"ok": true, "enabled": req.Enabled})

	case "/udp":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			QuicBlock    *bool           `json:"quic_block"`
			IPv6Reject   json.RawMessage `json:"ipv6_reject"` // 布尔值 = 显式设置；null = 清除显式设置，回到默认（拒止）
			IPv6UDPBlock *bool           `json:"ipv6_udp_block"`
			UDPStrict    *bool           `json:"udp_strict"`
			DnsTunnel    *bool           `json:"dns_tunnel"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeProxyJSONError(w, 400, "无效的请求参数")
			return
		}
		if req.QuicBlock == nil && len(req.IPv6Reject) == 0 && req.IPv6UDPBlock == nil && req.UDPStrict == nil && req.DnsTunnel == nil {
			writeProxyJSONError(w, 400, "缺少参数")
			return
		}

		m.mu.Lock()
		if req.QuicBlock != nil {
			m.state.QuicBlock = *req.QuicBlock
		}
		if len(req.IPv6Reject) > 0 {
			if string(req.IPv6Reject) == "null" {
				m.state.IPv6Reject = nil // 清除显式设置，回到默认（拒止）
			} else {
				var v bool
				if uerr := json.Unmarshal(req.IPv6Reject, &v); uerr != nil {
					m.mu.Unlock()
					writeProxyJSONError(w, 400, "ipv6_reject 需为布尔值或 null")
					return
				}
				m.state.IPv6Reject = &v
			}
		}
		if req.IPv6UDPBlock != nil {
			v := *req.IPv6UDPBlock
			m.state.IPv6UDPBlock = &v
		}
		if req.UDPStrict != nil {
			v := *req.UDPStrict
			m.state.UDPStrict = &v
		}
		if req.DnsTunnel != nil {
			v := *req.DnsTunnel
			m.state.DnsTunnel = &v
		}

		// UDP 全量拒止依赖 QUIC 收口：后者关闭时它失去前提，自动跟随关闭。
		if m.udpStrictEnabled() && !m.state.QuicBlock {
			off := false
			m.state.UDPStrict = &off
		}
		var err error
		if m.state.Enabled {
			if err = m.applyLocked(); err != nil {
				m.lastError = err.Error()
			} else {
				m.lastError = ""
			}
		}
		_ = m.saveState()
		m.mu.Unlock()

		if err != nil {
			writeProxyJSONError(w, 500, fmt.Sprintf("更新 UDP 策略失败: %v", err))
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":             true,
			"quic_block":     m.state.QuicBlock,
			"ipv6_reject":    m.ipv6RejectEnabled(),
			"ipv6_udp_block": m.ipv6UDPBlocked(),
			"udp_strict":     m.udpStrictEnabled(),
			"dns_tunnel":     m.dnsTunnelEnabled(),
		})

	case "/mode":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			Mode string `json:"mode"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil || (req.Mode != "bypass_cn" && req.Mode != "global") {
			writeProxyJSONError(w, 400, "无效的分流模式，支持 bypass_cn 或 global")
			return
		}

		m.mu.Lock()
		m.state.RoutingMode = req.Mode
		var err error
		if m.state.Enabled {
			if err = m.applyLocked(); err != nil {
				m.lastError = err.Error()
			} else {
				m.lastError = ""
			}
		}
		_ = m.saveState()
		m.mu.Unlock()

		if err != nil {
			writeProxyJSONError(w, 500, fmt.Sprintf("切换分流模式失败: %v", err))
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]interface{}{"ok": true, "mode": req.Mode})

	case "/chain":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			Enabled bool   `json:"enabled"`
			NodeID  string `json:"node_id"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeProxyJSONError(w, 400, "无效的请求参数")
			return
		}

		m.mu.Lock()
		chainNodeName := ""
		if req.Enabled {
			if req.NodeID == "" {
				m.mu.Unlock()
				writeProxyJSONError(w, 400, "请选择前置中转节点")
				return
			}
			active := m.getActiveNodeLocked()
			if active != nil && req.NodeID == active.ID {
				m.mu.Unlock()
				writeProxyJSONError(w, 400, "前置中转节点不能与当前落地节点相同")
				return
			}
			cn := m.findNodeByIDLocked(req.NodeID)
			if cn == nil {
				m.mu.Unlock()
				writeProxyJSONError(w, 400, "指定的前置中转节点不存在")
				return
			}
			if _, err := parseProxyLink(cn.Link); err != nil {
				m.mu.Unlock()
				writeProxyJSONError(w, 400, fmt.Sprintf("前置中转节点配置无效: %v", err))
				return
			}
			chainNodeName = cn.Name
			m.state.ChainNodeID = req.NodeID
		} else if req.NodeID != "" {
			m.state.ChainNodeID = req.NodeID
		}
		m.state.ChainEnabled = req.Enabled

		var err error
		if m.state.Enabled {
			if err = m.applyLocked(); err != nil {
				m.lastError = err.Error()
			} else {
				m.lastError = ""
			}
		}
		_ = m.saveState()
		m.mu.Unlock()

		if err != nil {
			writeProxyJSONError(w, 500, fmt.Sprintf("更新链式代理失败: %v", err))
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":              true,
			"chain_enabled":   req.Enabled,
			"chain_node_id":   m.state.ChainNodeID,
			"chain_node_name": chainNodeName,
		})

	case "/node":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			Link   string `json:"link"`
			SubURL string `json:"sub_url"`
			Text   string `json:"text"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeProxyJSONError(w, 400, "无效的请求体")
			return
		}

		var newNodes []ProxyNode
		var err error
		isSub := req.SubURL != ""

		if isSub {
			newNodes, err = fetchSubscription(req.SubURL)
			if err != nil {
				writeProxyJSONError(w, 400, fmt.Sprintf("%v", err))
				return
			}
			for i := range newNodes {
				newNodes[i].Source = "subscription"
				newNodes[i].SubURL = req.SubURL
			}
		} else {
			rawContent := req.Link
			if rawContent == "" {
				rawContent = req.Text
			}
			if strings.TrimSpace(rawContent) == "" {
				writeProxyJSONError(w, 400, "缺少节点链接或内容")
				return
			}
			newNodes, err = parseSubscriptionText(rawContent)
			if err != nil {
				writeProxyJSONError(w, 400, fmt.Sprintf("%v", err))
				return
			}
			for i := range newNodes {
				newNodes[i].Source = "custom"
				newNodes[i].SubURL = ""
			}
		}

		m.mu.Lock()
		addedCount := 0
		if isSub {
			cleanSubURL := strings.TrimSpace(req.SubURL)
			subIdx := -1
			for i, s := range m.state.Subscriptions {
				if strings.EqualFold(strings.TrimRight(s.URL, "/"), strings.TrimRight(cleanSubURL, "/")) {
					subIdx = i
					break
				}
			}

			var targetSubID string
			if subIdx >= 0 {
				targetSubID = m.state.Subscriptions[subIdx].ID
				m.state.Subscriptions[subIdx].UpdatedAt = time.Now()
			} else {
				targetSubID = nextSubIDLocked(m.state.Subscriptions)
				subName := deriveSubscriptionName(cleanSubURL, len(m.state.Subscriptions)+1)
				newSub := ProxySubscription{
					ID:        targetSubID,
					Name:      subName,
					URL:       cleanSubURL,
					UpdatedAt: time.Now(),
					NodeCount: len(newNodes),
				}
				m.state.Subscriptions = append(m.state.Subscriptions, newSub)
			}

			for i := range newNodes {
				newNodes[i].Source = "subscription"
				newNodes[i].SubID = targetSubID
				newNodes[i].SubURL = cleanSubURL
				newNodes[i].ID = fmt.Sprintf("%s-node-%d-%03d", targetSubID, time.Now().UnixNano()%100000000, i+1)
			}

			// 保留除该订阅外的所有节点（其它订阅 + 自定义节点全部并列保留）
			retainedNodes := make([]ProxyNode, 0)
			for _, n := range m.state.Nodes {
				if n.Source != "subscription" || (n.SubID != targetSubID && (n.SubID != "" || n.SubURL != cleanSubURL)) {
					retainedNodes = append(retainedNodes, n)
				}
			}

			oldActiveID := m.state.ActiveNodeID
			var oldActiveNode *ProxyNode
			for _, n := range m.state.Nodes {
				if n.ID == oldActiveID {
					oldActiveNode = &n
					break
				}
			}

			m.state.Nodes = append(retainedNodes, newNodes...)
			m.state.SubURL = cleanSubURL
			m.state.SubUpdatedAt = time.Now()
			addedCount = len(newNodes)

			// 尽量继承先前选中的活动节点
			foundActive := false
			if oldActiveNode != nil {
				for _, n := range m.state.Nodes {
					if n.ID == oldActiveID || (n.Link != "" && n.Link == oldActiveNode.Link) || (n.Server == oldActiveNode.Server && n.Port == oldActiveNode.Port) {
						m.state.ActiveNodeID = n.ID
						foundActive = true
						break
					}
				}
			}
			if !foundActive {
				if len(m.state.Nodes) > 0 {
					m.state.ActiveNodeID = m.state.Nodes[0].ID
				} else {
					m.state.ActiveNodeID = ""
				}
			}
		} else {
			// 单节点/批量自定义导入：追加并去重
			existingLinks := make(map[string]bool)
			for _, n := range m.state.Nodes {
				existingLinks[n.Link] = true
			}
			for _, n := range newNodes {
				if !existingLinks[n.Link] {
					m.state.Nodes = append(m.state.Nodes, n)
					existingLinks[n.Link] = true
					addedCount++
				}
			}
			if m.state.ActiveNodeID == "" && len(m.state.Nodes) > 0 {
				m.state.ActiveNodeID = m.state.Nodes[0].ID
			}
		}

		m.syncActiveNodeFieldsLocked()

		if m.state.Enabled {
			if err = m.applyLocked(); err != nil {
				m.lastError = err.Error()
			} else {
				m.lastError = ""
			}
		}
		_ = m.saveState()
		active := m.getActiveNodeLocked()
		nodesCopy := make([]ProxyNode, len(m.state.Nodes))
		copy(nodesCopy, m.state.Nodes)
		m.mu.Unlock()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":          true,
			"added_count": addedCount,
			"total_nodes": len(nodesCopy),
			"active_id":   m.state.ActiveNodeID,
			"active_node": active,
		})

	case "/node/select":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			ID string `json:"id"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil || req.ID == "" {
			writeProxyJSONError(w, 400, "缺少节点 ID")
			return
		}

		m.mu.Lock()
		found := false
		for _, n := range m.state.Nodes {
			if n.ID == req.ID {
				found = true
				break
			}
		}
		if !found {
			m.mu.Unlock()
			writeProxyJSONError(w, 404, "未找到指定节点")
			return
		}

		m.state.ActiveNodeID = req.ID
		m.syncActiveNodeFieldsLocked()

		var err error
		if m.state.Enabled {
			if err = m.applyLocked(); err != nil {
				m.lastError = err.Error()
			} else {
				m.lastError = ""
			}
		}
		_ = m.saveState()
		active := m.getActiveNodeLocked()
		m.mu.Unlock()

		if err != nil {
			writeProxyJSONError(w, 500, fmt.Sprintf("应用节点失败: %v", err))
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":          true,
			"active_id":   req.ID,
			"active_node": active,
		})

	case "/node/delete":
		if r.Method != "POST" && r.Method != "DELETE" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			ID string `json:"id"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil || req.ID == "" {
			writeProxyJSONError(w, 400, "缺少节点 ID")
			return
		}

		m.mu.Lock()
		newNodes := make([]ProxyNode, 0, len(m.state.Nodes))
		for _, n := range m.state.Nodes {
			if n.ID != req.ID {
				newNodes = append(newNodes, n)
			}
		}
		m.state.Nodes = newNodes
		wasActive := m.state.ActiveNodeID == req.ID
		if wasActive {
			if len(m.state.Nodes) > 0 {
				m.state.ActiveNodeID = m.state.Nodes[0].ID
			} else {
				m.state.ActiveNodeID = ""
			}
		}
		m.syncActiveNodeFieldsLocked()

		var err error
		if wasActive && m.state.Enabled {
			if err = m.applyLocked(); err != nil {
				m.lastError = err.Error()
			} else {
				m.lastError = ""
			}
		}
		_ = m.saveState()
		m.mu.Unlock()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":          true,
			"total_nodes": len(newNodes),
			"active_id":   m.state.ActiveNodeID,
		})

	case "/node/rename":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			ID   string `json:"id"`
			Name string `json:"name"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil || req.ID == "" {
			writeProxyJSONError(w, 400, "缺少节点 ID")
			return
		}
		req.Name = strings.TrimSpace(req.Name)
		if req.Name == "" {
			writeProxyJSONError(w, 400, "节点名称不能为空")
			return
		}

		m.mu.Lock()
		found := false
		for i := range m.state.Nodes {
			if m.state.Nodes[i].ID == req.ID {
				m.state.Nodes[i].Name = req.Name
				found = true
				break
			}
		}
		if !found {
			m.mu.Unlock()
			writeProxyJSONError(w, 404, "未找到指定节点")
			return
		}
		if m.state.ActiveNodeID == req.ID {
			m.state.NodeName = req.Name
		}
		_ = m.saveState()
		m.mu.Unlock()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":   true,
			"id":   req.ID,
			"name": req.Name,
		})

	case "/node/clear":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		m.mu.Lock()
		m.state.Nodes = []ProxyNode{}
		m.state.ActiveNodeID = ""
		m.syncActiveNodeFieldsLocked()
		if m.state.Enabled {
			_ = m.applyLocked()
		}
		_ = m.saveState()
		m.mu.Unlock()
		_ = json.NewEncoder(w).Encode(map[string]interface{}{"ok": true})

	case "/test":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			ID string `json:"id"`
		}
		_ = json.NewDecoder(r.Body).Decode(&req)

		m.mu.RLock()
		targetServer := m.state.Server
		targetPort := m.state.Port
		targetID := m.state.ActiveNodeID
		if req.ID != "" {
			for _, n := range m.state.Nodes {
				if n.ID == req.ID {
					targetServer = n.Server
					targetPort = n.Port
					targetID = n.ID
					break
				}
			}
		}
		m.mu.RUnlock()

		latency, err := m.testLatency(targetServer, targetPort)
		if err != nil {
			_ = json.NewEncoder(w).Encode(map[string]interface{}{"ok": false, "error": err.Error()})
			return
		}

		// Update latency in node record
		m.mu.Lock()
		for i := range m.state.Nodes {
			if m.state.Nodes[i].ID == targetID {
				m.state.Nodes[i].LatencyMS = latency
				break
			}
		}
		_ = m.saveState()
		m.mu.Unlock()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":         true,
			"id":         targetID,
			"latency_ms": latency,
		})

	case "/test-all":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		m.mu.RLock()
		nodesCopy := make([]ProxyNode, len(m.state.Nodes))
		copy(nodesCopy, m.state.Nodes)
		m.mu.RUnlock()

		pingResults := m.batchTestLatency(nodesCopy)
		results := make(map[string]interface{}, len(pingResults))
		m.mu.Lock()
		for _, res := range pingResults {
			lat := -1
			if res.err == nil {
				lat = res.latency
			}
			results[res.id] = lat
			for i := range m.state.Nodes {
				if m.state.Nodes[i].ID == res.id {
					m.state.Nodes[i].LatencyMS = lat
					break
				}
			}
		}
		_ = m.saveState()
		m.mu.Unlock()
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":      true,
			"results": results,
		})

	case "/sub/update":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			SubID  string `json:"sub_id"`
			SubURL string `json:"sub_url"`
		}
		_ = json.NewDecoder(r.Body).Decode(&req)
		reqSubID := strings.TrimSpace(req.SubID)
		reqSubURL := strings.TrimSpace(req.SubURL)

		m.mu.RLock()
		var targetSubID string
		var fetchURL string
		var subName string

		if reqSubID != "" {
			for _, s := range m.state.Subscriptions {
				if s.ID == reqSubID {
					targetSubID = s.ID
					fetchURL = s.URL
					subName = s.Name
					if reqSubURL != "" {
						fetchURL = reqSubURL
					}
					break
				}
			}
		} else if reqSubURL != "" {
			for _, s := range m.state.Subscriptions {
				if strings.EqualFold(strings.TrimRight(s.URL, "/"), strings.TrimRight(reqSubURL, "/")) {
					targetSubID = s.ID
					fetchURL = s.URL
					subName = s.Name
					if reqSubURL != "" {
						fetchURL = reqSubURL
					}
					break
				}
			}
			if fetchURL == "" {
				fetchURL = reqSubURL
				if len(m.state.Subscriptions) == 1 {
					targetSubID = m.state.Subscriptions[0].ID
					subName = m.state.Subscriptions[0].Name
				}
			}
		}

		if fetchURL == "" && len(m.state.Subscriptions) > 0 {
			targetSubID = m.state.Subscriptions[0].ID
			fetchURL = m.state.Subscriptions[0].URL
			subName = m.state.Subscriptions[0].Name
		}
		if fetchURL == "" && m.state.SubURL != "" {
			fetchURL = m.state.SubURL
		}
		m.mu.RUnlock()

		if fetchURL == "" {
			writeProxyJSONError(w, 400, "未配置订阅链接，请先输入订阅链接并拉取")
			return
		}

		newNodes, err := fetchSubscription(fetchURL)
		if err != nil {
			writeProxyJSONError(w, 400, fmt.Sprintf("拉取订阅失败: %v", err))
			return
		}

		m.mu.Lock()
		if targetSubID == "" {
			targetSubID = nextSubIDLocked(m.state.Subscriptions)
			if subName == "" {
				subName = deriveSubscriptionName(fetchURL, len(m.state.Subscriptions)+1)
			}
			newSub := ProxySubscription{
				ID:        targetSubID,
				Name:      subName,
				URL:       fetchURL,
				UpdatedAt: time.Now(),
				NodeCount: len(newNodes),
			}
			m.state.Subscriptions = append(m.state.Subscriptions, newSub)
		} else {
			for i := range m.state.Subscriptions {
				if m.state.Subscriptions[i].ID == targetSubID {
					m.state.Subscriptions[i].URL = fetchURL
					m.state.Subscriptions[i].UpdatedAt = time.Now()
					m.state.Subscriptions[i].NodeCount = len(newNodes)
					if subName == "" {
						subName = m.state.Subscriptions[i].Name
					}
					break
				}
			}
		}

		for i := range newNodes {
			newNodes[i].Source = "subscription"
			newNodes[i].SubID = targetSubID
			newNodes[i].SubURL = fetchURL
		}

		// 仅替换属于该 targetSubID 的节点，其它订阅及自定义节点完全保留！
		retainedNodes := make([]ProxyNode, 0)
		for _, n := range m.state.Nodes {
			if n.Source != "subscription" {
				retainedNodes = append(retainedNodes, n)
			} else {
				if n.SubID != "" && n.SubID != targetSubID {
					retainedNodes = append(retainedNodes, n)
				}
			}
		}

		oldActiveID := m.state.ActiveNodeID
		var oldActiveNode *ProxyNode
		for _, n := range m.state.Nodes {
			if n.ID == oldActiveID {
				oldActiveNode = &n
				break
			}
		}

		m.state.Nodes = append(retainedNodes, newNodes...)
		m.state.SubURL = fetchURL
		m.state.SubUpdatedAt = time.Now()

		foundActive := false
		if oldActiveNode != nil {
			for _, n := range m.state.Nodes {
				if n.ID == oldActiveID || (n.Link != "" && n.Link == oldActiveNode.Link) || (n.Server == oldActiveNode.Server && n.Port == oldActiveNode.Port) {
					m.state.ActiveNodeID = n.ID
					foundActive = true
					break
				}
			}
		}
		if !foundActive {
			if len(m.state.Nodes) > 0 {
				m.state.ActiveNodeID = m.state.Nodes[0].ID
			} else {
				m.state.ActiveNodeID = ""
			}
		}
		m.syncActiveNodeFieldsLocked()

		if m.state.Enabled {
			if err = m.applyLocked(); err != nil {
				m.lastError = err.Error()
			} else {
				m.lastError = ""
			}
		}
		_ = m.saveState()
		active := m.getActiveNodeLocked()
		nodesCopy := make([]ProxyNode, len(m.state.Nodes))
		copy(nodesCopy, m.state.Nodes)
		m.mu.Unlock()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":          true,
			"sub_id":      targetSubID,
			"sub_name":    subName,
			"added_count": len(newNodes),
			"total_nodes": len(nodesCopy),
			"active_id":   m.state.ActiveNodeID,
			"active_node": active,
			"sub_url":     fetchURL,
		})

	case "/sub/update-all":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		m.mu.RLock()
		subs := make([]ProxySubscription, len(m.state.Subscriptions))
		copy(subs, m.state.Subscriptions)
		m.mu.RUnlock()

		if len(subs) == 0 {
			writeProxyJSONError(w, 400, "当前未配置任何订阅")
			return
		}

		type updateResult struct {
			SubID string
			Nodes []ProxyNode
			Err   error
		}
		results := make([]updateResult, len(subs))
		for i, sub := range subs {
			newNodes, err := fetchSubscription(sub.URL)
			if err == nil {
				for j := range newNodes {
					newNodes[j].Source = "subscription"
					newNodes[j].SubID = sub.ID
					newNodes[j].SubURL = sub.URL
					newNodes[j].ID = fmt.Sprintf("%s-node-%d-%03d", sub.ID, time.Now().UnixNano()%100000000, j+1)
				}
			}
			results[i] = updateResult{SubID: sub.ID, Nodes: newNodes, Err: err}
		}

		m.mu.Lock()
		oldActiveID := m.state.ActiveNodeID
		var oldActiveNode *ProxyNode
		for _, n := range m.state.Nodes {
			if n.ID == oldActiveID {
				nCopy := n
				oldActiveNode = &nCopy
				break
			}
		}
		successCount := 0
		totalUpdatedNodes := 0
		var firstErr string

		for _, res := range results {
			if res.Err != nil {
				if firstErr == "" {
					firstErr = res.Err.Error()
				}
				continue
			}
			successCount++
			totalUpdatedNodes += len(res.Nodes)

			// 替换该 sub_id 的节点
			retained := make([]ProxyNode, 0)
			for _, n := range m.state.Nodes {
				if n.Source != "subscription" || n.SubID != res.SubID {
					retained = append(retained, n)
				}
			}
			m.state.Nodes = append(retained, res.Nodes...)

			for i := range m.state.Subscriptions {
				if m.state.Subscriptions[i].ID == res.SubID {
					m.state.Subscriptions[i].UpdatedAt = time.Now()
					m.state.Subscriptions[i].NodeCount = len(res.Nodes)
					break
				}
			}
		}

		if successCount > 0 {
			m.state.SubUpdatedAt = time.Now()
			// 尽量按原 ID、Link 或 Server+Port 继承先前选中的活动节点
			foundActive := false
			if oldActiveNode != nil {
				for _, n := range m.state.Nodes {
					if n.ID == oldActiveID || (n.Link != "" && n.Link == oldActiveNode.Link) || (n.Server == oldActiveNode.Server && n.Port == oldActiveNode.Port && n.Name == oldActiveNode.Name) {
						m.state.ActiveNodeID = n.ID
						foundActive = true
						break
					}
				}
			}
			if !foundActive && len(m.state.Nodes) > 0 {
				m.state.ActiveNodeID = m.state.Nodes[0].ID
			}
			m.syncActiveNodeFieldsLocked()
			if m.state.Enabled {
				_ = m.applyLocked()
			}
			_ = m.saveState()
		}
		m.mu.Unlock()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":                 successCount > 0,
			"success_subs":       successCount,
			"total_updated_subs": successCount,
			"total_subs":         len(subs),
			"updated_nodes":      totalUpdatedNodes,
			"total_nodes":        totalUpdatedNodes,
			"first_error":        firstErr,
		})

	case "/sub/delete":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			SubID string `json:"sub_id"`
		}
		_ = json.NewDecoder(r.Body).Decode(&req)
		targetID := strings.TrimSpace(req.SubID)
		if targetID == "" {
			writeProxyJSONError(w, 400, "缺少订阅 ID")
			return
		}

		m.mu.Lock()
		subFound := false
		newSubs := make([]ProxySubscription, 0)
		for _, s := range m.state.Subscriptions {
			if s.ID == targetID {
				subFound = true
			} else {
				newSubs = append(newSubs, s)
			}
		}
		if !subFound {
			m.mu.Unlock()
			writeProxyJSONError(w, 404, "未找到指定订阅")
			return
		}
		m.state.Subscriptions = newSubs

		// 移除属于该 sub_id 的所有节点
		remaining := make([]ProxyNode, 0)
		delCount := 0
		for _, n := range m.state.Nodes {
			if n.Source == "subscription" && n.SubID == targetID {
				delCount++
			} else {
				remaining = append(remaining, n)
			}
		}
		m.state.Nodes = remaining

		// 检查当前活动节点
		foundActive := false
		for _, n := range m.state.Nodes {
			if n.ID == m.state.ActiveNodeID {
				foundActive = true
				break
			}
		}
		if !foundActive {
			if len(m.state.Nodes) > 0 {
				m.state.ActiveNodeID = m.state.Nodes[0].ID
			} else {
				m.state.ActiveNodeID = ""
			}
		}
		m.syncActiveNodeFieldsLocked()

		if m.state.Enabled {
			_ = m.applyLocked()
		}
		_ = m.saveState()
		m.mu.Unlock()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":            true,
			"deleted_count": delCount,
			"total_nodes":   len(remaining),
			"active_id":     m.state.ActiveNodeID,
		})

	case "/sub/rename":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			SubID string `json:"sub_id"`
			Name  string `json:"name"`
		}
		_ = json.NewDecoder(r.Body).Decode(&req)
		targetID := strings.TrimSpace(req.SubID)
		newName := strings.TrimSpace(req.Name)
		if targetID == "" || newName == "" {
			writeProxyJSONError(w, 400, "缺少订阅 ID 或新名称")
			return
		}

		m.mu.Lock()
		found := false
		for i := range m.state.Subscriptions {
			if m.state.Subscriptions[i].ID == targetID {
				m.state.Subscriptions[i].Name = newName
				found = true
				break
			}
		}
		if !found {
			m.mu.Unlock()
			writeProxyJSONError(w, 404, "未找到指定订阅")
			return
		}
		_ = m.saveState()
		m.mu.Unlock()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":     true,
			"sub_id": targetID,
			"name":   newName,
		})

	case "/sub/reorder":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			SubIDs []string `json:"sub_ids"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeProxyJSONError(w, 400, "Invalid JSON")
			return
		}
		if len(req.SubIDs) == 0 {
			writeProxyJSONError(w, 400, "缺少订阅 ID 列表")
			return
		}

		m.mu.Lock()
		subMap := make(map[string]ProxySubscription, len(m.state.Subscriptions))
		for _, s := range m.state.Subscriptions {
			subMap[s.ID] = s
		}

		newSubs := make([]ProxySubscription, 0, len(m.state.Subscriptions))
		seen := make(map[string]bool)

		for _, id := range req.SubIDs {
			id = strings.TrimSpace(id)
			if s, exists := subMap[id]; exists && !seen[id] {
				newSubs = append(newSubs, s)
				seen[id] = true
			}
		}

		// 兜底保留未在列表中的订阅，防止误删
		for _, s := range m.state.Subscriptions {
			if !seen[s.ID] {
				newSubs = append(newSubs, s)
			}
		}

		m.state.Subscriptions = newSubs
		_ = m.saveState()
		m.mu.Unlock()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":      true,
			"sub_ids": req.SubIDs,
		})

	case "/sub/clear":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		m.mu.Lock()
		remaining := make([]ProxyNode, 0)
		deletedCount := 0
		activeDeleted := false
		for _, n := range m.state.Nodes {
			if n.Source == "subscription" {
				deletedCount++
				if n.ID == m.state.ActiveNodeID {
					activeDeleted = true
				}
			} else {
				remaining = append(remaining, n)
			}
		}
		m.state.Nodes = remaining
		m.state.Subscriptions = []ProxySubscription{}
		m.state.SubURL = ""
		m.state.SubUpdatedAt = time.Time{}
		if activeDeleted {
			if len(remaining) > 0 {
				m.state.ActiveNodeID = remaining[0].ID
			} else {
				m.state.ActiveNodeID = ""
			}
		}
		m.syncActiveNodeFieldsLocked()
		if activeDeleted && m.state.Enabled {
			if err := m.applyLocked(); err != nil {
				m.lastError = err.Error()
			} else {
				m.lastError = ""
			}
		}
		_ = m.saveState()
		m.mu.Unlock()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":            true,
			"deleted_count": deletedCount,
			"total_nodes":   len(remaining),
			"active_id":     m.state.ActiveNodeID,
		})

	case "/sub/auto-best":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			SubID      string `json:"sub_id"`
			SelectBest *bool  `json:"select_best"`
		}
		_ = json.NewDecoder(r.Body).Decode(&req)
		targetSubID := strings.TrimSpace(req.SubID)

		m.mu.RLock()
		subNodes := make([]ProxyNode, 0)
		for _, n := range m.state.Nodes {
			if n.Source == "subscription" {
				if targetSubID == "" || n.SubID == targetSubID {
					subNodes = append(subNodes, n)
				}
			}
		}
		shouldSelect := m.autoSelectBestEnabled()
		if req.SelectBest != nil {
			shouldSelect = *req.SelectBest
		}
		m.mu.RUnlock()

		if len(subNodes) == 0 {
			writeProxyJSONError(w, 400, "当前没有可测速的订阅节点")
			return
		}

		pingResults := m.batchTestLatency(subNodes)

		bestLatency := 999999
		var bestNode *ProxyNode
		fallbackLatency := 999999
		var fallbackNode *ProxyNode

		m.mu.Lock()
		for _, res := range pingResults {
			for i := range m.state.Nodes {
				if m.state.Nodes[i].ID == res.id {
					if res.err == nil {
						m.state.Nodes[i].LatencyMS = res.latency
						if res.latency >= 0 {
							if !isSubscriptionInfoNode(m.state.Nodes[i].Name) {
								if res.latency < bestLatency {
									bestLatency = res.latency
									nodeCopy := m.state.Nodes[i]
									bestNode = &nodeCopy
								}
							} else if res.latency < fallbackLatency {
								fallbackLatency = res.latency
								nodeCopy := m.state.Nodes[i]
								fallbackNode = &nodeCopy
							}
						}
					} else {
						m.state.Nodes[i].LatencyMS = -1
					}
					break
				}
			}
		}
		if bestNode == nil && fallbackNode != nil {
			bestNode = fallbackNode
			bestLatency = fallbackLatency
		}

		if bestNode == nil {
			_ = m.saveState()
			m.mu.Unlock()
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":    false,
				"error": "所有订阅节点连接测试均失败或超时，未切换当前节点",
			})
			return
		}

		if !shouldSelect {
			// 未开启自动选优：仅测速刷新节点延迟，不切换活动节点
			_ = m.saveState()
			m.mu.Unlock()
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":           true,
				"selected":     false,
				"best_id":      bestNode.ID,
				"best_name":    bestNode.Name,
				"latency_ms":   bestLatency,
				"tested_count": len(subNodes),
			})
			return
		}

		// 开启自动选优：切换至最优节点
		m.state.ActiveNodeID = bestNode.ID
		m.syncActiveNodeFieldsLocked()
		if m.state.Enabled {
			if err := m.applyLocked(); err != nil {
				m.lastError = err.Error()
			} else {
				m.lastError = ""
			}
		}
		_ = m.saveState()
		m.mu.Unlock()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":           true,
			"selected":     true,
			"best_id":      bestNode.ID,
			"best_name":    bestNode.Name,
			"latency_ms":   bestLatency,
			"tested_count": len(subNodes),
		})

	case "/custom/clear":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		m.mu.Lock()
		remaining := make([]ProxyNode, 0)
		deletedCount := 0
		activeDeleted := false
		for _, n := range m.state.Nodes {
			if n.Source != "subscription" {
				deletedCount++
				if n.ID == m.state.ActiveNodeID {
					activeDeleted = true
				}
			} else {
				remaining = append(remaining, n)
			}
		}
		m.state.Nodes = remaining
		if activeDeleted {
			if len(remaining) > 0 {
				m.state.ActiveNodeID = remaining[0].ID
			} else {
				m.state.ActiveNodeID = ""
			}
		}
		m.syncActiveNodeFieldsLocked()
		if activeDeleted && m.state.Enabled {
			if err := m.applyLocked(); err != nil {
				m.lastError = err.Error()
			} else {
				m.lastError = ""
			}
		}
		_ = m.saveState()
		m.mu.Unlock()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":            true,
			"deleted_count": deletedCount,
			"total_nodes":   len(remaining),
			"active_id":     m.state.ActiveNodeID,
		})

	case "/bypass":
		if r.Method == "GET" {
			m.mu.RLock()
			list := m.state.BypassList
			if list == nil {
				list = []string{}
			}
			enabled := m.bypassEnabled()
			m.mu.RUnlock()
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":             true,
				"bypass_list":    list,
				"bypass_enabled": enabled,
			})
			return
		}
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			BypassList    *[]string `json:"bypass_list"`
			BypassEnabled *bool     `json:"bypass_enabled"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeProxyJSONError(w, 400, fmt.Sprintf("无效的请求格式: %v", err))
			return
		}
		if req.BypassList == nil && req.BypassEnabled == nil {
			writeProxyJSONError(w, 400, "缺少参数")
			return
		}

		var incoming []string
		if req.BypassList != nil {
			incoming = *req.BypassList
		}
		cleanList := make([]string, 0, len(incoming))
		seen := make(map[string]bool)
		for _, rawItem := range incoming {
			item := strings.TrimSpace(rawItem)
			item = strings.TrimPrefix(item, "http://")
			item = strings.TrimPrefix(item, "https://")
			if idx := strings.Index(item, "/"); idx != -1 {
				item = item[:idx]
			}
			if idx := strings.Index(item, ":"); idx != -1 && !strings.Contains(item, "::") {
				if host, _, err := net.SplitHostPort(item); err == nil {
					item = host
				}
			}
			item = strings.ToLower(strings.TrimSpace(item))
			if item == "" || seen[item] {
				continue
			}
			seen[item] = true
			cleanList = append(cleanList, item)
		}

		m.mu.Lock()
		if req.BypassList != nil {
			m.state.BypassList = cleanList
		}
		if req.BypassEnabled != nil {
			v := *req.BypassEnabled
			m.state.BypassEnabled = &v
		}
		var err error
		if m.state.Enabled {
			if err = m.applyLocked(); err != nil {
				m.lastError = err.Error()
			} else {
				m.lastError = ""
			}
		}
		_ = m.saveState()
		m.mu.Unlock()

		if err != nil {
			writeProxyJSONError(w, 500, fmt.Sprintf("应用排除名单失败: %v", err))
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":             true,
			"bypass_list":    m.state.BypassList,
			"bypass_enabled": m.bypassEnabled(),
		})

	default:
		http.NotFound(w, r)
	}
}
