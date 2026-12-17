package main

// Per-client traffic accounting, rate limiting and quota.
//
// Design notes (verified on the real device):
//   * The SIPa fast-forward path bypasses netfilter once a flow is established,
//     so iptables byte counters are useless here (measured: 4 MiB downloaded,
//     only 63 KiB counted). Everything therefore goes through tc.
//   * Download limiting works on the client-facing bridge port egress
//     (wlan0 for Wi-Fi stations, sipa_usb0 for USB tethering).
//   * Upload limiting cannot use the WAN egress because the source address is
//     already NATed there; instead client traffic is redirected from the
//     bridge-port ingress into ifb0 and shaped on ifb0's egress.
//   * tc class counters reset whenever a qdisc is rebuilt, so totals are kept
//     in this process and only the delta is added on every sample.

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"os/exec"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	tcBin     = "/sbin/tc"
	ifbName   = "ifb0"
	rateUnlim = "1000mbit"
	rateBlock = "8kbit"
	classRoot = "1:1"
	classDflt = "1:99"
	// Client classes are allocated from this range.
	classFirst = 10
	classLast  = 89
)

var (
	iptablesBin  = "/usr/sbin/iptables"
	ip6tablesBin = "/usr/sbin/ip6tables"
)

func init() {
	for _, p := range []string{"/usr/sbin/iptables", "/sbin/iptables", "iptables"} {
		if _, err := exec.LookPath(p); err == nil {
			iptablesBin = p
			break
		}
	}
	for _, p := range []string{"/usr/sbin/ip6tables", "/sbin/ip6tables", "ip6tables"} {
		if _, err := exec.LookPath(p); err == nil {
			ip6tablesBin = p
			break
		}
	}
}

// Bridge ports that carry downstream clients.
var trafficIfaces = []string{"wlan0", "sipa_usb0", "usb0"}

// getActiveUSBIface 探测系统当前活跃且处于 UP 状态的 USB 虚拟以太网接口 (优先 sipa_usb0, 备用 usb0)
func getActiveUSBIface() string {
	for _, dev := range []string{"sipa_usb0", "usb0"} {
		if c, err := os.ReadFile("/sys/class/net/" + dev + "/carrier"); err == nil && strings.TrimSpace(string(c)) == "1" {
			return dev
		}
		if b, err := os.ReadFile("/sys/class/net/" + dev + "/operstate"); err == nil {
			state := strings.TrimSpace(string(b))
			if state == "up" || state == "unknown" {
				return dev
			}
		}
	}
	return "sipa_usb0"
}

type trafficSample struct {
	At            time.Time `json:"at"`
	DownBps       uint64    `json:"down_bps"`
	UpBps         uint64    `json:"up_bps"`
	ProxyDownBps  uint64    `json:"proxy_down_bps"`
	ProxyUpBps    uint64    `json:"proxy_up_bps"`
	DirectDownBps uint64    `json:"direct_down_bps"`
	DirectUpBps   uint64    `json:"direct_up_bps"`
}

type ClientDayRecord struct {
	Date            string `json:"date"`
	DownBytes       uint64 `json:"down_bytes"`
	UpBytes         uint64 `json:"up_bytes"`
	ProxyDownBytes  uint64 `json:"proxy_down_bytes"`
	ProxyUpBytes    uint64 `json:"proxy_up_bytes"`
	DirectDownBytes uint64 `json:"direct_down_bytes"`
	DirectUpBytes   uint64 `json:"direct_up_bytes"`
	TotalBytes      uint64 `json:"total_bytes"`
}

type clientTraffic struct {
	MAC             string          `json:"mac"`
	IP              string          `json:"ip"`
	IPv6Addresses   []string        `json:"ipv6_addresses,omitempty"`
	DownBytes       uint64          `json:"down_bytes"`
	UpBytes         uint64          `json:"up_bytes"`
	ProxyDownBytes  uint64          `json:"proxy_down_bytes"`
	ProxyUpBytes    uint64          `json:"proxy_up_bytes"`
	DirectDownBytes uint64          `json:"direct_down_bytes"`
	DirectUpBytes   uint64          `json:"direct_up_bytes"`
	LimitDown       uint64          `json:"limit_down_kbps"`
	LimitUp         uint64          `json:"limit_up_kbps"`
	QuotaMB         uint64          `json:"quota_mb"`
	Blocked         bool            `json:"blocked"`
	ProxyDisabled   bool            `json:"proxy_disabled"`
	ProxyEnabled    bool            `json:"proxy_enabled"`
	LastSeen        time.Time       `json:"last_seen"`
	Note            string          `json:"note"`
	Samples         []trafficSample `json:"samples"`

	// 今日与历史天级用量 (解决设备统计把历史总量当成今日用量的问题)
	TodayDate            string            `json:"today_date,omitempty"`
	TodayDownBytes       uint64            `json:"today_down_bytes"`
	TodayUpBytes         uint64            `json:"today_up_bytes"`
	TodayProxyDownBytes  uint64            `json:"today_proxy_down_bytes"`
	TodayProxyUpBytes    uint64            `json:"today_proxy_up_bytes"`
	TodayDirectDownBytes uint64            `json:"today_direct_down_bytes"`
	TodayDirectUpBytes   uint64            `json:"today_direct_up_bytes"`
	Daily                []ClientDayRecord `json:"daily,omitempty"`

	// Runtime state, never persisted.
	ipv6Addrs    []string
	iface        string
	classID      int
	rawDown      uint64
	rawUp        uint64
	rawProxyDown uint64
	rawProxyUp   uint64
	lastRate     time.Time
}

type trafficService struct {
	mu               sync.Mutex
	path             string
	run              func(string, ...string) (string, error)
	clients          map[string]*clientTraffic
	sampled          time.Time
	problem          string
	ready            bool
	sig              string
	lastSave         time.Time
	rawGlobalProxyRx uint64
	rawGlobalProxyTx uint64
}

func (c *clientTraffic) checkDayRollover(now time.Time) {
	todayStr := now.Format("2006-01-02")
	if c.TodayDate == "" {
		c.TodayDate = todayStr
		return
	}
	if c.TodayDate != todayStr {
		// 跨天：将上一天的统计归档入 c.Daily
		if c.TodayDownBytes > 0 || c.TodayUpBytes > 0 {
			c.Daily = append(c.Daily, ClientDayRecord{
				Date:            c.TodayDate,
				DownBytes:       c.TodayDownBytes,
				UpBytes:         c.TodayUpBytes,
				ProxyDownBytes:  c.TodayProxyDownBytes,
				ProxyUpBytes:    c.TodayProxyUpBytes,
				DirectDownBytes: c.TodayDirectDownBytes,
				DirectUpBytes:   c.TodayDirectUpBytes,
				TotalBytes:      c.TodayDownBytes + c.TodayUpBytes,
			})
			if len(c.Daily) > 30 {
				c.Daily = c.Daily[len(c.Daily)-30:]
			}
		}
		c.TodayDate = todayStr
		c.TodayDownBytes = 0
		c.TodayUpBytes = 0
		c.TodayProxyDownBytes = 0
		c.TodayProxyUpBytes = 0
		c.TodayDirectDownBytes = 0
		c.TodayDirectUpBytes = 0
	}
}

func trafficCommand(name string, args ...string) (string, error) {
	if strings.HasSuffix(name, "iptables") || strings.HasSuffix(name, "ip6tables") {
		hasWait := false
		for _, a := range args {
			if a == "-w" || strings.HasPrefix(a, "--wait") {
				hasWait = true
				break
			}
		}
		if !hasWait {
			args = append([]string{"-w", "5"}, args...)
		}
	}
	ctx, cancel := context.WithTimeout(context.Background(), 6*time.Second)
	defer cancel()
	b, e := exec.CommandContext(ctx, name, args...).Output()
	return string(b), e
}

func newTrafficService(path string) *trafficService {
	s := &trafficService{path: path, run: trafficCommand, clients: map[string]*clientTraffic{}}
	b, e := os.ReadFile(path)
	if e != nil {
		return s
	}
	var records []clientTraffic
	if len(b) > 1<<20 || json.Unmarshal(b, &records) != nil || len(records) > 256 {
		return s
	}
	for i := range records {
		c := &records[i]
		if canonicalMAC(c.MAC) != c.MAC {
			continue
		}
		c.Blocked = false
		c.LastSeen = time.Time{}
		c.ProxyEnabled = !c.ProxyDisabled
		c.checkDayRollover(time.Now())
		if c.DirectDownBytes == 0 && c.ProxyDownBytes == 0 && c.DownBytes > 0 {
			c.DirectDownBytes = c.DownBytes
			c.DirectUpBytes = c.UpBytes
		}
		s.clients[c.MAC] = c
	}
	return s
}

// firstIPv4 picks a usable IPv4 address.
func firstIPv4(addrs []string) string {
	for _, a := range addrs {
		ip := net.ParseIP(a)
		if ip != nil && ip.To4() != nil && !ip.IsLoopback() && !ip.IsLinkLocalUnicast() {
			return ip.String()
		}
	}
	return ""
}

// allIPv6 picks all usable global unicast IPv6 addresses.
func allIPv6(addrs []string) []string {
	res := []string{}
	seen := map[string]bool{}
	for _, a := range addrs {
		ip := net.ParseIP(a)
		if ip != nil && ip.To4() == nil && ip.To16() != nil && !ip.IsLoopback() && !ip.IsLinkLocalUnicast() && !ip.IsMulticast() && !ip.IsUnspecified() {
			s := ip.String()
			if !seen[s] {
				seen[s] = true
				res = append(res, s)
			}
		}
	}
	sort.Strings(res)
	return res
}

// bridgePorts maps station MAC -> bridge port number for the tether bridge.
func (s *trafficService) bridgePorts() map[string]int {
	out, e := s.run("/usr/bin/brctl", "showmacs", "tether")
	if e != nil {
		return nil
	}
	res := map[string]int{}
	for _, line := range strings.Split(out, "\n") {
		f := strings.Fields(line)
		if len(f) < 3 || f[2] != "no" {
			continue
		}
		port, e1 := strconv.Atoi(f[0])
		mac := canonicalMAC(f[1])
		if e1 == nil && mac != "" {
			res[mac] = port
		}
	}
	return res
}

func (s *trafficService) ifaceForPort(port int) string {
	for _, iface := range trafficIfaces {
		b, e := os.ReadFile("/sys/class/net/tether/brif/" + iface + "/port_no")
		if e != nil {
			continue
		}
		v, e1 := strconv.ParseInt(strings.TrimSpace(string(b)), 0, 32)
		if e1 == nil && int(v) == port {
			return iface
		}
	}
	return ""
}

// parseClassCounts reads "tc -s class show" output into classID -> bytes sent.
func parseClassCounts(out string) map[int]uint64 {
	res := map[int]uint64{}
	cur := -1
	for _, line := range strings.Split(out, "\n") {
		line = strings.TrimSpace(line)
		if strings.HasPrefix(line, "class ") {
			f := strings.Fields(line)
			if len(f) >= 3 {
				if _, idStr, ok := strings.Cut(f[2], ":"); ok {
					if n, e := strconv.Atoi(idStr); e == nil {
						cur = n
					}
				}
			}
			continue
		}
		if cur >= 0 && strings.HasPrefix(line, "Sent ") {
			f := strings.Fields(line)
			if len(f) >= 2 {
				if n, e := strconv.ParseUint(f[1], 10, 64); e == nil {
					res[cur] = n
				}
			}
			cur = -1
		}
	}
	return res
}

func (s *trafficService) readCounts(iface string) map[int]uint64 {
	out, e := s.run(tcBin, "-s", "class", "show", "dev", iface)
	if e != nil {
		return nil
	}
	return parseClassCounts(out)
}

func (s *trafficService) readClientProxyCounts() map[string][2]uint64 {
	proxyService.mu.RLock()
	enabled := proxyService.state.Enabled
	proxyService.mu.RUnlock()
	if !enabled {
		return nil
	}

	out, err := s.run(iptablesBin, "-t", "filter", "-L", "AIR_CLIENT_PROXY_STATS", "-v", "-n", "-x")
	if err != nil {
		return nil
	}
	res := make(map[string][2]uint64)
	for _, line := range strings.Split(out, "\n") {
		line = strings.TrimSpace(line)
		if !strings.Contains(line, "12345") {
			continue
		}
		fields := strings.Fields(line)
		if len(fields) < 9 {
			continue
		}
		bytesVal, err := strconv.ParseUint(fields[1], 10, 64)
		if err != nil {
			continue
		}
		src := fields[7]
		dst := fields[8]
		if strings.Contains(line, "spt:12345") && dst != "0.0.0.0/0" {
			ip := strings.Split(dst, "/")[0]
			pair := res[ip]
			pair[0] = bytesVal // rx (downlink)
			res[ip] = pair
		} else if strings.Contains(line, "dpt:12345") && src != "0.0.0.0/0" {
			ip := strings.Split(src, "/")[0]
			pair := res[ip]
			pair[1] = bytesVal // tx (uplink)
			res[ip] = pair
		}
	}
	return res
}

// accumulate folds tc counters into persisted totals and keeps 30 speed samples.
func (s *trafficService) accumulate() {
	if !s.ready {
		return
	}
	byIface := map[string]map[int]uint64{}
	for _, iface := range trafficIfaces {
		byIface[iface] = s.readCounts(iface)
	}
	up := s.readCounts(ifbName)
	proxyCounts := s.readClientProxyCounts()
	now := time.Now()

	// 1. 获取全局真实外部境外节点物理出入境流量增量 (来自 AIR_PROXY_STATS 中对应节点真实数字 IP 计数)
	globalRx, globalTx := proxyService.getRealProxyBytes()
	var globalDownDelta, globalUpDelta uint64
	if s.rawGlobalProxyRx > 0 && globalRx >= s.rawGlobalProxyRx {
		globalDownDelta = globalRx - s.rawGlobalProxyRx
	}
	if s.rawGlobalProxyTx > 0 && globalTx >= s.rawGlobalProxyTx {
		globalUpDelta = globalTx - s.rawGlobalProxyTx
	}
	s.rawGlobalProxyRx = globalRx
	s.rawGlobalProxyTx = globalTx

	// 2. 第一轮汇总：计算每个客户端的物理下行/上行增量（tc 树统计），以及 12345 端口的原始交互增量
	type clientDeltaInfo struct {
		downDelta         uint64
		upDelta           uint64
		rawProxyDownDelta uint64
		rawProxyUpDelta   uint64
	}
	deltas := make(map[string]clientDeltaInfo)
	var totalRawProxyDownDelta, totalRawProxyUpDelta uint64

	for _, c := range s.clients {
		if c.classID == 0 || c.iface == "" {
			continue
		}
		rawDown, rawUp := byIface[c.iface][c.classID], up[c.classID]
		downDelta, upDelta := rawDown, rawUp
		if rawDown >= c.rawDown {
			downDelta = rawDown - c.rawDown
		}
		if rawUp >= c.rawUp {
			upDelta = rawUp - c.rawUp
		}
		c.rawDown, c.rawUp = rawDown, rawUp

		var rawProxyDownDelta, rawProxyUpDelta uint64
		if !c.ProxyDisabled && proxyCounts != nil && c.IP != "" {
			pair := proxyCounts[c.IP]
			rawProxyDown, rawProxyUp := pair[0], pair[1]
			if c.rawProxyDown > 0 && rawProxyDown >= c.rawProxyDown {
				rawProxyDownDelta = rawProxyDown - c.rawProxyDown
			}
			if c.rawProxyUp > 0 && rawProxyUp >= c.rawProxyUp {
				rawProxyUpDelta = rawProxyUp - c.rawProxyUp
			}
			c.rawProxyDown = rawProxyDown
			c.rawProxyUp = rawProxyUp
		} else {
			c.rawProxyDown = 0
			c.rawProxyUp = 0
		}

		deltas[c.MAC] = clientDeltaInfo{
			downDelta:         downDelta,
			upDelta:           upDelta,
			rawProxyDownDelta: rawProxyDownDelta,
			rawProxyUpDelta:   rawProxyUpDelta,
		}
		totalRawProxyDownDelta += rawProxyDownDelta
		totalRawProxyUpDelta += rawProxyUpDelta
	}

	// 3. 第二轮校准：根据全局真实物理出境增量，对各客户端进行门限校准与比例切分
	for _, c := range s.clients {
		d, ok := deltas[c.MAC]
		if !ok {
			continue
		}

		var proxyDownDelta, proxyUpDelta uint64
		// 若全局有真实境外物理下行增量且客户端有 12345 交互，按各客户端在 12345 上的比例切分真实物理出境流量
		// 若全局境外物理下行增量为 0（如看 B 站直播、刷抖音），则客户端代理增量强制为 0！
		if globalDownDelta > 0 && totalRawProxyDownDelta > 0 && d.rawProxyDownDelta > 0 {
			ratio := float64(d.rawProxyDownDelta) / float64(totalRawProxyDownDelta)
			allocated := uint64(float64(globalDownDelta) * ratio)
			if allocated > d.rawProxyDownDelta {
				allocated = d.rawProxyDownDelta
			}
			if allocated > d.downDelta {
				allocated = d.downDelta
			}
			proxyDownDelta = allocated
		}

		if globalUpDelta > 0 && totalRawProxyUpDelta > 0 && d.rawProxyUpDelta > 0 {
			ratio := float64(d.rawProxyUpDelta) / float64(totalRawProxyUpDelta)
			allocated := uint64(float64(globalUpDelta) * ratio)
			if allocated > d.rawProxyUpDelta {
				allocated = d.rawProxyUpDelta
			}
			if allocated > d.upDelta {
				allocated = d.upDelta
			}
			proxyUpDelta = allocated
		}

		var directDownDelta uint64
		if d.downDelta > proxyDownDelta {
			directDownDelta = d.downDelta - proxyDownDelta
		}
		var directUpDelta uint64
		if d.upDelta > proxyUpDelta {
			directUpDelta = d.upDelta - proxyUpDelta
		}

		c.checkDayRollover(now)

		c.ProxyDownBytes += proxyDownDelta
		c.ProxyUpBytes += proxyUpDelta
		c.DirectDownBytes += directDownDelta
		c.DirectUpBytes += directUpDelta
		c.DownBytes = c.ProxyDownBytes + c.DirectDownBytes
		c.UpBytes = c.ProxyUpBytes + c.DirectUpBytes

		c.TodayProxyDownBytes += proxyDownDelta
		c.TodayProxyUpBytes += proxyUpDelta
		c.TodayDirectDownBytes += directDownDelta
		c.TodayDirectUpBytes += directUpDelta
		c.TodayDownBytes = c.TodayProxyDownBytes + c.TodayDirectDownBytes
		c.TodayUpBytes = c.TodayProxyUpBytes + c.TodayDirectUpBytes

		if !c.lastRate.IsZero() {
			elapsed := now.Sub(c.lastRate).Seconds()
			if elapsed >= 1 {
				proxyDownBps := uint64(float64(proxyDownDelta*8) / elapsed)
				proxyUpBps := uint64(float64(proxyUpDelta*8) / elapsed)
				directDownBps := uint64(float64(directDownDelta*8) / elapsed)
				directUpBps := uint64(float64(directUpDelta*8) / elapsed)
				downBps := proxyDownBps + directDownBps
				upBps := proxyUpBps + directUpBps

				c.Samples = append(c.Samples, trafficSample{
					At:            now,
					DownBps:       downBps,
					UpBps:         upBps,
					ProxyDownBps:  proxyDownBps,
					ProxyUpBps:    proxyUpBps,
					DirectDownBps: directDownBps,
					DirectUpBps:   directUpBps,
				})
				if len(c.Samples) > 30 {
					c.Samples = append([]trafficSample(nil), c.Samples[len(c.Samples)-30:]...)
				}
			}
		}
		c.lastRate = now
	}
}

func htbBurstForRate(rate string) string {
	switch rate {
	case rateUnlim:
		return "256k"
	case rateBlock:
		return "2k"
	default:
		return "32k"
	}
}

func (s *trafficService) ensureIfb() error {
	if _, e := s.run("/sbin/ip", "link", "show", ifbName); e != nil {
		_, _ = s.run("/sbin/modprobe", "ifb")
		if _, e1 := s.run("/sbin/ip", "link", "add", ifbName, "type", "ifb"); e1 != nil {
			return fmt.Errorf("ifb: %w", e1)
		}
	}
	_, _ = s.run("/sbin/ip", "link", "set", ifbName, "up")
	_, _ = s.run("/sbin/ip", "link", "set", "dev", ifbName, "txqueuelen", "1000")
	return nil
}

// rebuild wipes and recreates the whole shaping tree. Totals are folded in
// first, so no accounting is lost even though tc counters restart at zero.
func (s *trafficService) rebuild(online []*clientTraffic) error {
	applySFPSetting()
	if err := s.ensureIfb(); err != nil {
		return err
	}
	unlimBurst := htbBurstForRate(rateUnlim)
	for _, iface := range trafficIfaces {
		_, _ = s.run(tcBin, "qdisc", "del", "dev", iface, "root")
		_, _ = s.run(tcBin, "qdisc", "del", "dev", iface, "ingress")
		if _, e := s.run(tcBin, "qdisc", "add", "dev", iface, "root", "handle", "1:", "htb", "default", "99"); e != nil {
			return fmt.Errorf("qdisc %s: %w", iface, e)
		}
		_, _ = s.run(tcBin, "class", "add", "dev", iface, "parent", "1:", "classid", classRoot, "htb", "rate", rateUnlim, "burst", unlimBurst, "cburst", unlimBurst)
		_, _ = s.run(tcBin, "class", "add", "dev", iface, "parent", classRoot, "classid", classDflt, "htb", "rate", rateUnlim, "ceil", rateUnlim, "burst", unlimBurst, "cburst", unlimBurst)
		_, _ = s.run(tcBin, "qdisc", "add", "dev", iface, "handle", "ffff:", "ingress")
	}
	_, _ = s.run(tcBin, "qdisc", "del", "dev", ifbName, "root")
	if _, e := s.run(tcBin, "qdisc", "add", "dev", ifbName, "root", "handle", "1:", "htb", "default", "99"); e != nil {
		return fmt.Errorf("qdisc ifb0: %w", e)
	}
	_, _ = s.run(tcBin, "class", "add", "dev", ifbName, "parent", "1:", "classid", classRoot, "htb", "rate", rateUnlim, "burst", unlimBurst, "cburst", unlimBurst)
	_, _ = s.run(tcBin, "class", "add", "dev", ifbName, "parent", classRoot, "classid", classDflt, "htb", "rate", rateUnlim, "ceil", rateUnlim, "burst", unlimBurst, "cburst", unlimBurst)
	for _, c := range s.clients {
		c.classID = 0
		c.rawDown, c.rawUp = 0, 0
		c.rawProxyDown, c.rawProxyUp = 0, 0
	}
	for i, c := range online {
		if i >= classLast-classFirst {
			break
		}
		c.classID = classFirst + i
		cls := fmt.Sprintf("1:%d", c.classID)
		down, up := rateUnlim, rateUnlim
		if c.Blocked {
			down, up = rateBlock, rateBlock
		} else {
			if c.LimitDown > 0 {
				down = fmt.Sprintf("%dkbit", c.LimitDown)
			}
			if c.LimitUp > 0 {
				up = fmt.Sprintf("%dkbit", c.LimitUp)
			}
		}
		downBurst := htbBurstForRate(down)
		upBurst := htbBurstForRate(up)
		// Download: shape egress towards the client.
		_, _ = s.run(tcBin, "class", "add", "dev", c.iface, "parent", classRoot, "classid", cls, "htb", "rate", down, "ceil", down, "burst", downBurst, "cburst", downBurst)
		if c.IP != "" {
			_, _ = s.run(tcBin, "filter", "add", "dev", c.iface, "parent", "1:", "protocol", "ip",
				"prio", "1", "u32", "match", "ip", "dst", c.IP+"/32", "flowid", cls)
		}
		for _, ip6 := range c.ipv6Addrs {
			_, _ = s.run(tcBin, "filter", "add", "dev", c.iface, "parent", "1:", "protocol", "ipv6",
				"prio", "2", "u32", "match", "ip6", "dst", ip6+"/128", "flowid", cls)
		}

		// Upload: redirect ingress into ifb0 and shape there.
		if c.IP != "" {
			_, _ = s.run(tcBin, "filter", "add", "dev", c.iface, "parent", "ffff:", "protocol", "ip",
				"prio", "1", "u32", "match", "ip", "src", c.IP+"/32", "action", "mirred", "egress", "redirect", "dev", ifbName)
		}
		for _, ip6 := range c.ipv6Addrs {
			_, _ = s.run(tcBin, "filter", "add", "dev", c.iface, "parent", "ffff:", "protocol", "ipv6",
				"prio", "2", "u32", "match", "ip6", "src", ip6+"/128", "action", "mirred", "egress", "redirect", "dev", ifbName)
		}

		_, _ = s.run(tcBin, "class", "add", "dev", ifbName, "parent", classRoot, "classid", cls, "htb", "rate", up, "ceil", up, "burst", upBurst, "cburst", upBurst)
		if c.IP != "" {
			_, _ = s.run(tcBin, "filter", "add", "dev", ifbName, "parent", "1:", "protocol", "ip",
				"prio", "1", "u32", "match", "ip", "src", c.IP+"/32", "flowid", cls)
		}
		for _, ip6 := range c.ipv6Addrs {
			_, _ = s.run(tcBin, "filter", "add", "dev", ifbName, "parent", "1:", "protocol", "ipv6",
				"prio", "2", "u32", "match", "ip6", "src", ip6+"/128", "flowid", cls)
		}
	}
	return nil
}

func (s *trafficService) teardown() {
	for _, iface := range trafficIfaces {
		_, _ = s.run(tcBin, "qdisc", "del", "dev", iface, "root")
		_, _ = s.run(tcBin, "qdisc", "del", "dev", iface, "ingress")
	}
	_, _ = s.run(tcBin, "qdisc", "del", "dev", ifbName, "root")
	for _, c := range s.clients {
		c.classID = 0
		c.rawDown, c.rawUp = 0, 0
		c.rawProxyDown, c.rawProxyUp = 0, 0
	}
}

// parseIptablesRuleIPs 从 `iptables -L <CHAIN> -n` 输出中精确提取源/目的 IPv4 集合，避免 strings.Contains 子串误判（如 .10 命中 .100）
func parseIptablesRuleIPs(out string) map[string]bool {
	ips := make(map[string]bool)
	for _, line := range strings.Split(out, "\n") {
		fields := strings.Fields(strings.TrimSpace(line))
		// iptables -L -n 格式: target prot opt source destination ...
		if len(fields) < 5 {
			continue
		}
		if fields[0] == "target" || fields[0] == "Chain" {
			continue
		}
		for _, cand := range []string{fields[3], fields[4]} {
			ip := strings.Split(cand, "/")[0]
			if parsed := net.ParseIP(ip); parsed != nil && parsed.To4() != nil && !parsed.IsUnspecified() {
				ips[parsed.String()] = true
			}
		}
	}
	return ips
}

// parseIp6tablesRuleIPs 从 `ip6tables -L <CHAIN> -n` 输出中精确提取源/目的 IPv6 集合
func parseIp6tablesRuleIPs(out string) map[string]bool {
	ips := make(map[string]bool)
	for _, line := range strings.Split(out, "\n") {
		fields := strings.Fields(strings.TrimSpace(line))
		if len(fields) < 4 || fields[0] == "target" || fields[0] == "Chain" {
			continue
		}
		for _, cand := range fields {
			if !strings.Contains(cand, ":") {
				continue
			}
			ip := strings.Split(cand, "/")[0]
			if parsed := net.ParseIP(ip); parsed != nil && parsed.To4() == nil && !parsed.IsUnspecified() {
				ips[parsed.String()] = true
			}
		}
	}
	return ips
}

func (s *trafficService) syncProxyBypass(online []*clientTraffic, pruneStale bool) {
	outBypass, errBypass := s.run(iptablesBin, "-t", "nat", "-L", "AIR_PROXY_BYPASS", "-n")
	hasBypassChain := errBypass == nil && strings.Contains(outBypass, "Chain AIR_PROXY_BYPASS")

	outStats, errStats := s.run(iptablesBin, "-t", "filter", "-L", "AIR_CLIENT_PROXY_STATS", "-n")
	hasStatsChain := errStats == nil && strings.Contains(outStats, "Chain AIR_CLIENT_PROXY_STATS")

	outFwd, errFwd := s.run(iptablesBin, "-t", "filter", "-L", "AIR_PROXY_FWD", "-n")
	hasFwdChain := errFwd == nil && strings.Contains(outFwd, "Chain AIR_PROXY_FWD")

	bypassIPs := map[string]bool{}
	if hasBypassChain {
		bypassIPs = parseIptablesRuleIPs(outBypass)
	}
	statsIPs := map[string]bool{}
	if hasStatsChain {
		statsIPs = parseIptablesRuleIPs(outStats)
	}
	fwdBypassIPs := map[string]bool{}
	if hasFwdChain {
		fwdBypassIPs = parseIptablesRuleIPs(outFwd)
	}

	activeDisabled := make(map[string]bool)
	activeEnabled := make(map[string]bool)

	for _, c := range online {
		if c.IP == "" {
			continue
		}
		if c.ProxyDisabled {
			activeDisabled[c.IP] = true
			if hasBypassChain && !bypassIPs[c.IP] {
				_, _ = s.run(iptablesBin, "-t", "nat", "-I", "AIR_PROXY_BYPASS", "1", "-s", c.IP, "-j", "ACCEPT")
			}
			if hasFwdChain && !fwdBypassIPs[c.IP] {
				_, _ = s.run(iptablesBin, "-t", "filter", "-I", "AIR_PROXY_FWD", "1", "-s", c.IP, "-j", "RETURN")
			}
			if hasStatsChain && statsIPs[c.IP] {
				_, _ = s.run(iptablesBin, "-t", "filter", "-D", "AIR_CLIENT_PROXY_STATS", "-d", c.IP, "-p", "tcp", "--sport", "12345", "-j", "RETURN")
				_, _ = s.run(iptablesBin, "-t", "filter", "-D", "AIR_CLIENT_PROXY_STATS", "-s", c.IP, "-p", "tcp", "--dport", "12345", "-j", "RETURN")
			}
		} else {
			activeEnabled[c.IP] = true
			if hasBypassChain && bypassIPs[c.IP] {
				for {
					if _, err := s.run(iptablesBin, "-t", "nat", "-D", "AIR_PROXY_BYPASS", "-s", c.IP, "-j", "ACCEPT"); err != nil {
						break
					}
				}
			}
			if hasFwdChain && fwdBypassIPs[c.IP] {
				for {
					if _, err := s.run(iptablesBin, "-t", "filter", "-D", "AIR_PROXY_FWD", "-s", c.IP, "-j", "RETURN"); err != nil {
						break
					}
				}
			}
			if hasStatsChain && !statsIPs[c.IP] {
				_, _ = s.run(iptablesBin, "-t", "filter", "-A", "AIR_CLIENT_PROXY_STATS", "-d", c.IP, "-p", "tcp", "--sport", "12345", "-j", "RETURN")
				_, _ = s.run(iptablesBin, "-t", "filter", "-A", "AIR_CLIENT_PROXY_STATS", "-s", c.IP, "-p", "tcp", "--dport", "12345", "-j", "RETURN")
			}
		}
	}

	// 全量刷新时清理已离线或更换 IP 的过期孤儿规则，防止新设备拿到旧 IP 后被误绕过代理
	if pruneStale {
		if hasBypassChain {
			for ip := range bypassIPs {
				if !activeDisabled[ip] {
					for {
						if _, err := s.run(iptablesBin, "-t", "nat", "-D", "AIR_PROXY_BYPASS", "-s", ip, "-j", "ACCEPT"); err != nil {
							break
						}
					}
				}
			}
		}
		if hasFwdChain {
			for ip := range fwdBypassIPs {
				if !activeDisabled[ip] {
					for {
						if _, err := s.run(iptablesBin, "-t", "filter", "-D", "AIR_PROXY_FWD", "-s", ip, "-j", "RETURN"); err != nil {
							break
						}
					}
				}
			}
		}
			if hasStatsChain {
			for ip := range statsIPs {
				if !activeEnabled[ip] {
					_, _ = s.run(iptablesBin, "-t", "filter", "-D", "AIR_CLIENT_PROXY_STATS", "-d", ip, "-p", "tcp", "--sport", "12345", "-j", "RETURN")
					_, _ = s.run(iptablesBin, "-t", "filter", "-D", "AIR_CLIENT_PROXY_STATS", "-s", ip, "-p", "tcp", "--dport", "12345", "-j", "RETURN")
				}
			}
		}
	}

	// 同步单设备 IPv6 免代理链（避免免代理设备的 IPv6 DNS 被劫持或 IPv6 连接被 AIR_PROXY6 拒止）
	out6Nat, err6Nat := s.run(ip6tablesBin, "-t", "nat", "-L", "AIR_PROXY6_BYPASS", "-n")
	has6Nat := err6Nat == nil && strings.Contains(out6Nat, "Chain AIR_PROXY6_BYPASS")
	out6Fwd, err6Fwd := s.run(ip6tablesBin, "-t", "filter", "-L", "AIR_PROXY6_BYPASS", "-n")
	has6Fwd := err6Fwd == nil && strings.Contains(out6Fwd, "Chain AIR_PROXY6_BYPASS")
	if has6Nat || has6Fwd {
		nat6IPs := parseIp6tablesRuleIPs(out6Nat)
		fwd6IPs := parseIp6tablesRuleIPs(out6Fwd)
		activeDisabled6 := make(map[string]bool)
		for _, c := range online {
			addrs := c.ipv6Addrs
			if len(addrs) == 0 {
				addrs = c.IPv6Addresses
			}
			for _, raw6 := range addrs {
				p6 := net.ParseIP(raw6)
				if p6 == nil || p6.To4() != nil || p6.IsUnspecified() {
					continue
				}
				ip6 := p6.String()
				if c.ProxyDisabled {
					activeDisabled6[ip6] = true
					if has6Nat && !nat6IPs[ip6] {
						_, _ = s.run(ip6tablesBin, "-t", "nat", "-I", "AIR_PROXY6_BYPASS", "1", "-s", ip6, "-j", "ACCEPT")
					}
					if has6Fwd && !fwd6IPs[ip6] {
						_, _ = s.run(ip6tablesBin, "-t", "filter", "-I", "AIR_PROXY6_BYPASS", "1", "-s", ip6, "-j", "RETURN")
					}
				} else {
					if has6Nat && nat6IPs[ip6] {
						for {
							if _, err := s.run(ip6tablesBin, "-t", "nat", "-D", "AIR_PROXY6_BYPASS", "-s", ip6, "-j", "ACCEPT"); err != nil {
								break
							}
						}
					}
					if has6Fwd && fwd6IPs[ip6] {
						for {
							if _, err := s.run(ip6tablesBin, "-t", "filter", "-D", "AIR_PROXY6_BYPASS", "-s", ip6, "-j", "RETURN"); err != nil {
								break
							}
						}
					}
				}
			}
		}
		if pruneStale {
			if has6Nat {
				for ip6 := range nat6IPs {
					if !activeDisabled6[ip6] {
						for {
							if _, err := s.run(ip6tablesBin, "-t", "nat", "-D", "AIR_PROXY6_BYPASS", "-s", ip6, "-j", "ACCEPT"); err != nil {
								break
							}
						}
					}
				}
			}
			if has6Fwd {
				for ip6 := range fwd6IPs {
					if !activeDisabled6[ip6] {
						for {
							if _, err := s.run(ip6tablesBin, "-t", "filter", "-D", "AIR_PROXY6_BYPASS", "-s", ip6, "-j", "RETURN"); err != nil {
								break
							}
						}
					}
				}
			}
		}
	}
}

func applySFPSetting() {
	enabled := systemManager.isSFPEnabled()
	expected := "0"
	if enabled {
		expected = "1"
	}
	b, err := os.ReadFile("/proc/net/sfp/enable")
	if err == nil && strings.TrimSpace(string(b)) != expected {
		_ = os.WriteFile("/proc/net/sfp/enable", []byte(expected+"\n"), 0644)
	}
}

func (s *trafficService) refresh() {
	applySFPSetting()

	// 锁解耦：在获取 trafficService 锁之前，先提取 Wi-Fi 设备快照，杜绝与 deviceService 发生 AB-BA 死锁
	var devs []wifiDevice
	if wifiDevices != nil {
		wifiDevices.mu.Lock()
		devs = make([]wifiDevice, 0, len(wifiDevices.devices))
		for _, d := range wifiDevices.devices {
			devs = append(devs, d)
		}
		wifiDevices.mu.Unlock()
	}

	s.mu.Lock()
	defer s.mu.Unlock()
	s.problem = ""

	ports := s.bridgePorts()
	neighbors, _ := s.run("/sbin/ip", "neigh", "show", "dev", "tether")
	liveAddrs := parseNeighbors(neighbors)

	now := time.Now()
	online := []*clientTraffic{}
	for _, d := range devs {
		if !d.Online {
			continue
		}
		addrs := d.Addresses
		if extra, ok := liveAddrs[d.MAC]; ok {
			seen := map[string]bool{}
			for _, a := range addrs {
				seen[a] = true
			}
			for _, a := range extra {
				if !seen[a] {
					addrs = append(addrs, a)
				}
			}
		}
		ip := firstIPv4(addrs)
		if ip == "" {
			continue
		}
		var iface string
		if d.Source == "usb" {
			iface = getActiveUSBIface()
		} else {
			iface = s.ifaceForPort(ports[d.MAC])
			if iface == "" {
				iface = "wlan0"
			}
		}
		c := s.clients[d.MAC]
		if c == nil {
			c = &clientTraffic{MAC: d.MAC, TodayDate: now.Format("2006-01-02")}
			s.clients[d.MAC] = c
		}
		c.IP = ip
		c.ipv6Addrs = allIPv6(addrs)
		c.iface = iface
		c.Note = d.Note
		c.LastSeen = now
		if c.QuotaMB > 0 && !c.Blocked && (c.DownBytes+c.UpBytes) >= c.QuotaMB*1024*1024 {
			c.Blocked = true
		}
		online = append(online, c)
	}
	sort.Slice(online, func(i, j int) bool { return online[i].MAC < online[j].MAC })

	parts := make([]string, 0, len(online))
	for _, c := range online {
		parts = append(parts, fmt.Sprintf("%s|%s|%s|%s|%d|%d|%d|%v|%v", c.MAC, c.IP, strings.Join(c.ipv6Addrs, ","), c.iface, c.LimitDown, c.LimitUp, c.QuotaMB, c.Blocked, c.ProxyDisabled))
	}
	sig := strings.Join(parts, ";")

	// 仅游戏/省电模式开启硬件直推并停用 tc 时跳过重建；平衡与下载模式（需单设备速度）保留 tc
	if systemManager != nil && systemManager.shouldPauseAllPolling() {
		s.syncProxyBypass(online, true)
		s.sampled = now
		if time.Since(s.lastSave) >= 30*time.Minute {
			s.persistLocked()
		}
		return
	}

	if !s.ready {
		if err := s.ensureIfb(); err != nil {
			s.problem = "限速组件初始化失败"
			return
		}
		s.ready = true
	}
	if sig != s.sig {
		s.syncProxyBypass(online, true)
		s.accumulate()
		if err := s.rebuild(online); err != nil {
			s.problem = "限速规则应用失败"
			s.ready = false
			s.sig = ""
			return
		}
		s.sig = sig
	}
	s.syncProxyBypass(online, true)
	s.accumulate()
	s.sampled = now
	if time.Since(s.lastSave) >= 30*time.Minute {
		s.persistLocked()
	}
}

func (s *trafficService) persistLocked() error {
	records := make([]clientTraffic, 0, len(s.clients))
	for _, c := range s.clients {
		record := *c
		record.Samples = nil // Two-second chart history is intentionally memory-only.
		record.IPv6Addresses = nil
		records = append(records, record)
	}
	b, e := json.Marshal(records)
	if e != nil {
		return e
	}
	if e = os.WriteFile(s.path+".tmp", b, 0600); e != nil {
		return e
	}
	if e = os.Rename(s.path+".tmp", s.path); e != nil {
		return e
	}
	s.lastSave = time.Now()
	return nil
}

func (s *trafficService) flushToDisk() {
	s.mu.Lock()
	defer s.mu.Unlock()
	if len(s.clients) > 0 {
		_ = s.persistLocked()
	}
}

func (s *trafficService) start() {
	go func() {
		s.refresh()
		ticker := time.NewTicker(2 * time.Second)
		defer ticker.Stop()
		idleSkip := 0
		for range ticker.C {
			if systemManager != nil && systemManager.shouldPauseAllPolling() {
				continue
			}
			if !isWebUIActive(30 * time.Second) {
				idleSkip++
				if idleSkip < 5 {
					continue
				}
			}
			idleSkip = 0
			s.refresh()
		}
	}()
}

func (s *trafficService) getClientDirectTotals() (directDown, directUp, proxyDown, proxyUp uint64) {
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, c := range s.clients {
		directDown += c.DirectDownBytes
		directUp += c.DirectUpBytes
		proxyDown += c.ProxyDownBytes
		proxyUp += c.ProxyUpBytes
	}
	return
}

func (s *trafficService) snapshot() []clientTraffic {
	out := make([]clientTraffic, 0, len(s.clients))
	for _, c := range s.clients {
		c.ProxyEnabled = !c.ProxyDisabled
		c.IPv6Addresses = c.ipv6Addrs
		out = append(out, *c)
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].LastSeen.Equal(out[j].LastSeen) {
			return out[i].MAC < out[j].MAC
		}
		return out[i].LastSeen.After(out[j].LastSeen)
	})
	return out
}

func (s *trafficService) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Cache-Control", "no-store")
	if r.URL.Path != "/air-api/traffic" {
		http.NotFound(w, r)
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	switch r.Method {
	case http.MethodGet:
		json.NewEncoder(w).Encode(struct {
			Clients []clientTraffic `json:"clients"`
			Sampled time.Time       `json:"sampled_at"`
			Error   string          `json:"error"`
		}{s.snapshot(), s.sampled, s.problem})
	case http.MethodPut:
		if !strings.HasPrefix(r.Header.Get("Content-Type"), "application/json") {
			http.Error(w, "JSON required", 415)
			return
		}
		var input struct {
			MAC          string  `json:"mac"`
			LimitDown    *uint64 `json:"limit_down_kbps"`
			LimitUp      *uint64 `json:"limit_up_kbps"`
			QuotaMB      *uint64 `json:"quota_mb"`
			ProxyEnabled *bool   `json:"proxy_enabled"`
			Reset        bool    `json:"reset"`
			Unblock      bool    `json:"unblock"`
		}
		dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, 2048))
		dec.DisallowUnknownFields()
		if dec.Decode(&input) != nil {
			http.Error(w, "Invalid JSON", 400)
			return
		}
		var extra any
		if dec.Decode(&extra) != io.EOF {
			http.Error(w, "Invalid JSON", 400)
			return
		}
		mac := canonicalMAC(input.MAC)
		c, ok := s.clients[mac]
		if !ok {
			http.Error(w, "Unknown device", 404)
			return
		}
		if input.LimitDown != nil {
			if *input.LimitDown > 1000000 {
				http.Error(w, "Limit out of range", 400)
				return
			}
			c.LimitDown = *input.LimitDown
		}
		if input.LimitUp != nil {
			if *input.LimitUp > 1000000 {
				http.Error(w, "Limit out of range", 400)
				return
			}
			c.LimitUp = *input.LimitUp
		}
		if input.QuotaMB != nil {
			if *input.QuotaMB > 1024*1024 {
				http.Error(w, "Quota out of range", 400)
				return
			}
			c.QuotaMB = *input.QuotaMB
			if c.QuotaMB == 0 {
				c.Blocked = false
			}
		}
		if input.ProxyEnabled != nil {
			c.ProxyDisabled = !*input.ProxyEnabled
			c.ProxyEnabled = *input.ProxyEnabled
			if c.IP == "" && wifiDevices != nil {
				wifiDevices.mu.Lock()
				if dev, ok := wifiDevices.devices[mac]; ok {
					c.IP = firstIPv4(dev.Addresses)
				}
				wifiDevices.mu.Unlock()
			}
			s.syncProxyBypass([]*clientTraffic{c}, false)
		}
		if input.Reset {
			c.DownBytes, c.UpBytes = 0, 0
			c.ProxyDownBytes, c.ProxyUpBytes = 0, 0
			c.DirectDownBytes, c.DirectUpBytes = 0, 0
			c.Blocked = false
		}
		if input.Unblock {
			// Start a fresh quota period so the next refresh does not
			// immediately block the client again at the old total.
			c.DownBytes, c.UpBytes = 0, 0
			c.ProxyDownBytes, c.ProxyUpBytes = 0, 0
			c.DirectDownBytes, c.DirectUpBytes = 0, 0
			c.Blocked = false
		}
		s.accumulate()
		s.persistLocked()
		s.sig = ""
		json.NewEncoder(w).Encode(map[string]bool{"saved": true})
	case http.MethodDelete:
		var input struct {
			MAC string `json:"mac"`
		}
		dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, 2048))
		dec.DisallowUnknownFields()
		if dec.Decode(&input) != nil {
			http.Error(w, "Invalid JSON", 400)
			return
		}
		var extra any
		if dec.Decode(&extra) != io.EOF {
			http.Error(w, "Invalid JSON", 400)
			return
		}
		mac := canonicalMAC(input.MAC)
		if mac == "" {
			http.Error(w, "Invalid MAC", 400)
			return
		}
		previous, ok := s.clients[mac]
		if ok {
			delete(s.clients, mac)
			if before, e := os.ReadFile(s.path); e == nil {
				if s.persistLocked() != nil {
					s.clients[mac] = previous
					_ = os.WriteFile(s.path, before, 0600)
					http.Error(w, "Cannot delete traffic record", 500)
					return
				}
			} else if !os.IsNotExist(e) {
				s.clients[mac] = previous
				http.Error(w, "Cannot delete traffic record", 500)
				return
			} else if s.persistLocked() != nil {
				s.clients[mac] = previous
				http.Error(w, "Cannot delete traffic record", 500)
				return
			}
			s.sig = ""
		}
		json.NewEncoder(w).Encode(map[string]bool{"deleted": true})
	default:
		w.Header().Set("Allow", "GET, PUT, DELETE")
		http.Error(w, "Method not allowed", 405)
	}
}

func isVnstatdRunning() bool {
	return checkProcessRunning("vnstatd")
}

func (s *trafficService) ServeVnstatdHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	if r.Method == http.MethodOptions {
		w.WriteHeader(http.StatusOK)
		return
	}
	switch r.Method {
	case http.MethodGet:
		running := isVnstatdRunning()
		_ = json.NewEncoder(w).Encode(map[string]any{
			"ok":      true,
			"running": running,
		})
	case http.MethodPost:
		var input struct {
			Enabled *bool `json:"enabled"`
		}
		if err := json.NewDecoder(r.Body).Decode(&input); err != nil || input.Enabled == nil {
			http.Error(w, `{"error":"Invalid JSON"}`, 400)
			return
		}
		if *input.Enabled {
			if !isVnstatdRunning() {
				if _, err := runCmdTimeout(5*time.Second, "/webui/vnstatd", "-d"); err != nil {
					_, _ = runCmdTimeout(5*time.Second, "vnstatd", "-d")
				}
				time.Sleep(300 * time.Millisecond)
			}
		} else {
			_, _ = runCmdTimeout(5*time.Second, "pkill", "vnstatd")
			time.Sleep(300 * time.Millisecond)
		}
		running := isVnstatdRunning()
		msg := "统计服务已停止"
		if running {
			msg = "统计服务已启动"
		}
		_ = json.NewEncoder(w).Encode(map[string]any{
			"ok":      true,
			"running": running,
			"message": msg,
		})
	default:
		http.Error(w, "Method not allowed", 405)
	}
}

// mergeClients 将 srcMAC 对应设备的累计流量和历史记录完整合并到 dstMAC，并删除 srcMAC 的记录
func (s *trafficService) mergeClients(srcMAC, dstMAC string) {
	s.mu.Lock()
	defer s.mu.Unlock()

	srcMAC = canonicalMAC(srcMAC)
	dstMAC = canonicalMAC(dstMAC)
	if srcMAC == "" || dstMAC == "" || srcMAC == dstMAC {
		return
	}

	src, okSrc := s.clients[srcMAC]
	dst, okDst := s.clients[dstMAC]
	if !okSrc || src == nil {
		return
	}
	if !okDst || dst == nil {
		// 如果目标不存在，直接将源条目改名重定向为目标条目
		src.MAC = dstMAC
		s.clients[dstMAC] = src
		delete(s.clients, srcMAC)
		_ = s.persistLocked()
		return
	}

	// 1. 累加历史总量
	dst.DownBytes += src.DownBytes
	dst.UpBytes += src.UpBytes
	dst.ProxyDownBytes += src.ProxyDownBytes
	dst.ProxyUpBytes += src.ProxyUpBytes
	dst.DirectDownBytes += src.DirectDownBytes
	dst.DirectUpBytes += src.DirectUpBytes

	// 2. 累加今日流量（如果同属今天）
	if src.TodayDate != "" && src.TodayDate == dst.TodayDate {
		dst.TodayDownBytes += src.TodayDownBytes
		dst.TodayUpBytes += src.TodayUpBytes
		dst.TodayProxyDownBytes += src.TodayProxyDownBytes
		dst.TodayProxyUpBytes += src.TodayProxyUpBytes
		dst.TodayDirectDownBytes += src.TodayDirectDownBytes
		dst.TodayDirectUpBytes += src.TodayDirectUpBytes
	} else if dst.TodayDate == "" && src.TodayDate != "" {
		dst.TodayDate = src.TodayDate
		dst.TodayDownBytes = src.TodayDownBytes
		dst.TodayUpBytes = src.TodayUpBytes
		dst.TodayProxyDownBytes = src.TodayProxyDownBytes
		dst.TodayProxyUpBytes = src.TodayProxyUpBytes
		dst.TodayDirectDownBytes = src.TodayDirectDownBytes
		dst.TodayDirectUpBytes = src.TodayDirectUpBytes
	}

	// 3. 智能合并天级历史用量表（Daily）
	if len(src.Daily) > 0 {
		dayMap := make(map[string]*ClientDayRecord)
		for i := range dst.Daily {
			dayMap[dst.Daily[i].Date] = &dst.Daily[i]
		}
		for _, sDay := range src.Daily {
			if dDay, exists := dayMap[sDay.Date]; exists {
				dDay.DownBytes += sDay.DownBytes
				dDay.UpBytes += sDay.UpBytes
				dDay.ProxyDownBytes += sDay.ProxyDownBytes
				dDay.ProxyUpBytes += sDay.ProxyUpBytes
				dDay.DirectDownBytes += sDay.DirectDownBytes
				dDay.DirectUpBytes += sDay.DirectUpBytes
				dDay.TotalBytes += sDay.TotalBytes
			} else {
				dst.Daily = append(dst.Daily, sDay)
				dayMap[sDay.Date] = &dst.Daily[len(dst.Daily)-1]
			}
		}
		sort.Slice(dst.Daily, func(i, j int) bool {
			return dst.Daily[i].Date < dst.Daily[j].Date
		})
	}

	// 4. 从内存与数据库中安全彻底移除源 MAC
	delete(s.clients, srcMAC)
	_ = s.persistLocked()
}

var trafficStats = newTrafficService("/home/root/admin-auth/traffic.json")
