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
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

var proxyNodeSeq int64

// 透明代理与本地控制端口。
// proxyTCPPort 同时硬编码在 proxy_iptables.sh 中（REDIRECT --to-ports 12345 与统计链），改一处必须同步另一处。
const (
	proxyTCPPort         = 12345 // 透明 TCP 重定向入口（sing-box redirect inbound）
	proxyDNSPort         = 1054  // DNS 劫持目标：sing-box direct DNS 入口
	proxySOCKSPort       = 10808 // 本地 / 可选局域网 SOCKS5+HTTP 混合入口
	proxyClashAPIPort    = 9090  // sing-box 内置 Clash REST API（仅监听 127.0.0.1）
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
	ID        string         `json:"id"`                   // 订阅唯一标识，如 "sub-1730000000-1"
	Name      string         `json:"name"`                 // 订阅自定义备注名称，如 "香港专线"
	URL       string         `json:"url"`                  // 订阅拉取 URL
	UpdatedAt time.Time      `json:"updated_at"`           // 上次更新成功时间
	NodeCount int            `json:"node_count,omitempty"` // 该订阅下的节点数
	Protocols map[string]int `json:"protocols,omitempty"`  // 各协议节点分布统计
}

type ProxyNode struct {
	ID        string    `json:"id"`
	Name      string    `json:"name"`
	Protocol  string    `json:"protocol"`
	Server    string    `json:"server"`
	Port      int       `json:"port"`
	Link      string    `json:"link"`
	LatencyMS int       `json:"latency_ms"`
	TCPMS     int       `json:"tcp_ms,omitempty"`     // TCP 握手参考延迟（仅用于辅助判断“TCP通但穿透失败”）
	DelayType string    `json:"delay_type,omitempty"` // "http" | "tcp" | "fail"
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
	Engine         string              `json:"engine,omitempty"` // "xray"（默认稳健主力）或 "singbox"（全协议扩展）
	Enabled        bool                `json:"enabled"`
	RoutingMode    string              `json:"routing_mode"` // "bypass_cn" or "global"
	ActiveNodeID   string              `json:"active_node_id"`
	Nodes          []ProxyNode         `json:"nodes"`
	BypassList     []string            `json:"bypass_list,omitempty"`
	BypassEnabled  *bool               `json:"bypass_enabled,omitempty"` // 排除名单总开关（缺省 = 启用）
	Subscriptions  []ProxySubscription `json:"subscriptions,omitempty"`  // 多订阅源并列列表
	SubURL         string              `json:"sub_url,omitempty"`        // 兼容保留：最近使用的订阅链接
	SubUpdatedAt   time.Time           `json:"sub_updated_at,omitempty"` // 兼容保留：上次订阅更新时间
	AutoSelectBest *bool               `json:"auto_select_best,omitempty"` // 自动选优主开关（缺省 = 开启）

	// UDP / IPv6 / 局域网入口与内核级容灾策略
	QuicBlock    bool   `json:"quic_block"`               // 下游 UDP 443 拒止（QUIC 收口，逼回 TCP 走代理）
	IPv6Mode     string `json:"ipv6_mode,omitempty"`      // IPv6 策略："proxy" | "reject" | "direct"
	IPv6UDPBlock *bool  `json:"ipv6_udp_block,omitempty"` // IPv6 拒止/代理模式是否同时拒止 IPv6 UDP（缺省 = 是）
	IPv6Reject   *bool  `json:"ipv6_reject,omitempty"`    // 兼容保留：是否拒止下游 IPv6
	UDPStrict    *bool  `json:"udp_strict,omitempty"`     // UDP 全量拒止：拒止下游全部 UDP（含 WebRTC/游戏/QUIC）
	DnsTunnel    *bool  `json:"dns_tunnel,omitempty"`     // 境外域名解析是否经隧道（缺省 = 经隧道）
	LanProxy     bool   `json:"lan_proxy,omitempty"`      // 局域网开放 SOCKS5/HTTP 混合代理（0.0.0.0:10808）
	AutoFailover bool   `json:"auto_failover,omitempty"`  // 内核级 URLTest 自动故障转移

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
	Engine           string              `json:"engine"`
	CoreName         string              `json:"core_name"`
	CoreVersion      string              `json:"core_version"`
	MemoryLimitMB    int                 `json:"memory_limit_mb"`
	XrayInstalled    bool                `json:"xray_installed"`
	SingBoxInstalled bool                `json:"singbox_installed"`
	Enabled          bool                `json:"enabled"`
	Running          bool                `json:"running"`
	RoutingMode      string              `json:"routing_mode"`
	ActiveNodeID     string              `json:"active_node_id"`
	Nodes            []ProxyNode         `json:"nodes"`
	BypassList       []string            `json:"bypass_list"`
	BypassEnabled    bool                `json:"bypass_enabled"`
	Subscriptions    []ProxySubscription `json:"subscriptions,omitempty"`
	SubURL           string              `json:"sub_url,omitempty"`
	SubUpdatedAt     string              `json:"sub_updated_at,omitempty"`
	AutoSelectBest   bool                `json:"auto_select_best"`
	QuicBlock        bool                `json:"quic_block"`
	IPv6Mode         string              `json:"ipv6_mode"`
	IPv6UDPBlock     bool                `json:"ipv6_udp_block"`
	IPv6Reject       bool                `json:"ipv6_reject"`
	UDPStrict        bool                `json:"udp_strict"`
	DnsTunnel        bool                `json:"dns_tunnel"`
	LanProxy         bool                `json:"lan_proxy"`
	AutoFailover     bool                `json:"auto_failover"`
	ChainEnabled     bool                `json:"chain_enabled"`
	ChainNodeID      string              `json:"chain_node_id,omitempty"`
	ChainNodeName    string              `json:"chain_node_name,omitempty"`
	ProtocolCounts   map[string]int      `json:"protocol_counts,omitempty"`
	NodeName         string              `json:"node_name"`
	Protocol         string              `json:"protocol"`
	Server           string              `json:"server"`
	Port             int                 `json:"port"`
	NodeLink         string              `json:"node_link"`
	MemoryRSSKB      int                 `json:"memory_rss_kb"`
	LatencyMS        int                 `json:"latency_ms"`
	LastError        string              `json:"last_error"`
	UpdatedAt        string              `json:"updated_at"`
}

type proxyManager struct {
	mu         sync.RWMutex
	testMu     sync.Mutex
	state      proxyState
	statePath  string
	dir        string
	proxyBin   string
	proxyPID   string
	xrayBin    string // Xray-core 可执行文件路径
	xrayPID    string // Xray-core PID 文件路径
	singboxBin string // sing-box 可执行文件路径
	singboxPID string // sing-box PID 文件路径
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
	dailyDirty        bool

	// 蜂窝网卡基准偏移（用于「清空统计」时对底层网卡累计流量做差值，实现真正清零）
	cellularBasePath  string
	cellularBaseDate  string
	cellularBaseRx    uint64
	cellularBaseTx    uint64
	lastAutoRecover   time.Time
	lastBypassIPs     string
	lastBypassIPv6s   string
	lastIPSync        time.Time
}

var proxyService = &proxyManager{
	dir:               "/home/root/admin-auth/proxy",
	statePath:         "/home/root/admin-auth/proxy/state.json",
	configPath:        "/home/root/admin-auth/proxy/config.json",
	dailyRecordPath:   "/home/root/admin-auth/proxy/daily_traffic.json",
	cellularBasePath:  "/home/root/admin-auth/proxy/cellular_base.json",
	proxyBin:          "/home/root/admin-auth/xray",
	proxyPID:          "/var/run/xray.pid",
	xrayBin:           "/home/root/admin-auth/xray",
	xrayPID:           "/var/run/xray.pid",
	singboxBin:        "/home/root/admin-auth/sing-box",
	singboxPID:        "/var/run/sing-box.pid",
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
		_, _ = runCmdTimeout(10*time.Second, m.iptables, "stop")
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

// writeFileAtomic 先写入同目录临时文件、强制校正权限并 Sync 刷盘，再原子 Rename 覆盖目标，防止随身设备掉电截断
func writeFileAtomic(path string, data []byte, perm os.FileMode) error {
	if err := os.MkdirAll(filepath.Dir(path), 0755); err != nil {
		return err
	}
	tmp := path + ".tmp"
	f, err := os.OpenFile(tmp, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, perm)
	if err != nil {
		return err
	}
	if _, err := f.Write(data); err != nil {
		_ = f.Close()
		_ = os.Remove(tmp)
		return err
	}
	_ = f.Chmod(perm)
	if err := f.Sync(); err != nil {
		_ = f.Close()
		_ = os.Remove(tmp)
		return err
	}
	if err := f.Close(); err != nil {
		_ = os.Remove(tmp)
		return err
	}
	if err := os.Rename(tmp, path); err != nil {
		_ = os.Remove(tmp)
		return err
	}
	return nil
}

// runCmdTimeout 带上下文超时执行外部系统命令，防止内核或系统工具偶发挂起拖死服务协程
func runCmdTimeout(timeout time.Duration, name string, args ...string) ([]byte, error) {
	if timeout <= 0 {
		timeout = 10 * time.Second
	}
	ctx, cancel := context.WithTimeout(context.Background(), timeout)
	defer cancel()
	return exec.CommandContext(ctx, name, args...).CombinedOutput()
}

func (m *proxyManager) saveCellularBaseLocked() {
	if m.cellularBasePath == "" {
		m.cellularBasePath = "/home/root/admin-auth/proxy/cellular_base.json"
	}
	data, err := json.Marshal(map[string]interface{}{
		"date": m.cellularBaseDate,
		"rx":   m.cellularBaseRx,
		"tx":   m.cellularBaseTx,
	})
	if err == nil {
		_ = writeFileAtomic(m.cellularBasePath, data, 0644)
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
	data, err := json.MarshalIndent(m.dailyProxyRecords, "", "  ")
	if err != nil {
		return
	}
	_ = writeFileAtomic(m.dailyRecordPath, data, 0644)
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
	m.dailyDirty = true
	if !found || m.lastDailySave.IsZero() || time.Since(m.lastDailySave) >= 10*time.Minute {
		m.saveDailyRecordsLocked()
		m.lastDailySave = time.Now()
		m.dailyDirty = false
	}
}

func (m *proxyManager) flushDailyRecords() {
	m.mu.Lock()
	defer m.mu.Unlock()
	if m.dailyDirty {
		m.saveDailyRecordsLocked()
		m.lastDailySave = time.Now()
		m.dailyDirty = false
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
	if m.state.IPv6Mode == "" {
		if m.state.IPv6Reject != nil && !*m.state.IPv6Reject {
			m.state.IPv6Mode = "direct"
		} else {
			m.state.IPv6Mode = "reject"
		}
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

func normalizeEngineName(engine string) string {
	switch strings.ToLower(strings.TrimSpace(engine)) {
	case "singbox", "sing-box":
		return "singbox"
	case "xray", "xray-core":
		return "xray"
	default:
		return ""
	}
}

func (m *proxyManager) effectiveEngineLocked() string {
	if normalizeEngineName(m.state.Engine) == "singbox" {
		return "singbox"
	}
	return "xray"
}

func (m *proxyManager) getBinAndPIDForEngine(engine string) (string, string) {
	if normalizeEngineName(engine) == "singbox" {
		bin := m.singboxBin
		if bin == "" {
			if m.proxyBin != "" && !strings.HasSuffix(m.proxyBin, "xray") {
				bin = m.proxyBin
			} else {
				bin = "/home/root/admin-auth/sing-box"
			}
		}
		pid := m.singboxPID
		if pid == "" {
			if m.proxyPID != "" && !strings.HasSuffix(m.proxyPID, "xray.pid") {
				pid = m.proxyPID
			} else {
				pid = "/var/run/sing-box.pid"
			}
		}
		return bin, pid
	}

	bin := m.xrayBin
	if bin == "" {
		if m.proxyBin != "" {
			bin = m.proxyBin
		} else {
			bin = "/home/root/admin-auth/xray"
		}
	}
	pid := m.xrayPID
	if pid == "" {
		if m.proxyPID != "" {
			pid = m.proxyPID
		} else {
			pid = "/var/run/xray.pid"
		}
	}
	return bin, pid
}

func (m *proxyManager) getBinForEngine(engine string) string {
	bin, _ := m.getBinAndPIDForEngine(engine)
	return bin
}

func (m *proxyManager) hasBinaryForEngine(engine string) bool {
	bin := strings.TrimSpace(m.getBinForEngine(engine))
	if bin == "" || bin == "echo" {
		return false
	}
	st, err := os.Stat(bin)
	return err == nil && !st.IsDir()
}

func (m *proxyManager) getProxyBin() string {
	m.mu.RLock()
	eng := m.effectiveEngineLocked()
	m.mu.RUnlock()
	return m.getBinForEngine(eng)
}

func (m *proxyManager) getProxyPID() string {
	m.mu.RLock()
	eng := m.effectiveEngineLocked()
	m.mu.RUnlock()
	_, pid := m.getBinAndPIDForEngine(eng)
	return pid
}

// ipv6ModeEffective 返回当前有效 IPv6 策略 ("reject" | "direct")。
// 已移除不稳定的 IPv6 透明代理模式，历史 "proxy" 自动平滑回落到 "reject"。
func (m *proxyManager) ipv6ModeEffective() string {
	switch strings.ToLower(strings.TrimSpace(m.state.IPv6Mode)) {
	case "direct":
		return "direct"
	case "reject", "proxy":
		return "reject"
	}
	if m.state.IPv6Reject != nil && !*m.state.IPv6Reject {
		return "direct"
	}
	return "reject"
}

// ipv6RejectEnabled 兼容旧接口：当前策略为 "reject" 时返回 true。
func (m *proxyManager) ipv6RejectEnabled() bool {
	return m.ipv6ModeEffective() == "reject"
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
	data, err := json.Marshal(m.state)
	if err != nil {
		return err
	}
	return writeFileAtomic(m.statePath, data, 0600)
}

// ParsedOutbound represents a single node outbound config for both sing-box and Xray-core
type ParsedOutbound struct {
	Protocol   string
	Name       string
	Server     string
	Port       int
	Insecure   bool
	Config     map[string]interface{}
	XrayConfig map[string]interface{}
}

func parseProxyLink(raw string) (*ParsedOutbound, error) {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return nil, fmt.Errorf("节点链接不能为空")
	}

	switch {
	case strings.HasPrefix(raw, "anytls://"):
		return parseAnyTLS(raw)
	case strings.HasPrefix(raw, "hysteria2://") || strings.HasPrefix(raw, "hy2://"):
		return parseHysteria2(raw)
	case strings.HasPrefix(raw, "vmess://"):
		return parseVMess(raw)
	case strings.HasPrefix(raw, "vless://"):
		return parseVLESS(raw)
	case strings.HasPrefix(raw, "trojan://"):
		return parseTrojan(raw)
	case strings.HasPrefix(raw, "ss://"):
		return parseShadowsocks(raw)
	}
	return nil, fmt.Errorf("不支持的代理链接格式，支持 anytls://, hysteria2://, hy2://, vless://, vmess://, trojan://, ss://")
}

func normalizeFingerprint(fp string) string {
	fp = strings.TrimSpace(fp)
	if fp == "" {
		return "chrome"
	}
	return fp
}

func makeTLSSettings(sni, fp string) map[string]interface{} {
	return makeSingBoxTLS(sni, fp, false, nil, true)
}

// resolveSingBoxALPN 避免 sing-box 启用 uTLS 时为 WebSocket/HTTPUpgrade 错误协商出 h2 导致握手失败
func resolveSingBoxALPN(netType string, alpn []string) []string {
	if len(alpn) > 0 {
		return alpn
	}
	switch strings.ToLower(strings.TrimSpace(netType)) {
	case "ws", "websocket", "httpupgrade":
		return []string{"http/1.1"}
	case "grpc":
		return []string{"h2"}
	default:
		return alpn
	}
}

func parseVLESS(raw string) (*ParsedOutbound, error) {
	u, err := url.Parse(raw)
	if err != nil {
		return nil, fmt.Errorf("解析 VLESS 链接失败: %v", err)
	}

	uuid := ""
	if u.User != nil {
		uuid = u.User.Username()
	}
	host := u.Hostname()
	port, err := strconv.Atoi(u.Port())
	if err != nil || port <= 0 {
		port = 443
	}
	if host == "" || uuid == "" {
		return nil, fmt.Errorf("无效的 VLESS 节点参数")
	}

	name := u.Fragment
	if name == "" {
		name = fmt.Sprintf("VLESS-%s:%d", host, port)
	} else if unesc, uerr := url.QueryUnescape(name); uerr == nil {
		name = unesc
	}

	query := u.Query()
	security := strings.ToLower(strings.TrimSpace(query.Get("security")))
	netType := strings.ToLower(strings.TrimSpace(query.Get("type")))
	if netType == "" {
		netType = "tcp"
	}
	sni := query.Get("sni")
	if sni == "" {
		sni = host
	}
	insecure := isInsecureQuery(query)
	alpn := parseALPNList(query.Get("alpn"))
	fp := query.Get("fp")

	out := map[string]interface{}{
		"type":            "vless",
		"tag":             "proxy",
		"server":          host,
		"server_port":     port,
		"uuid":            uuid,
		"packet_encoding": "xudp",
	}
	if flow := strings.TrimSpace(query.Get("flow")); flow != "" {
		out["flow"] = flow
	}

	if security == "tls" || security == "reality" {
		tlsCfg := makeSingBoxTLS(sni, fp, insecure, resolveSingBoxALPN(netType, alpn), true)
		if security == "reality" {
			tlsCfg["reality"] = map[string]interface{}{
				"enabled":    true,
				"public_key": query.Get("pbk"),
				"short_id":   query.Get("sid"),
			}
		}
		out["tls"] = tlsCfg
	}

	if tr := buildSingBoxTransport(netType, query.Get("host"), query.Get("path"), query.Get("serviceName")); tr != nil {
		out["transport"] = tr
	}

	xrayStream := buildXrayStreamSettings(netType, query.Get("host"), query.Get("path"), query.Get("serviceName"), security, sni, fp, query.Get("pbk"), query.Get("sid"), insecure, alpn)
	xrayOut := buildXrayVLESSOutbound(host, port, uuid, query.Get("flow"), xrayStream)

	return &ParsedOutbound{
		Protocol:   "vless",
		Name:       name,
		Server:     host,
		Port:       port,
		Insecure:   insecure,
		Config:     out,
		XrayConfig: xrayOut,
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
	if host == "" || uuid == "" {
		return nil, fmt.Errorf("无效的 VMess 节点参数")
	}
	name, _ := data["ps"].(string)
	if name == "" {
		name = fmt.Sprintf("VMess-%s:%d", host, port)
	}

	var alterID int
	switch a := data["aid"].(type) {
	case float64:
		alterID = int(a)
	case string:
		alterID, _ = strconv.Atoi(a)
	}
	cipher, _ := data["scy"].(string)
	if cipher == "" {
		cipher = "auto"
	}

	netType, _ := data["net"].(string)
	if netType == "" {
		netType = "tcp"
	}
	security, _ := data["tls"].(string)
	wsHost, _ := data["host"].(string)
	wsPath, _ := data["path"].(string)
	sni, _ := data["sni"].(string)
	if sni == "" {
		sni = wsHost
	}
	if sni == "" {
		sni = host
	}
	fp, _ := data["fp"].(string)
	alpnRaw, _ := data["alpn"].(string)
	alpn := parseALPNList(alpnRaw)

	insecure := false
	for _, k := range []string{"insecure", "allowInsecure", "skip-cert-verify"} {
		switch v := data[k].(type) {
		case bool:
			if v {
				insecure = true
			}
		case string:
			lv := strings.ToLower(strings.TrimSpace(v))
			if lv == "1" || lv == "true" {
				insecure = true
			}
		case float64:
			if v == 1 {
				insecure = true
			}
		}
	}

	out := map[string]interface{}{
		"type":            "vmess",
		"tag":             "proxy",
		"server":          host,
		"server_port":     port,
		"uuid":            uuid,
		"security":        cipher,
		"packet_encoding": "xudp",
	}
	if alterID > 0 {
		out["alter_id"] = alterID
	}
	if strings.EqualFold(security, "tls") {
		out["tls"] = makeSingBoxTLS(sni, fp, insecure, resolveSingBoxALPN(netType, alpn), true)
	}
	if tr := buildSingBoxTransport(netType, wsHost, wsPath, wsPath); tr != nil {
		out["transport"] = tr
	}

	xrayStream := buildXrayStreamSettings(netType, wsHost, wsPath, wsPath, security, sni, fp, "", "", insecure, alpn)
	xrayOut := buildXrayVMessOutbound(host, port, uuid, alterID, cipher, xrayStream)

	return &ParsedOutbound{
		Protocol:   "vmess",
		Name:       name,
		Server:     host,
		Port:       port,
		Insecure:   insecure,
		Config:     out,
		XrayConfig: xrayOut,
	}, nil
}

func parseTrojan(raw string) (*ParsedOutbound, error) {
	u, err := url.Parse(raw)
	if err != nil {
		return nil, fmt.Errorf("解析 Trojan 链接失败: %v", err)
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
		return nil, fmt.Errorf("无效的 Trojan 节点参数")
	}

	name := u.Fragment
	if name == "" {
		name = fmt.Sprintf("Trojan-%s:%d", host, port)
	} else if unesc, uerr := url.QueryUnescape(name); uerr == nil {
		name = unesc
	}

	query := u.Query()
	sni := query.Get("sni")
	if sni == "" {
		sni = host
	}
	netType := strings.ToLower(strings.TrimSpace(query.Get("type")))
	if netType == "" {
		netType = "tcp"
	}
	insecure := isInsecureQuery(query)
	alpn := parseALPNList(query.Get("alpn"))

	out := map[string]interface{}{
		"type":        "trojan",
		"tag":         "proxy",
		"server":      host,
		"server_port": port,
		"password":    password,
		"tls":         makeSingBoxTLS(sni, query.Get("fp"), insecure, resolveSingBoxALPN(netType, alpn), true),
	}
	if tr := buildSingBoxTransport(netType, query.Get("host"), query.Get("path"), query.Get("serviceName")); tr != nil {
		out["transport"] = tr
	}

	xrayStream := buildXrayStreamSettings(netType, query.Get("host"), query.Get("path"), query.Get("serviceName"), "tls", sni, query.Get("fp"), "", "", insecure, alpn)
	xrayOut := buildXrayTrojanOutbound(host, port, password, xrayStream)

	return &ParsedOutbound{
		Protocol:   "trojan",
		Name:       name,
		Server:     host,
		Port:       port,
		Insecure:   insecure,
		Config:     out,
		XrayConfig: xrayOut,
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
		if unesc, uerr := url.QueryUnescape(name); uerr == nil {
			name = unesc
		}
	}

	if u.User != nil {
		rawUser := u.User.Username()
		if pw, ok := u.User.Password(); ok {
			method = rawUser
			password = pw
		} else if rawUser != "" {
			if decoded, derr := decodeBase64Flexible(rawUser); derr == nil {
				parts := strings.SplitN(string(decoded), ":", 2)
				if len(parts) == 2 {
					method = parts[0]
					password = parts[1]
				}
			}
		}
		host = u.Hostname()
		port, _ = strconv.Atoi(u.Port())
	}

	if method == "" || password == "" || host == "" || port <= 0 {
		b64Part := strings.TrimPrefix(raw, "ss://")
		if idx := strings.Index(b64Part, "#"); idx != -1 {
			b64Part = b64Part[:idx]
		}
		if qIdx := strings.Index(b64Part, "?"); qIdx != -1 {
			b64Part = b64Part[:qIdx]
		}
		if atIdx := strings.Index(b64Part, "@"); atIdx != -1 {
			if userBytes, derr := decodeBase64Flexible(b64Part[:atIdx]); derr == nil {
				parts := strings.SplitN(string(userBytes), ":", 2)
				if len(parts) == 2 {
					method = parts[0]
					password = parts[1]
				}
			}
			hostPort := b64Part[atIdx+1:]
			if h, pStr, splitErr := net.SplitHostPort(hostPort); splitErr == nil {
				host = h
				port, _ = strconv.Atoi(pStr)
			} else if hp := strings.Split(hostPort, ":"); len(hp) == 2 {
				host = hp[0]
				port, _ = strconv.Atoi(hp[1])
			}
		} else {
			if decoded, derr := decodeBase64Flexible(b64Part); derr == nil {
				str := string(decoded)
				if atIdx := strings.Index(str, "@"); atIdx != -1 {
					mp := strings.SplitN(str[:atIdx], ":", 2)
					if len(mp) == 2 {
						method = mp[0]
						password = mp[1]
					}
					hpStr := str[atIdx+1:]
					if h, pStr, splitErr := net.SplitHostPort(hpStr); splitErr == nil {
						host = h
						port, _ = strconv.Atoi(pStr)
					} else if hp := strings.Split(hpStr, ":"); len(hp) == 2 {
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
		"type":        "shadowsocks",
		"tag":         "proxy",
		"server":      host,
		"server_port": port,
		"method":      method,
		"password":    password,
	}

	if pluginRaw := strings.TrimSpace(u.Query().Get("plugin")); pluginRaw != "" {
		parts := strings.SplitN(pluginRaw, ";", 2)
		plugName := strings.TrimSpace(parts[0])
		if plugName == "simple-obfs" {
			plugName = "obfs-local"
		}
		if plugName == "obfs-local" || plugName == "v2ray-plugin" {
			out["plugin"] = plugName
			if len(parts) == 2 && strings.TrimSpace(parts[1]) != "" {
				out["plugin_opts"] = strings.TrimSpace(parts[1])
			}
		}
	}

	return &ParsedOutbound{
		Protocol:   "shadowsocks",
		Name:       name,
		Server:     host,
		Port:       port,
		Config:     out,
		XrayConfig: buildXraySSOutbound(host, port, method, password),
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

	// 若整体经过 Base64 编码且包含节点 URI 或 Clash YAML，先还原
	if decoded, err := decodeBase64Flexible(text); err == nil && len(decoded) > 0 {
		decStr := string(decoded)
		if strings.Contains(decStr, "://") || isLikelyClashYAML(decStr) {
			text = decStr
		}
	}

	var rawLines []string
	if isLikelyClashYAML(text) {
		rawLines = parseClashYAMLToLinks(text)
	} else {
		scanner := bufio.NewScanner(strings.NewReader(text))
		scanner.Buffer(make([]byte, 64*1024), 256*1024)
		for scanner.Scan() {
			rawLines = append(rawLines, scanner.Text())
		}
	}

	var nodes []ProxyNode
	now := time.Now()
	idx := 0

	for _, rawLine := range rawLines {
		line := strings.TrimSpace(rawLine)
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

	userAgents := []string{
		"sing-box/1.13.21",
		"mihomo/1.19.0",
		"v2rayN/6.99",
	}

	doFetchWithUA := func(transport http.RoundTripper, timeout time.Duration, ua string) ([]byte, error) {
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
		req.Header.Set("User-Agent", ua)
		req.Header.Set("Accept", "*/*")

		resp, err := client.Do(req)
		if err != nil {
			return nil, err
		}
		defer resp.Body.Close()

		if resp.StatusCode != 200 {
			return nil, fmt.Errorf("订阅服务器返回 HTTP %d", resp.StatusCode)
		}

		body, err := io.ReadAll(io.LimitReader(resp.Body, 4<<20)) // 4MB max
		if err != nil {
			return nil, fmt.Errorf("读取订阅内容失败: %v", err)
		}
		return body, nil
	}

	tryAllUAs := func(transport http.RoundTripper, timeout time.Duration) ([]ProxyNode, error) {
		var lastErr error
		for _, ua := range userAgents {
			body, err := doFetchWithUA(transport, timeout, ua)
			if err != nil {
				lastErr = err
				continue
			}
			if len(bytes.TrimSpace(body)) == 0 {
				lastErr = fmt.Errorf("订阅内容为空 (%s)", ua)
				continue
			}
			nodes, parseErr := parseSubscriptionText(string(body))
			if parseErr == nil && len(nodes) > 0 {
				return nodes, nil
			}
			lastErr = parseErr
		}
		return nil, lastErr
	}

	// 1. 先尝试多 UA 自适应直连（6秒超时）
	nodes, directErr := tryAllUAs(nil, 6*time.Second)
	if directErr == nil && len(nodes) > 0 {
		return nodes, nil
	}

	// 2. 直连失败时，若本机混合代理 (10808) 在监听，尝试通过本地 SOCKS5 代理梯队拉取（10秒超时）
	socksAddr := fmt.Sprintf("127.0.0.1:%d", proxySOCKSPort)
	if conn, err := net.DialTimeout("tcp", socksAddr, 500*time.Millisecond); err == nil {
		_ = conn.Close()
		if socksURL, err := url.Parse("socks5://" + socksAddr); err == nil {
			socksTransport := &http.Transport{
				Proxy: http.ProxyURL(socksURL),
			}
			if proxyNodes, proxyErr := tryAllUAs(socksTransport, 10*time.Second); proxyErr == nil && len(proxyNodes) > 0 {
				return proxyNodes, nil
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

func cloneShallowMap(src map[string]interface{}) map[string]interface{} {
	dst := make(map[string]interface{}, len(src))
	for k, v := range src {
		dst[k] = v
	}
	return dst
}

// isProcTCPListening 通过读取 Linux /proc/net/tcp 与 /proc/net/tcp6 零连接检测端口是否处于 LISTEN(0A) 状态
// 返回 (listening, procSupported)，严禁向 redirect 透明代理端口发起裸 TCP 探测以免引发 SO_ORIGINAL_DST 自连风暴
func isProcTCPListening(port int) (bool, bool) {
	suffix := fmt.Sprintf(":%04X", port)
	supported := false
	for _, procPath := range []string{"/proc/net/tcp", "/proc/net/tcp6"} {
		data, err := os.ReadFile(procPath)
		if err != nil {
			continue
		}
		supported = true
		lines := strings.Split(string(data), "\n")
		for i := 1; i < len(lines); i++ {
			fields := strings.Fields(lines[i])
			if len(fields) >= 4 && fields[3] == "0A" && strings.HasSuffix(strings.ToUpper(fields[1]), suffix) {
				return true, true
			}
		}
	}
	return false, supported
}

// localPortOpen 探测本机端口是否有进程监听（Linux 下走 /proc/net/tcp* 零连接检查，杜绝触发 redirect-in 回环）
func localPortOpen(port int) bool {
	if listening, supported := isProcTCPListening(port); supported {
		return listening
	}
	if port == proxyTCPPort {
		return false
	}
	conn, err := net.DialTimeout("tcp", fmt.Sprintf("127.0.0.1:%d", port), 200*time.Millisecond)
	if err != nil {
		return false
	}
	_ = conn.Close()
	return true
}

func (m *proxyManager) clashAPIAlive() bool {
	client := &http.Client{Timeout: 300 * time.Millisecond}
	resp, err := client.Get(fmt.Sprintf("http://127.0.0.1:%d/version", proxyClashAPIPort))
	if err != nil {
		return false
	}
	_ = resp.Body.Close()
	return resp.StatusCode == http.StatusOK
}

func (m *proxyManager) isRunningLocked() bool {
	eng := m.effectiveEngineLocked()
	_, pidPath := m.getBinAndPIDForEngine(eng)
	pidBytes, err := os.ReadFile(pidPath)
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

func (m *proxyManager) isRunning() bool {
	m.mu.RLock()
	defer m.mu.RUnlock()
	return m.isRunningLocked()
}

func (m *proxyManager) getMemoryRSSLocked() int {
	eng := m.effectiveEngineLocked()
	_, pidPath := m.getBinAndPIDForEngine(eng)
	pidBytes, err := os.ReadFile(pidPath)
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

func (m *proxyManager) getMemoryRSS() int {
	m.mu.RLock()
	defer m.mu.RUnlock()
	return m.getMemoryRSSLocked()
}

func (m *proxyManager) stopAllCoresLocked() {
	type target struct{ pid, bin string }
	xBin, xPid := m.getBinAndPIDForEngine("xray")
	sBin, sPid := m.getBinAndPIDForEngine("singbox")
	candidates := []target{
		{xPid, xBin},
		{sPid, sBin},
		{m.proxyPID, m.proxyBin},
		{"/var/run/xray.pid", "/home/root/admin-auth/xray"},
		{"/var/run/sing-box.pid", "/home/root/admin-auth/sing-box"},
	}
	seen := make(map[string]bool)
	for _, c := range candidates {
		if c.pid == "" || c.bin == "" || c.bin == "echo" {
			continue
		}
		key := c.pid + "|" + c.bin
		if seen[key] {
			continue
		}
		seen[key] = true
		_, _ = runCmdTimeout(5*time.Second, "/sbin/start-stop-daemon", "-K", "-p", c.pid, "-x", c.bin)
		_ = os.Remove(c.pid)
	}
}

func (m *proxyManager) buildFailoverCandidatesLocked(active *ProxyNode) []*ParsedOutbound {
	if !m.state.AutoFailover || active == nil || m.state.ChainEnabled {
		return nil
	}
	mainOut, err := parseProxyLink(active.Link)
	if err != nil {
		return nil
	}
	cands := []*ParsedOutbound{mainOut}
	// 先按是否同订阅、非信息节点、且延迟健康挑选最多 7 个备选节点（总上限 8 个，严格保护 209MB 设备内存）
	var sameSub []ProxyNode
	var otherNodes []ProxyNode
	for _, n := range m.state.Nodes {
		if n.ID == active.ID || isSubscriptionInfoNode(n.Name) {
			continue
		}
		if n.SubID != "" && n.SubID == active.SubID {
			sameSub = append(sameSub, n)
		} else {
			otherNodes = append(otherNodes, n)
		}
	}
	sortByLatency := func(list []ProxyNode) {
		sort.SliceStable(list, func(i, j int) bool {
			li, lj := list[i].LatencyMS, list[j].LatencyMS
			if li > 0 && lj > 0 {
				return li < lj
			}
			if li > 0 {
				return true
			}
			if lj > 0 {
				return false
			}
			return i < j
		})
	}
	sortByLatency(sameSub)
	sortByLatency(otherNodes)

	for _, pool := range [][]ProxyNode{sameSub, otherNodes} {
		for _, n := range pool {
			if len(cands) >= 8 {
				return cands
			}
			if out, perr := parseProxyLink(n.Link); perr == nil && out != nil {
				cands = append(cands, out)
			}
		}
	}
	return cands
}

func (m *proxyManager) applyLocked() error {
	if !m.state.Enabled {
		_, _ = runCmdTimeout(10*time.Second, m.iptables, "stop")
		go trafficStats.refresh()
		m.stopAllCoresLocked()
		return nil
	}

	active := m.getActiveNodeLocked()
	if active == nil {
		_, _ = runCmdTimeout(10*time.Second, m.iptables, "stop")
		go trafficStats.refresh()
		m.stopAllCoresLocked()
		return fmt.Errorf("未选择可用代理节点")
	}

	outbound, err := parseProxyLink(active.Link)
	if err != nil {
		return err
	}

	engine := m.effectiveEngineLocked()
	if engine == "xray" && (!supportsXrayProtocol(outbound.Protocol) || outbound.XrayConfig == nil) {
		return fmt.Errorf("当前节点 [%s] 使用 %s 协议，Xray 内核不支持，请切换兼容节点或使用 sing-box 引擎", outbound.Name, strings.ToUpper(outbound.Protocol))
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
		if engine == "xray" && (!supportsXrayProtocol(chainOutbound.Protocol) || chainOutbound.XrayConfig == nil) {
			return fmt.Errorf("前置中转节点 [%s] 使用 %s 协议，Xray 内核不支持，请使用 sing-box 引擎或更换前置节点", chainOutbound.Name, strings.ToUpper(chainOutbound.Protocol))
		}
	}

	m.state.NodeName = outbound.Name
	m.state.Protocol = outbound.Protocol
	m.state.Server = outbound.Server
	m.state.Port = outbound.Port

	bypassListForConfig := m.state.BypassList
	if !m.bypassEnabled() {
		bypassListForConfig = nil
	}
	ipv6Mode := m.ipv6ModeEffective()
	// Xray 监听 IPv4 0.0.0.0:12345；若处于 Xray 引擎且策略为 proxy，安全降级为 reject 防 IPv6 流量悬空
	effectiveIPv6Mode := ipv6Mode
	if engine == "xray" && effectiveIPv6Mode == "proxy" {
		effectiveIPv6Mode = "reject"
	}

	var failoverNodes []*ParsedOutbound
	var cfg map[string]interface{}
	if engine == "singbox" {
		failoverNodes = m.buildFailoverCandidatesLocked(active)
		cfg = buildSingBoxConfigWithOptions(outbound, chainOutbound, singBoxBuildOptions{
			RoutingMode:   m.state.RoutingMode,
			BypassList:    bypassListForConfig,
			DnsTunnel:     m.dnsTunnelEnabled(),
			IPv6Mode:      effectiveIPv6Mode,
			LanProxy:      m.state.LanProxy,
			AutoFailover:  m.state.AutoFailover && len(failoverNodes) > 1,
			FailoverNodes: failoverNodes,
		})
	} else {
		cfg = buildXrayConfigWithOptions(outbound, chainOutbound, xrayBuildOptions{
			RoutingMode: m.state.RoutingMode,
			BypassList:  bypassListForConfig,
			DnsTunnel:   m.dnsTunnelEnabled(),
			IPv6Mode:    effectiveIPv6Mode,
			LanProxy:    m.state.LanProxy,
		})
	}

	cfgBytes, err := json.MarshalIndent(cfg, "", "  ")
	if err != nil {
		return err
	}

	dnsPort := proxyDNSPort
	binPath, pidPath := m.getBinAndPIDForEngine(engine)

	// 配置未变且对应引擎进程与端口均健康时复用现有实例，零闪断切换防火墙策略
	reuse := false
	if oldCfg, rerr := os.ReadFile(m.configPath); rerr == nil && bytes.Equal(oldCfg, cfgBytes) {
		if m.isRunningLocked() && localPortOpen(proxyTCPPort) && localPortOpen(dnsPort) {
			reuse = true
		}
	}

	if !reuse {
		if err := writeFileAtomic(m.configPath, cfgBytes, 0600); err != nil {
			return fmt.Errorf("写入配置失败: %v", err)
		}

		// 先彻底关闭所有代理核心实例，严防 209MB 内存设备双实例驻留触发 OOM 或端口争抢
		m.stopAllCoresLocked()
		time.Sleep(250 * time.Millisecond)

		startCtx, startCancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer startCancel()
		startCmd := exec.CommandContext(startCtx, "/sbin/start-stop-daemon", "-S", "-b", "-m", "-p", pidPath, "-x", binPath, "--", "run", "-c", m.configPath)
		if engine == "singbox" {
			startCmd.Env = append(os.Environ(),
				"GOGC=20",
				"GOMEMLIMIT=48MiB",
				"GOMAXPROCS=2",
				"GODEBUG=madvdontneed=1",
			)
		} else {
			startCmd.Env = append(os.Environ(),
				"GOGC=20",
				"GOMEMLIMIT=36MiB",
				"GOMAXPROCS=2",
				"GODEBUG=madvdontneed=1",
				"XRAY_RAY_BUFFER_SIZE=4",
				"XRAY_BUF_POOL_SIZE=64",
			)
		}
		if err := startCmd.Run(); err != nil {
			return fmt.Errorf("启动 %s 进程失败: %v", engine, err)
		}
	}

	// 等透明 TCP 入口与 DNS 入口就绪后再下发 iptables 重定向（最长 8s，若进程早退 1s 后即快速失败释放全局锁）
	ready := false
	for i := 0; i < 32; i++ {
		time.Sleep(250 * time.Millisecond)
		if localPortOpen(proxyTCPPort) && localPortOpen(dnsPort) {
			ready = true
			break
		}
		if !reuse && i >= 4 && !m.isRunningLocked() {
			break
		}
	}
	if !ready {
		if !reuse {
			m.stopAllCoresLocked()
		}
		return fmt.Errorf("%s 启动后未在指定端口监听", engine)
	}

	serverIP, serverIPv6 := m.collectBypassIPsWithModeLocked(outbound, chainOutbound, failoverNodes, effectiveIPv6Mode)
	args := m.iptablesArgsWithIPv6AndModeLocked(serverIP, serverIPv6, effectiveIPv6Mode)

	iptCtx, iptCancel := context.WithTimeout(context.Background(), 15*time.Second)
	iptErr := exec.CommandContext(iptCtx, m.iptables, args...).Run()
	iptCancel()
	if iptErr != nil {
		stopCtx, stopCancel := context.WithTimeout(context.Background(), 10*time.Second)
		_ = exec.CommandContext(stopCtx, m.iptables, "stop").Run()
		stopCancel()
		m.stopAllCoresLocked()
		return fmt.Errorf("启用透明代理 iptables 规则失败: %v", iptErr)
	}
	m.lastBypassIPs = serverIP
	m.lastBypassIPv6s = serverIPv6
	m.lastIPSync = time.Now()
	go trafficStats.refresh()
	if extrasManager != nil {
		go extrasManager.syncLED()
	}

	m.lastError = ""
	return nil
}

func (m *proxyManager) collectBypassIPsLocked(outbound, chainOutbound *ParsedOutbound, failoverNodes []*ParsedOutbound) (string, string) {
	return m.collectBypassIPsWithModeLocked(outbound, chainOutbound, failoverNodes, m.ipv6ModeEffective())
}

func (m *proxyManager) collectBypassIPsWithModeLocked(outbound, chainOutbound *ParsedOutbound, failoverNodes []*ParsedOutbound, ipv6Mode string) (string, string) {
	v4Lists := []string{resolveServerIPs(outbound.Server)}
	v6Lists := []string{}
	needV6 := ipv6Mode == "proxy"
	if needV6 {
		v6Lists = append(v6Lists, resolveServerIPv6s(outbound.Server))
	}
	if chainOutbound != nil && chainOutbound.Server != "" {
		v4Lists = append(v4Lists, resolveServerIPs(chainOutbound.Server))
		if needV6 {
			v6Lists = append(v6Lists, resolveServerIPv6s(chainOutbound.Server))
		}
	}
	for _, cand := range failoverNodes {
		if cand != nil && cand.Server != "" {
			v4Lists = append(v4Lists, resolveServerIPs(cand.Server))
			if needV6 {
				v6Lists = append(v6Lists, resolveServerIPv6s(cand.Server))
			}
		}
	}
	return mergeServerIPStrings(v4Lists...), mergeServerIPStrings(v6Lists...)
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
		return ""
	}
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	ips, err := (&net.Resolver{}).LookupIP(ctx, "ip4", server)
	if err != nil || len(ips) == 0 {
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
	sort.Strings(ipStrs)
	return strings.Join(ipStrs, " ")
}

func resolveServerIPv6s(server string) string {
	server = strings.TrimSpace(server)
	if server == "" {
		return ""
	}
	if ip := net.ParseIP(server); ip != nil {
		if ip.To4() == nil {
			return ip.String()
		}
		return ""
	}
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	ips, err := (&net.Resolver{}).LookupIP(ctx, "ip6", server)
	if err != nil || len(ips) == 0 {
		return ""
	}
	seen := make(map[string]bool)
	var ipStrs []string
	for _, ip := range ips {
		if ip.To4() == nil {
			s := ip.String()
			if !seen[s] {
				seen[s] = true
				ipStrs = append(ipStrs, s)
			}
		}
	}
	if len(ipStrs) == 0 {
		return ""
	}
	sort.Strings(ipStrs)
	return strings.Join(ipStrs, " ")
}

// iptablesArgsLocked 构造当前代理防火墙参数
func (m *proxyManager) iptablesArgsLocked(serverIP string) []string {
	return m.iptablesArgsWithIPv6Locked(serverIP, m.lastBypassIPv6s)
}

func (m *proxyManager) iptablesArgsWithIPv6Locked(serverIP, serverIPv6 string) []string {
	return m.iptablesArgsWithIPv6AndModeLocked(serverIP, serverIPv6, m.ipv6ModeEffective())
}

func (m *proxyManager) iptablesArgsWithIPv6AndModeLocked(serverIP, serverIPv6, ipv6ModeArg string) []string {
	if ipv6ModeArg == "" {
		ipv6ModeArg = m.ipv6ModeEffective()
	}
	ipv6UDPReject := "0"
	if (ipv6ModeArg == "reject" || ipv6ModeArg == "proxy") && m.ipv6UDPBlocked() {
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
	return []string{"start", serverIP, strconv.Itoa(proxyDNSPort), ipv6ModeArg, ipv6UDPReject, quicReject, udpStrict, serverIPv6}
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
	sort.Strings(out)
	return strings.Join(out, " ")
}

// ensureIptablesLinked 在网卡重连事件后检查 AIR_PROXY 规则是否被系统网络服务覆盖，缺失则自愈补齐
func (m *proxyManager) ensureIptablesLinked() {
	m.mu.Lock()
	defer m.mu.Unlock()
	if !m.state.Enabled || m.getActiveNodeLocked() == nil || !m.isRunningLocked() {
		return
	}
	if _, err := runCmdTimeout(6*time.Second, "iptables", "-w", "5", "-t", "nat", "-C", "PREROUTING", "-i", "tether", "-j", "AIR_PROXY"); err == nil {
		return
	}
	active := m.getActiveNodeLocked()
	server := m.state.Server
	if server == "" && active != nil {
		server = active.Server
	}
	if server == "" {
		return
	}
	eng := m.effectiveEngineLocked()
	effIPv6Mode := m.ipv6ModeEffective()
	if eng == "xray" && effIPv6Mode == "proxy" {
		effIPv6Mode = "reject"
	}
	serverIP := resolveServerIPs(server)
	serverIPv6 := ""
	if effIPv6Mode == "proxy" {
		serverIPv6 = resolveServerIPv6s(server)
	}
	seenSrv := map[string]bool{server: true}
	var extraServers []string
	if m.state.ChainEnabled && m.state.ChainNodeID != "" {
		if cn := m.findNodeByIDLocked(m.state.ChainNodeID); cn != nil && cn.Server != "" {
			extraServers = append(extraServers, cn.Server)
		}
	}
	if eng == "singbox" && m.state.AutoFailover && active != nil {
		for _, cand := range m.buildFailoverCandidatesLocked(active) {
			if cand != nil && cand.Server != "" {
				extraServers = append(extraServers, cand.Server)
			}
		}
	}
	for _, es := range extraServers {
		if seenSrv[es] {
			continue
		}
		seenSrv[es] = true
		serverIP = mergeServerIPStrings(serverIP, resolveServerIPs(es))
		if effIPv6Mode == "proxy" {
			serverIPv6 = mergeServerIPStrings(serverIPv6, resolveServerIPv6s(es))
		}
	}
	args := m.iptablesArgsWithIPv6AndModeLocked(serverIP, serverIPv6, effIPv6Mode)
	if _, err := runCmdTimeout(15*time.Second, m.iptables, args...); err == nil {
		m.lastBypassIPs = serverIP
		m.lastBypassIPv6s = serverIPv6
		m.lastIPSync = time.Now()
		log.Printf("[NetlinkBridge] Detected missing AIR_PROXY iptables rule, re-applied successfully")
	}
}

// syncBypassIPsIfNeeded 定期检查节点域名是否发生 IP 漂移，若变化则刷新白名单并重载当前代理内核。
// resolveServerIPs 与 mergeServerIPStrings 均会稳定排序去重，彻底消除多 IP CDN 域名的误判重启。
func (m *proxyManager) syncBypassIPsIfNeeded() {
	m.mu.RLock()
	enabled := m.state.Enabled
	server := m.state.Server
	chainEnabled := m.state.ChainEnabled
	chainNodeID := m.state.ChainNodeID
	autoFailover := m.state.AutoFailover
	lastIPs := m.lastBypassIPs
	lastSync := m.lastIPSync
	running := m.isRunningLocked()
	eng := m.effectiveEngineLocked()
	effIPv6Mode := m.ipv6ModeEffective()
	if eng == "xray" && effIPv6Mode == "proxy" {
		effIPv6Mode = "reject"
	}
	var extraServers []string
	if chainEnabled && chainNodeID != "" {
		if cn := m.findNodeByIDLocked(chainNodeID); cn != nil && cn.Server != "" {
			extraServers = append(extraServers, cn.Server)
		}
	}
	if eng == "singbox" && autoFailover {
		if active := m.getActiveNodeLocked(); active != nil {
			for _, cand := range m.buildFailoverCandidatesLocked(active) {
				if cand != nil && cand.Server != "" && cand.Server != server {
					extraServers = append(extraServers, cand.Server)
				}
			}
		}
	}
	m.mu.RUnlock()

	if !enabled || !running || server == "" || (net.ParseIP(server) != nil && len(extraServers) == 0) {
		return
	}
	if time.Since(lastSync) < 60*time.Second {
		return
	}
	newIPs := resolveServerIPs(server)
	newIPv6s := ""
	needV6 := effIPv6Mode == "proxy"
	if needV6 {
		newIPv6s = resolveServerIPv6s(server)
	}
	seenSrv := map[string]bool{server: true}
	for _, es := range extraServers {
		if seenSrv[es] {
			continue
		}
		seenSrv[es] = true
		newIPs = mergeServerIPStrings(newIPs, resolveServerIPs(es))
		if needV6 {
			newIPv6s = mergeServerIPStrings(newIPv6s, resolveServerIPv6s(es))
		}
	}

	m.mu.Lock()
	defer m.mu.Unlock()
	m.lastIPSync = time.Now()
	if !m.state.Enabled || !m.isRunningLocked() || m.state.Server != server {
		return
	}
	if newIPs == "" || newIPs == server || (newIPs == lastIPs && newIPv6s == m.lastBypassIPv6s) || (newIPs == m.lastBypassIPs && newIPv6s == m.lastBypassIPv6s) {
		return
	}
	curMode := m.ipv6ModeEffective()
	curEng := m.effectiveEngineLocked()
	if curEng == "xray" && curMode == "proxy" {
		curMode = "reject"
	}
	args := m.iptablesArgsWithIPv6AndModeLocked(newIPs, newIPv6s, curMode)
	iptCtx, iptCancel := context.WithTimeout(context.Background(), 15*time.Second)
	iptErr := exec.CommandContext(iptCtx, m.iptables, args...).Run()
	iptCancel()
	if iptErr == nil {
		log.Printf("[Proxy-DNS] 检测到节点域名 %s IP 漂移 (%s -> %s)，已零断流刷新 AIR_PROXY 白名单", server, m.lastBypassIPs, newIPs)
		m.lastBypassIPs = newIPs
		m.lastBypassIPv6s = newIPv6s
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
	id        string
	node      ProxyNode
	latency   int
	tcpMS     int
	delayType string
	err       error
}

func (m *proxyManager) hasRealSingBoxBinary() bool {
	return m.hasBinaryForEngine("singbox")
}

func reserveLoopbackPort() (int, error) {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return 0, err
	}
	addr := ln.Addr().(*net.TCPAddr)
	port := addr.Port
	_ = ln.Close()
	return port, nil
}

// probeRealHTTPDelays 启动受控零入站临时 sing-box 实例，通过内置 Clash API 对多协议节点执行真 HTTP 204 穿透延迟测试。
// 每次最多分批 20 个节点、并发 4 路，确保 209MB 内存路由器绝不 OOM 且准确过滤“TCP 通但节点已失效/被墙”的假绿节点。
func (m *proxyManager) probeRealHTTPDelays(nodes []ProxyNode) map[string]int {
	res := make(map[string]int, len(nodes))
	bin := m.getBinForEngine("singbox")
	if !m.hasBinaryForEngine("singbox") || len(nodes) == 0 {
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
		if err != nil || out == nil {
			res[n.ID] = -1
			continue
		}
		valid = append(valid, candItem{node: n, out: out})
	}
	if len(valid) == 0 {
		return res
	}

	const batchSize = 20
	for start := 0; start < len(valid); start += batchSize {
		end := start + batchSize
		if end > len(valid) {
			end = len(valid)
		}
		batch := valid[start:end]

		port, err := reserveLoopbackPort()
		if err != nil {
			for _, item := range batch {
				res[item.node.ID] = -1
			}
			continue
		}

		cands := make([]*ParsedOutbound, len(batch))
		for i, item := range batch {
			cands[i] = item.out
		}
		cfg := buildSingBoxDelayTestConfig(port, cands)
		cfgBytes, err := json.Marshal(cfg)
		if err != nil {
			for _, item := range batch {
				res[item.node.ID] = -1
			}
			continue
		}

		tmpCfg, err := os.CreateTemp("", "singbox-delay-*.json")
		if err != nil {
			for _, item := range batch {
				res[item.node.ID] = -1
			}
			continue
		}
		tmpPath := tmpCfg.Name()
		_, _ = tmpCfg.Write(cfgBytes)
		_ = tmpCfg.Close()

		ctx, cancel := context.WithTimeout(context.Background(), 25*time.Second)
		cmd := exec.CommandContext(ctx, bin, "run", "-c", tmpPath)
		cmd.Env = append(os.Environ(),
			"GOGC=20",
			"GOMEMLIMIT=28MiB",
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

		httpClient := &http.Client{Timeout: 4 * time.Second}
		apiBase := fmt.Sprintf("http://127.0.0.1:%d", port)
		apiReady := false
		for i := 0; i < 45; i++ {
			r, gerr := httpClient.Get(apiBase + "/version")
			if gerr == nil {
				_ = r.Body.Close()
				if r.StatusCode == http.StatusOK {
					apiReady = true
					break
				}
			}
			time.Sleep(100 * time.Millisecond)
		}

		if apiReady {
			sem := make(chan struct{}, 8)
			var wg sync.WaitGroup
			var mu sync.Mutex
			for idx, item := range batch {
				wg.Add(1)
				go func(tagIdx int, nodeID string) {
					defer wg.Done()
					sem <- struct{}{}
					defer func() { <-sem }()

					tag := fmt.Sprintf("t-%d", tagIdx)
					reqURL := fmt.Sprintf("%s/proxies/%s/delay?timeout=3000&url=%s", apiBase, url.PathEscape(tag), url.QueryEscape(probeHTTP204URL))
					r, gerr := httpClient.Get(reqURL)
					delayVal := -1
					if gerr == nil {
						var payload struct {
							Delay int `json:"delay"`
						}
						if r.StatusCode == http.StatusOK && json.NewDecoder(r.Body).Decode(&payload) == nil && payload.Delay > 0 {
							delayVal = payload.Delay
						}
						_ = r.Body.Close()
					}
					mu.Lock()
					res[nodeID] = delayVal
					mu.Unlock()
				}(idx, item.node.ID)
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

// batchTestLatencyWithMode 支持真实 HTTP 204 穿透 ("real") 与轻量 TCP 握手 ("tcp")，自动按指定/当前引擎调度真穿透探测
func (m *proxyManager) batchTestLatency(nodes []ProxyNode) []nodePingResult {
	return m.batchTestLatencyWithMode(nodes, "")
}

func (m *proxyManager) batchTestLatencyWithMode(nodes []ProxyNode, mode string) []nodePingResult {
	m.mu.RLock()
	eng := m.effectiveEngineLocked()
	m.mu.RUnlock()
	return m.batchTestLatencyWithEngine(nodes, mode, eng)
}

func (m *proxyManager) batchTestLatencyWithEngine(nodes []ProxyNode, mode, engine string) []nodePingResult {
	targetEngine := normalizeEngineName(engine)
	if targetEngine == "" {
		m.mu.RLock()
		targetEngine = m.effectiveEngineLocked()
		m.mu.RUnlock()
	}

	// 先做受控并发 TCP 握手测试作为网络参考基线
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
	tcpMap := make(map[string]int, len(nodes))
	tcpErrMap := make(map[string]error, len(nodes))
	var tcpMu sync.Mutex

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
			tcpMu.Lock()
			if err != nil {
				tcpMap[node.ID] = -1
				tcpErrMap[node.ID] = err
			} else {
				tcpMap[node.ID] = lat
			}
			tcpMu.Unlock()
		}(n)
	}
	wg.Wait()

	hasBin := m.hasBinaryForEngine(targetEngine)
	useReal := mode == "real" || (mode == "" && hasBin)
	var realMap map[string]int
	if useReal && hasBin {
		realCandidates := make([]ProxyNode, 0, len(nodes))
		for _, n := range nodes {
			if n.Link == "" {
				continue
			}
			if targetEngine == "xray" {
				if supportsXrayProtocol(n.Protocol) && tcpMap[n.ID] >= 0 {
					realCandidates = append(realCandidates, n)
				}
			} else {
				if tcpMap[n.ID] >= 0 || n.Protocol == "hysteria2" {
					realCandidates = append(realCandidates, n)
				}
			}
		}
		if len(realCandidates) > 0 {
			if targetEngine == "xray" {
				realMap = m.probeRealHTTPDelaysXray(realCandidates)
			} else {
				realMap = m.probeRealHTTPDelays(realCandidates)
			}
		}
	} else {
		useReal = false
	}

	resList := make([]nodePingResult, 0, len(nodes))
	for _, n := range nodes {
		tLat := tcpMap[n.ID]
		r := nodePingResult{
			id:    n.ID,
			node:  n,
			tcpMS: tLat,
		}
		if targetEngine == "xray" && !supportsXrayProtocol(n.Protocol) {
			r.latency = -1
			r.delayType = "unsupported"
			r.err = fmt.Errorf("Xray 不支持 %s 协议，请使用 sing-box 引擎", strings.ToUpper(n.Protocol))
			resList = append(resList, r)
			continue
		}
		if useReal {
			if realVal, ok := realMap[n.ID]; ok && realVal > 0 {
				r.latency = realVal
				r.delayType = "http"
			} else {
				r.latency = -1
				r.delayType = "fail"
				r.err = fmt.Errorf("真穿透探测超时或被阻断")
			}
		} else {
			if tcpErrMap[n.ID] != nil {
				r.latency = -1
				r.delayType = "fail"
				r.err = tcpErrMap[n.ID]
			} else {
				r.latency = tLat
				r.delayType = "tcp"
			}
		}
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
	running := m.isRunningLocked()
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
		if !m.state.Enabled || m.getActiveNodeLocked() == nil || m.isRunningLocked() {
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
	idleSkip := 0
	for range ticker.C {
		if systemManager == nil || !systemManager.shouldPauseAllPolling() {
			if isWebUIActive(30 * time.Second) {
				idleSkip = 0
				m.sampleSpeed()
			} else {
				idleSkip++
				if idleSkip >= 5 {
					idleSkip = 0
					m.sampleSpeed()
				}
			}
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
	serverHost := m.effectiveTrafficServerLocked()
	cachedBypassIPs := m.lastBypassIPs
	m.mu.RUnlock()

	if proxyEnabled && m.isRunning() {
		proxyRx, proxyTx = readIptablesProxyBytes(m.iptables, serverHost, cachedBypassIPs)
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

func (m *proxyManager) effectiveTrafficServerLocked() string {
	if m.state.ChainEnabled && m.state.ChainNodeID != "" {
		if cn := m.findNodeByIDLocked(m.state.ChainNodeID); cn != nil && cn.Server != "" {
			return cn.Server
		}
	}
	return m.state.Server
}

func (m *proxyManager) getRealProxyBytes() (rx uint64, tx uint64) {
	m.mu.RLock()
	serverHost := m.effectiveTrafficServerLocked()
	cachedBypassIPs := m.lastBypassIPs
	enabled := m.state.Enabled
	iptables := m.iptables
	m.mu.RUnlock()
	if !enabled || !m.isRunning() {
		return 0, 0
	}
	return readIptablesProxyBytes(iptables, serverHost, cachedBypassIPs)
}

func readIptablesProxyBytes(iptablesPath string, serverHost string, cachedBypassIPs string) (rx uint64, tx uint64) {
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	out, err := exec.CommandContext(ctx, "iptables", "-w", "3", "-t", "filter", "-L", "AIR_PROXY_STATS", "-v", "-n", "-x").Output()
	if err != nil {
		return 0, 0
	}
	lines := strings.Split(string(out), "\n")
	var ipRx, ipTx uint64
	var foundIPRule bool
	var portRx, portTx uint64

	// 优先复用已缓存的代理节点 IPv4 列表，避免每次采样都做无超时同步 DNS 查询阻塞循环
	matchTargets := make(map[string]bool)
	for _, tok := range strings.Fields(cachedBypassIPs) {
		if ip := net.ParseIP(tok); ip != nil && ip.To4() != nil {
			matchTargets[ip.String()] = true
		}
	}
	if serverHost != "" {
		matchTargets[serverHost] = true
		if ip := net.ParseIP(serverHost); ip != nil {
			matchTargets[ip.String()] = true
		} else if len(matchTargets) <= 1 {
			dnsCtx, dnsCancel := context.WithTimeout(context.Background(), 1500*time.Millisecond)
			if addrs, derr := net.DefaultResolver.LookupIPAddr(dnsCtx, serverHost); derr == nil {
				for _, a := range addrs {
					if v4 := a.IP.To4(); v4 != nil {
						matchTargets[v4.String()] = true
					}
				}
			}
			dnsCancel()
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

		// 核心判定：识别针对外部具体代理节点 IP 的 RETURN/ACCEPT 规则（过滤掉通配 0.0.0.0/0 与端口规则）
		if (target == "RETURN" || target == "ACCEPT") && !strings.Contains(l, "12345") {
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
		_, _ = runCmdTimeout(5*time.Second, "pkill", "vnstatd")
		_ = os.Remove("/var/lib/vnstat/vnstat.db")
		_ = os.Remove("/var/lib/vnstat/sipa_eth0")
		// 重新拉起 vnstatd 初始化空白库
		go func() {
			time.Sleep(500 * time.Millisecond)
			_, _ = runCmdTimeout(5*time.Second, "/webui/vnstatd", "-d")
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
		running := m.isRunningLocked()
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
	case "/diag":
		if r.Method != http.MethodGet {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		m.handleDiagHTTP(w, r)
		return
	case "/logs":
		if r.Method != http.MethodGet {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		m.handleLogsHTTP(w, r)
		return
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
		eng := m.effectiveEngineLocked()
		running := m.isRunningLocked()
		rss := 0
		if running {
			rss = m.getMemoryRSSLocked()
		}
		coreName := "xray"
		coreVer := "Xray-core"
		memLimitMB := 60
		if eng == "singbox" {
			coreName = "sing-box"
			coreVer = "1.13.21"
			memLimitMB = 70
		}
		xrayInstalled := m.hasBinaryForEngine("xray")
		singboxInstalled := m.hasBinaryForEngine("singbox")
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
		protoCounts := make(map[string]int)
		for _, n := range m.state.Nodes {
			if n.Protocol != "" {
				protoCounts[n.Protocol]++
			}
		}
		for i := range subsCopy {
			cnt := 0
			subProtos := make(map[string]int)
			for _, n := range m.state.Nodes {
				if n.Source == "subscription" && (n.SubID == subsCopy[i].ID || (n.SubID == "" && n.SubURL == subsCopy[i].URL)) {
					cnt++
					if n.Protocol != "" {
						subProtos[n.Protocol]++
					}
				}
			}
			subsCopy[i].NodeCount = cnt
			subsCopy[i].Protocols = subProtos
		}

		chainNodeName := ""
		if m.state.ChainNodeID != "" {
			if cn := m.findNodeByIDLocked(m.state.ChainNodeID); cn != nil {
				chainNodeName = cn.Name
			}
		}

		status := proxyStatus{
			Engine:           eng,
			CoreName:         coreName,
			CoreVersion:      coreVer,
			MemoryLimitMB:    memLimitMB,
			XrayInstalled:    xrayInstalled,
			SingBoxInstalled: singboxInstalled,
			Enabled:          m.state.Enabled,
			Running:          running,
			RoutingMode:      mode,
			ActiveNodeID:     m.state.ActiveNodeID,
			Nodes:            m.state.Nodes,
			BypassList:       bypassList,
			BypassEnabled:    m.bypassEnabled(),
			Subscriptions:    subsCopy,
			SubURL:           m.state.SubURL,
			SubUpdatedAt:     subUpdated,
			AutoSelectBest:   m.autoSelectBestEnabled(),
			NodeName:         m.state.NodeName,
			Protocol:         m.state.Protocol,
			Server:           m.state.Server,
			Port:             m.state.Port,
			NodeLink:         m.state.NodeLink,
			MemoryRSSKB:      rss,
			QuicBlock:        m.state.QuicBlock,
			IPv6Mode:         m.ipv6ModeEffective(),
			IPv6UDPBlock:     m.ipv6UDPBlocked(),
			UDPStrict:        m.udpStrictEnabled(),
			DnsTunnel:        m.dnsTunnelEnabled(),
			IPv6Reject:       m.ipv6RejectEnabled(),
			LanProxy:         m.state.LanProxy,
			AutoFailover:     m.state.AutoFailover,
			ChainEnabled:     m.state.ChainEnabled,
			ChainNodeID:      m.state.ChainNodeID,
			ChainNodeName:    chainNodeName,
			ProtocolCounts:   protoCounts,
			LastError:        m.lastError,
			UpdatedAt:        m.state.UpdatedAt.Format(time.RFC3339),
		}
		if active != nil {
			status.LatencyMS = active.LatencyMS
		}
		m.mu.RUnlock()
		_ = json.NewEncoder(w).Encode(status)

	case "/engine":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			Engine  string `json:"engine"`
			Enable  *bool  `json:"enable"` // 可选：切换内核后是否顺便开启代理开关
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeProxyJSONError(w, 400, "Invalid JSON")
			return
		}
		normEng := normalizeEngineName(req.Engine)
		if normEng == "" {
			writeProxyJSONError(w, 400, "无效的引擎类型，支持 xray 或 singbox")
			return
		}

		m.mu.Lock()
		prevEngine := m.effectiveEngineLocked()
		prevEnabled := m.state.Enabled
		targetEnable := prevEnabled
		if req.Enable != nil {
			targetEnable = *req.Enable
		}
		if targetEnable {
			active := m.getActiveNodeLocked()
			if active == nil {
				m.mu.Unlock()
				writeProxyJSONError(w, 400, "未选择可用代理节点，无法启动")
				return
			}
			if normEng == "xray" && !supportsXrayProtocol(active.Protocol) {
				m.mu.Unlock()
				writeProxyJSONError(w, 400, fmt.Sprintf("当前活动节点 [%s] (%s) 不支持 Xray 内核，请先选中 VLESS/VMess/Trojan/SS 节点再切换到 Xray", active.Name, strings.ToUpper(active.Protocol)))
				return
			}
		}

		m.state.Engine = normEng
		if req.Enable != nil {
			m.state.Enabled = *req.Enable
		}
		var applyErr error
		if m.state.Enabled || prevEnabled {
			if applyErr = m.applyLocked(); applyErr != nil {
				// 切换新内核失败时自动回滚，防止断网！
				m.lastError = applyErr.Error()
				m.state.Engine = prevEngine
				m.state.Enabled = prevEnabled
				if prevEnabled {
					_ = m.applyLocked()
				}
			} else {
				m.lastError = ""
			}
		}
		_ = m.saveState()
		effEngine := m.effectiveEngineLocked()
		effEnabled := m.state.Enabled
		m.mu.Unlock()

		if applyErr != nil {
			writeProxyJSONError(w, 500, fmt.Sprintf("切换代理引擎失败（已安全回滚至 %s）: %v", prevEngine, applyErr))
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":      true,
			"engine":  effEngine,
			"enabled": effEnabled,
		})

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

	case "/udp", "/policy":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			QuicBlock    *bool           `json:"quic_block"`
			IPv6Mode     *string         `json:"ipv6_mode"`   // "proxy" | "reject" | "direct"
			IPv6Reject   json.RawMessage `json:"ipv6_reject"` // 兼容老字段：布尔值 = 显式设置；null = 清除显式设置，回到默认（拒止）
			IPv6UDPBlock *bool           `json:"ipv6_udp_block"`
			UDPStrict    *bool           `json:"udp_strict"`
			DnsTunnel    *bool           `json:"dns_tunnel"`
			LanProxy     *bool           `json:"lan_proxy"`
			AutoFailover *bool           `json:"auto_failover"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			writeProxyJSONError(w, 400, "无效的请求参数")
			return
		}
		if req.QuicBlock == nil && req.IPv6Mode == nil && len(req.IPv6Reject) == 0 && req.IPv6UDPBlock == nil && req.UDPStrict == nil && req.DnsTunnel == nil && req.LanProxy == nil && req.AutoFailover == nil {
			writeProxyJSONError(w, 400, "缺少参数")
			return
		}
		if req.IPv6Mode != nil {
			modeVal := strings.ToLower(strings.TrimSpace(*req.IPv6Mode))
			if modeVal != "proxy" && modeVal != "reject" && modeVal != "direct" {
				writeProxyJSONError(w, 400, "ipv6_mode 需为 proxy、reject 或 direct")
				return
			}
		}

		m.mu.Lock()
		if req.QuicBlock != nil {
			m.state.QuicBlock = *req.QuicBlock
		}
		if len(req.IPv6Reject) > 0 {
			if string(req.IPv6Reject) == "null" {
				m.state.IPv6Reject = nil
				m.state.IPv6Mode = "reject"
			} else {
				var v bool
				if uerr := json.Unmarshal(req.IPv6Reject, &v); uerr != nil {
					m.mu.Unlock()
					writeProxyJSONError(w, 400, "ipv6_reject 需为布尔值或 null")
					return
				}
				m.state.IPv6Reject = &v
				if v {
					m.state.IPv6Mode = "reject"
				} else {
					m.state.IPv6Mode = "direct"
				}
			}
		}
		if req.IPv6Mode != nil {
			modeVal := strings.ToLower(strings.TrimSpace(*req.IPv6Mode))
			m.state.IPv6Mode = modeVal
			rej := modeVal == "reject"
			m.state.IPv6Reject = &rej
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
		if req.LanProxy != nil {
			m.state.LanProxy = *req.LanProxy
		}
		if req.AutoFailover != nil {
			m.state.AutoFailover = *req.AutoFailover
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
		effIPv6Mode := m.ipv6ModeEffective()
		effIPv6Reject := m.ipv6RejectEnabled()
		effIPv6UDP := m.ipv6UDPBlocked()
		effUDPStrict := m.udpStrictEnabled()
		effDnsTunnel := m.dnsTunnelEnabled()
		effQuic := m.state.QuicBlock
		effLan := m.state.LanProxy
		effFailover := m.state.AutoFailover
		m.mu.Unlock()

		if err != nil {
			writeProxyJSONError(w, 500, fmt.Sprintf("更新代理策略失败: %v", err))
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":             true,
			"quic_block":     effQuic,
			"ipv6_mode":      effIPv6Mode,
			"ipv6_reject":    effIPv6Reject,
			"ipv6_udp_block": effIPv6UDP,
			"udp_strict":     effUDPStrict,
			"dns_tunnel":     effDnsTunnel,
			"lan_proxy":      effLan,
			"auto_failover":  effFailover,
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
			ID     string `json:"id"`
			Mode   string `json:"mode"`   // "" (auto), "real", "tcp"
			Engine string `json:"engine"` // "" (当前引擎), "xray", "singbox"
		}
		_ = json.NewDecoder(r.Body).Decode(&req)

		m.mu.RLock()
		targetEngine := normalizeEngineName(req.Engine)
		if targetEngine == "" {
			targetEngine = m.effectiveEngineLocked()
		}
		targetID := req.ID
		if targetID == "" {
			targetID = m.state.ActiveNodeID
		}
		var targetNode *ProxyNode
		for _, n := range m.state.Nodes {
			if n.ID == targetID {
				nc := n
				targetNode = &nc
				break
			}
		}
		targetServer := m.state.Server
		targetPort := m.state.Port
		if targetNode != nil {
			targetServer = targetNode.Server
			targetPort = targetNode.Port
		}
		m.mu.RUnlock()

		mode := strings.ToLower(strings.TrimSpace(req.Mode))
		if targetNode != nil && targetEngine == "xray" && !supportsXrayProtocol(targetNode.Protocol) {
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":         false,
				"id":         targetID,
				"latency_ms": -1,
				"delay_type": "unsupported",
				"engine":     targetEngine,
				"error":      fmt.Sprintf("Xray 内核不支持 %s 协议，请切换至 sing-box 代理页面测试或使用", strings.ToUpper(targetNode.Protocol)),
			})
			return
		}
		if targetNode != nil && targetNode.Link != "" && mode != "tcp" && m.hasBinaryForEngine(targetEngine) {
			res := m.batchTestLatencyWithEngine([]ProxyNode{*targetNode}, "real", targetEngine)
			if len(res) == 1 {
				rItem := res[0]
				m.mu.Lock()
				for i := range m.state.Nodes {
					if m.state.Nodes[i].ID == targetID {
						m.state.Nodes[i].LatencyMS = rItem.latency
						m.state.Nodes[i].TCPMS = rItem.tcpMS
						m.state.Nodes[i].DelayType = rItem.delayType
						break
					}
				}
				_ = m.saveState()
				m.mu.Unlock()
				if rItem.err != nil {
					_ = json.NewEncoder(w).Encode(map[string]interface{}{
						"ok":         false,
						"id":         targetID,
						"engine":     targetEngine,
						"latency_ms": -1,
						"tcp_ms":     rItem.tcpMS,
						"delay_type": rItem.delayType,
						"error":      fmt.Sprintf("%s 真穿透失败 (TCP %dms): %v", targetEngine, rItem.tcpMS, rItem.err),
					})
					return
				}
				_ = json.NewEncoder(w).Encode(map[string]interface{}{
					"ok":         true,
					"id":         targetID,
					"engine":     targetEngine,
					"latency_ms": rItem.latency,
					"tcp_ms":     rItem.tcpMS,
					"delay_type": rItem.delayType,
				})
				return
			}
		}

		latency, err := m.testLatency(targetServer, targetPort)
		if err != nil {
			m.mu.Lock()
			for i := range m.state.Nodes {
				if m.state.Nodes[i].ID == targetID {
					m.state.Nodes[i].LatencyMS = -1
					m.state.Nodes[i].TCPMS = -1
					m.state.Nodes[i].DelayType = "fail"
					break
				}
			}
			_ = m.saveState()
			m.mu.Unlock()
			_ = json.NewEncoder(w).Encode(map[string]interface{}{"ok": false, "error": err.Error(), "delay_type": "fail", "engine": targetEngine})
			return
		}

		m.mu.Lock()
		for i := range m.state.Nodes {
			if m.state.Nodes[i].ID == targetID {
				m.state.Nodes[i].LatencyMS = latency
				m.state.Nodes[i].TCPMS = latency
				m.state.Nodes[i].DelayType = "tcp"
				break
			}
		}
		_ = m.saveState()
		m.mu.Unlock()

		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":         true,
			"id":         targetID,
			"engine":     targetEngine,
			"latency_ms": latency,
			"tcp_ms":     latency,
			"delay_type": "tcp",
		})

	case "/test-all":
		if r.Method != "POST" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		var req struct {
			Mode   string `json:"mode"`   // "" (auto), "real", "tcp"
			Engine string `json:"engine"` // "" (当前引擎), "xray", "singbox"
		}
		_ = json.NewDecoder(r.Body).Decode(&req)
		mode := strings.ToLower(strings.TrimSpace(req.Mode))

		m.mu.RLock()
		targetEngine := normalizeEngineName(req.Engine)
		if targetEngine == "" {
			targetEngine = m.effectiveEngineLocked()
		}
		nodesCopy := make([]ProxyNode, len(m.state.Nodes))
		copy(nodesCopy, m.state.Nodes)
		m.mu.RUnlock()

		pingResults := m.batchTestLatencyWithEngine(nodesCopy, mode, targetEngine)
		results := make(map[string]interface{}, len(pingResults))
		details := make(map[string]map[string]interface{}, len(pingResults))
		m.mu.Lock()
		for _, res := range pingResults {
			lat := -1
			if res.err == nil {
				lat = res.latency
			}
			results[res.id] = lat
			details[res.id] = map[string]interface{}{
				"latency_ms": lat,
				"tcp_ms":     res.tcpMS,
				"delay_type": res.delayType,
			}
			for i := range m.state.Nodes {
				if m.state.Nodes[i].ID == res.id {
					m.state.Nodes[i].LatencyMS = lat
					m.state.Nodes[i].TCPMS = res.tcpMS
					m.state.Nodes[i].DelayType = res.delayType
					break
				}
			}
		}
		_ = m.saveState()
		m.mu.Unlock()
		effMode := "tcp"
		if mode == "real" || (mode == "" && m.hasBinaryForEngine(targetEngine)) {
			effMode = "real"
		}
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":      true,
			"mode":    effMode,
			"engine":  targetEngine,
			"results": results,
			"details": details,
		})

	case "/check":
		if r.Method != "GET" {
			writeProxyJSONError(w, 405, "Method not allowed")
			return
		}
		m.mu.RLock()
		eng := m.effectiveEngineLocked()
		enabled := m.state.Enabled
		running := m.isRunningLocked()
		rss := 0
		if running {
			rss = m.getMemoryRSSLocked()
		}
		active := m.getActiveNodeLocked()
		activeName := ""
		if active != nil {
			activeName = active.Name
		}
		m.mu.RUnlock()

		coreName := "xray"
		if eng == "singbox" {
			coreName = "sing-box"
		}

		if !enabled || !running {
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":        false,
				"reachable": false,
				"running":   running,
				"enabled":   enabled,
				"engine":    eng,
				"core_name": coreName,
				"rss_kb":    rss,
				"error":     "代理核心未运行，请先开启代理开关",
			})
			return
		}
		socksURL, _ := url.Parse(fmt.Sprintf("socks5://127.0.0.1:%d", proxySOCKSPort))
		client := &http.Client{
			Timeout: 6 * time.Second,
			Transport: &http.Transport{
				Proxy: http.ProxyURL(socksURL),
			},
		}
		start := time.Now()
		resp, err := client.Get(checkHTTP204URL)
		elapsed := int(time.Since(start).Milliseconds())
		if err != nil {
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":         false,
				"reachable":  false,
				"running":    running,
				"enabled":    enabled,
				"engine":     eng,
				"core_name":  coreName,
				"rss_kb":     rss,
				"node_name":  activeName,
				"latency_ms": -1,
				"error":      fmt.Sprintf("外网连通性探测失败: %v", err),
			})
			return
		}
		_ = resp.Body.Close()
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":          resp.StatusCode >= 200 && resp.StatusCode < 400,
			"reachable":   resp.StatusCode >= 200 && resp.StatusCode < 400,
			"status_code": resp.StatusCode,
			"running":     running,
			"enabled":     enabled,
			"engine":      eng,
			"core_name":   coreName,
			"rss_kb":      rss,
			"node_name":   activeName,
			"latency_ms":  elapsed,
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
			Engine     string `json:"engine"`
			Mode       string `json:"mode"` // "" (auto), "real", "tcp"
		}
		_ = json.NewDecoder(r.Body).Decode(&req)
		targetSubID := strings.TrimSpace(req.SubID)
		mode := strings.ToLower(strings.TrimSpace(req.Mode))

		m.mu.RLock()
		targetEngine := normalizeEngineName(req.Engine)
		if targetEngine == "" {
			targetEngine = m.effectiveEngineLocked()
		}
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

		pingResults := m.batchTestLatencyWithEngine(subNodes, mode, targetEngine)

		bestLatency := 999999
		var bestNode *ProxyNode
		fallbackLatency := 999999
		var fallbackNode *ProxyNode

		m.mu.Lock()
		for _, res := range pingResults {
			for i := range m.state.Nodes {
				if m.state.Nodes[i].ID == res.id {
					m.state.Nodes[i].TCPMS = res.tcpMS
					m.state.Nodes[i].DelayType = res.delayType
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
