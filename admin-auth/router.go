package main

import (
	"context"
	"encoding/json"
	"fmt"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	routerConfigPath = "/home/root/admin-auth/router.json"
	routerChain      = "AIR_ROUTER"
)

type RouterConfig struct {
	Version          int    `json:"version"`
	Mode             string `json:"mode"`
	WAN              string `json:"wan_interface"`
	LAN              string `json:"lan_interface"`
	LANAddr          string `json:"lan_address"`
	LANPrefix        int    `json:"lan_prefix"`
	NAT              bool   `json:"nat_enabled"`
	IPv4Forward      bool   `json:"ipv4_forward"`
	DHCPEnabled      bool   `json:"dhcp_enabled"`
	DHCPStart        string `json:"dhcp_start"`
	DHCPEnd          string `json:"dhcp_end"`
	DHCPLeaseSeconds int    `json:"dhcp_lease_seconds"`
	DNSEnabled       bool   `json:"dns_enabled"`
	DNSListen        string `json:"dns_listen"`
	ProxyEnabled     bool   `json:"proxy_enabled"`
}

type routerLease struct {
	IP       string `json:"ip"`
	MAC      string `json:"mac"`
	Hostname string `json:"hostname,omitempty"`
	Expires  int64  `json:"expires,omitempty"`
}

type routerStatus struct {
	Config       RouterConfig  `json:"config"`
	Applied      bool          `json:"applied"`
	IPv4Forward  bool          `json:"ipv4_forward"`
	WANInterface string        `json:"wan_interface"`
	LANInterface string        `json:"lan_interface"`
	WANPresent   bool          `json:"wan_present"`
	LANPresent   bool          `json:"lan_present"`
	WANAddresses []string      `json:"wan_addresses"`
	LANAddresses []string      `json:"lan_addresses"`
	RulesPresent bool          `json:"rules_present"`
	DHCPRunning  bool          `json:"dhcp_running"`
	DNSRunning   bool          `json:"dns_running"`
	Leases       []routerLease `json:"leases"`
	LastError    string        `json:"last_error,omitempty"`
	AppliedAt    string        `json:"applied_at,omitempty"`
	Warnings     []string      `json:"warnings,omitempty"`
}

type routerService struct {
	mu         sync.Mutex
	configPath string
	run        func(string, ...string) (string, error)
	config     RouterConfig
	applied    bool
	lastError  string
	appliedAt  time.Time
}

var routerManager = &routerService{
	configPath: routerConfigPath,
	run: func(name string, args ...string) (string, error) {
		ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
		defer cancel()
		cmd := exec.CommandContext(ctx, name, args...)
		out, err := cmd.CombinedOutput()
		if ctx.Err() == context.DeadlineExceeded {
			return string(out), fmt.Errorf("command timeout: %s", name)
		}
		return string(out), err
	},
}

func defaultRouterConfig() RouterConfig {
	return RouterConfig{
		Version: 1, Mode: "router",
		WAN: "sipa_eth0", LAN: "tether",
		LANAddr: "192.168.0.1", LANPrefix: 24,
		NAT: true, IPv4Forward: true,
		DHCPEnabled: true, DHCPStart: "192.168.0.100", DHCPEnd: "192.168.0.200", DHCPLeaseSeconds: 86400,
		DNSEnabled: true, DNSListen: "192.168.0.1:53",
		ProxyEnabled: false,
	}
}

func (s *routerService) start() {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.config = defaultRouterConfig()
	if data, err := os.ReadFile(s.configPath); err == nil {
		var cfg RouterConfig
		if err := json.Unmarshal(data, &cfg); err == nil {
			s.config = cfg
			if err := s.validateLocked(cfg); err == nil {
				_ = s.applyLocked(cfg)
				return
			} else {
				s.lastError = err.Error()
			}
		} else {
			s.lastError = "router.json 格式无效: " + err.Error()
		}
	}
	if err := s.validateLocked(s.config); err == nil {
		_ = s.applyLocked(s.config)
	} else {
		s.lastError = err.Error()
	}
}

func parseIPv4CIDR(addr string, prefix int) (*net.IPNet, error) {
	ip := net.ParseIP(strings.TrimSpace(addr)).To4()
	if ip == nil {
		return nil, fmt.Errorf("LAN 地址不是有效 IPv4")
	}
	if prefix < 1 || prefix > 30 {
		return nil, fmt.Errorf("LAN 前缀长度必须在 1 到 30 之间")
	}
	_, network, err := net.ParseCIDR(fmt.Sprintf("%s/%d", ip.String(), prefix))
	if err != nil {
		return nil, err
	}
	if network.IP.Equal(ip) {
		return nil, fmt.Errorf("LAN 地址不能是网段起始地址")
	}
	return network, nil
}

func ipv4InNetwork(ipStr string, network *net.IPNet) bool {
	ip := net.ParseIP(strings.TrimSpace(ipStr)).To4()
	return ip != nil && network.Contains(ip)
}

func (s *routerService) validateLocked(cfg RouterConfig) error {
	if cfg.Mode != "router" {
		return fmt.Errorf("不支持的路由模式: %s", cfg.Mode)
	}
	if cfg.WAN == "" || strings.ContainsAny(cfg.WAN, ";&| \t\r\n") {
		return fmt.Errorf("无效 WAN 接口")
	}
	if cfg.LAN == "" || strings.ContainsAny(cfg.LAN, ";&| \t\r\n") {
		return fmt.Errorf("无效 LAN/网桥接口")
	}
	network, err := parseIPv4CIDR(cfg.LANAddr, cfg.LANPrefix)
	if err != nil {
		return err
	}
	if cfg.DHCPEnabled {
		if cfg.DHCPLeaseSeconds < 60 || cfg.DHCPLeaseSeconds > 604800 {
			return fmt.Errorf("DHCP 租期必须在 60 到 604800 秒之间")
		}
		if !ipv4InNetwork(cfg.DHCPStart, network) || !ipv4InNetwork(cfg.DHCPEnd, network) {
			return fmt.Errorf("DHCP 地址池必须位于 LAN 网段内")
		}
		start := net.ParseIP(cfg.DHCPStart).To4()
		end := net.ParseIP(cfg.DHCPEnd).To4()
		if start == nil || end == nil {
			return fmt.Errorf("DHCP 地址池不是有效 IPv4")
		}
		if !lessIPv4(start, end) {
			return fmt.Errorf("DHCP 起始地址不能大于结束地址")
		}
		gw := net.ParseIP(cfg.LANAddr).To4()
		if gw != nil && bytesEqual(gw, start) {
			return fmt.Errorf("DHCP 地址池不能包含网关地址")
		}
		if gw != nil && bytesEqual(gw, end) {
			return fmt.Errorf("DHCP 地址池不能包含网关地址")
		}
	}
	if cfg.DNSEnabled {
		host, port, err := net.SplitHostPort(strings.TrimSpace(cfg.DNSListen))
		if err != nil || host != cfg.LANAddr || port != "53" {
			return fmt.Errorf("DNS 监听地址必须为 LAN 地址的 53 端口")
		}
	}
	if cfg.ProxyEnabled && !cfg.NAT {
		return fmt.Errorf("透明代理模式不能关闭基础路由 NAT")
	}
	return nil
}

func bytesEqual(a, b []byte) bool {
	if len(a) != len(b) {
		return false
	}
	for i := range a {
		if a[i] != b[i] {
			return false
		}
	}
	return true
}

func lessIPv4(a, b net.IP) bool {
	a = a.To4()
	b = b.To4()
	if a == nil || b == nil {
		return false
	}
	for i := range a {
		if a[i] < b[i] {
			return true
		}
		if a[i] > b[i] {
			return false
		}
	}
	return false
}

func (s *routerService) writeConfigLocked(cfg RouterConfig) error {
	dir := filepath.Dir(s.configPath)
	if err := os.MkdirAll(dir, 0755); err != nil {
		return err
	}
	if old, err := os.ReadFile(s.configPath); err == nil {
		if err := os.WriteFile(s.configPath+".bak", old, 0600); err != nil {
			return fmt.Errorf("无法写入路由配置备份: %v", err)
		}
	}
	data, err := json.MarshalIndent(cfg, "", "  ")
	if err != nil {
		return err
	}
	tmp, err := os.CreateTemp(dir, ".router-*.tmp")
	if err != nil {
		return err
	}
	tmpName := tmp.Name()
	defer os.Remove(tmpName)
	if err := tmp.Chmod(0600); err != nil {
		tmp.Close()
		return err
	}
	if _, err := tmp.Write(data); err != nil {
		tmp.Close()
		return err
	}
	if err := tmp.Sync(); err != nil {
		tmp.Close()
		return err
	}
	if err := tmp.Close(); err != nil {
		return err
	}
	return os.Rename(tmpName, s.configPath)
}

func (s *routerService) runCheck(args ...string) error {
	_, err := s.run(args[0], args[1:]...)
	return err
}

func (s *routerService) removeRulesLocked(cfg RouterConfig) {
	_ = s.runCheck("/usr/sbin/iptables", "-w", "10", "-t", "nat", "-D", "POSTROUTING", "-s", cfg.LANAddr+"/"+strconv.Itoa(cfg.LANPrefix), "-o", cfg.WAN, "-j", "MASQUERADE")
	_ = s.runCheck("/usr/sbin/iptables", "-w", "10", "-D", "FORWARD", "-i", cfg.LAN, "-o", cfg.WAN, "-j", routerChain)
	_ = s.runCheck("/usr/sbin/iptables", "-w", "10", "-D", "FORWARD", "-i", cfg.WAN, "-o", cfg.LAN, "-m", "conntrack", "--ctstate", "ESTABLISHED,RELATED", "-j", "ACCEPT")
	_ = s.runCheck("/usr/sbin/iptables", "-w", "10", "-F", routerChain)
	_ = s.runCheck("/usr/sbin/iptables", "-w", "10", "-X", routerChain)
}

func (s *routerService) applyLocked(cfg RouterConfig) error {
	if err := s.validateLocked(cfg); err != nil {
		return err
	}
	if _, err := s.run("/sbin/ip", "link", "show", cfg.WAN); err != nil {
		return fmt.Errorf("WAN 接口不存在: %s", cfg.WAN)
	}
	if _, err := s.run("/sbin/ip", "link", "show", cfg.LAN); err != nil {
		return fmt.Errorf("LAN/网桥接口不存在: %s", cfg.LAN)
	}
	cidr := fmt.Sprintf("%s/%d", cfg.LANAddr, cfg.LANPrefix)
	if err := s.runCheck("/sbin/ip", "address", "replace", cidr, "dev", cfg.LAN); err != nil {
		return fmt.Errorf("无法设置 LAN 地址: %v", err)
	}
	if err := s.ensureDHCPDNSLocked(cfg); err != nil {
		return err
	}
	forwardValue := "0\n"
	if cfg.IPv4Forward {
		forwardValue = "1\n"
	}
	if err := os.WriteFile("/proc/sys/net/ipv4/ip_forward", []byte(forwardValue), 0644); err != nil {
		return fmt.Errorf("无法设置 IPv4 转发: %v", err)
	}
	s.removeRulesLocked(cfg)
	if err := s.runCheck("/usr/sbin/iptables", "-w", "10", "-N", routerChain); err != nil {
		return fmt.Errorf("无法创建路由规则链: %v", err)
	}
	if err := s.runCheck("/usr/sbin/iptables", "-w", "10", "-A", routerChain, "-m", "conntrack", "--ctstate", "ESTABLISHED,RELATED", "-j", "ACCEPT"); err != nil {
		s.rollbackRulesLocked(cfg)
		return fmt.Errorf("无法添加已建立连接规则: %v", err)
	}
	if err := s.runCheck("/usr/sbin/iptables", "-w", "10", "-A", routerChain, "-j", "ACCEPT"); err != nil {
		s.rollbackRulesLocked(cfg)
		return fmt.Errorf("无法添加 LAN 出站规则: %v", err)
	}
	if err := s.runCheck("/usr/sbin/iptables", "-w", "10", "-I", "FORWARD", "1", "-i", cfg.LAN, "-o", cfg.WAN, "-j", routerChain); err != nil {
		s.rollbackRulesLocked(cfg)
		return fmt.Errorf("无法挂载 LAN 出站规则: %v", err)
	}
	if err := s.runCheck("/usr/sbin/iptables", "-w", "10", "-I", "FORWARD", "1", "-i", cfg.WAN, "-o", cfg.LAN, "-m", "conntrack", "--ctstate", "ESTABLISHED,RELATED", "-j", "ACCEPT"); err != nil {
		s.rollbackRulesLocked(cfg)
		return fmt.Errorf("无法挂载回包规则: %v", err)
	}
	if cfg.NAT {
		if err := s.runCheck("/usr/sbin/iptables", "-w", "10", "-t", "nat", "-I", "POSTROUTING", "1", "-s", cfg.LANAddr+"/"+strconv.Itoa(cfg.LANPrefix), "-o", cfg.WAN, "-j", "MASQUERADE"); err != nil {
			s.rollbackRulesLocked(cfg)
			return fmt.Errorf("无法添加 NAT 规则: %v", err)
		}
	}
	if err := s.writeConfigLocked(cfg); err != nil {
		s.rollbackRulesLocked(cfg)
		return fmt.Errorf("无法持久化路由配置: %v", err)
	}
	s.config = cfg
	s.applied = true
	s.lastError = ""
	s.appliedAt = time.Now()
	return nil
}

func (s *routerService) rollbackRulesLocked(cfg RouterConfig) {
	s.removeRulesLocked(cfg)
	_ = os.WriteFile("/proc/sys/net/ipv4/ip_forward", []byte("0\n"), 0644)
}

func (s *routerService) ensureDHCPDNSLocked(cfg RouterConfig) error {
	if !cfg.DHCPEnabled && !cfg.DNSEnabled {
		return nil
	}
	if _, err := s.run("/usr/bin/pidof", "connmand"); err != nil {
		return fmt.Errorf("DHCP/DNS 网关依赖 ConnMan，但 connmand 未运行")
	}
	dnsmasqPath := ""
	for _, path := range []string{"/usr/sbin/dnsmasq", "/usr/bin/dnsmasq", "/sbin/dnsmasq"} {
		if _, err := os.Stat(path); err == nil {
			dnsmasqPath = path
			break
		}
	}
	if cfg.DHCPEnabled || cfg.DNSEnabled {
		if dnsmasqPath == "" {
			// 设备若已有 ConnMan DHCP/DNS，可复用；不启动第二套地址分配服务。
			return nil
		}
		lines := []string{
			"except-interface=lo",
			"interface=" + cfg.LAN,
			"bind-interfaces",
			"listen-address=" + cfg.LANAddr,
			"bogus-priv",
			"no-resolv",
			"server=223.5.5.5",
			"server=119.29.29.29",
		}
		if cfg.DHCPEnabled {
			lines = append(lines, fmt.Sprintf("dhcp-range=%s,%s,%d", cfg.DHCPStart, cfg.DHCPEnd, cfg.DHCPLeaseSeconds))
		}
		dir := "/home/root/admin-auth"
		if err := os.MkdirAll(dir, 0755); err != nil {
			return fmt.Errorf("无法创建路由配置目录: %v", err)
		}
		configPath := dir + "/dnsmasq-router.conf"
		tmp, err := os.CreateTemp(dir, ".dnsmasq-router-*.tmp")
		if err != nil {
			return fmt.Errorf("无法创建 DNS/DHCP 临时配置: %v", err)
		}
		tmpName := tmp.Name()
		defer os.Remove(tmpName)
		if _, err := tmp.WriteString(strings.Join(lines, "\n") + "\n"); err != nil {
			tmp.Close()
			return err
		}
		if err := tmp.Sync(); err != nil {
			tmp.Close()
			return err
		}
		if err := tmp.Close(); err != nil {
			return err
		}
		if err := os.Rename(tmpName, configPath); err != nil {
			return fmt.Errorf("无法持久化 DNS/DHCP 配置: %v", err)
		}
		if out, err := s.run("/usr/bin/pidof", "dnsmasq"); err == nil && strings.TrimSpace(out) != "" {
			for _, pid := range strings.Fields(out) {
				_, _ = s.run("/bin/kill", "-HUP", pid)
			}
		} else {
			if _, err := s.run(dnsmasqPath, "--conf-file="+configPath, "--pid-file=/var/run/dnsmasq-router.pid"); err != nil {
				return fmt.Errorf("无法启动 dnsmasq: %v", err)
			}
		}
	}
	return nil
}

func (s *routerService) applyConfig(cfg RouterConfig) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if err := s.validateLocked(cfg); err != nil {
		s.lastError = err.Error()
		return err
	}
	cfg.Version = s.config.Version + 1
	s.removeRulesLocked(s.config)
	if err := s.applyLocked(cfg); err != nil {
		if recoverErr := s.applyLocked(s.config); recoverErr != nil {
			s.lastError = err.Error() + "; 自动恢复旧配置失败: " + recoverErr.Error()
			s.applied = false
			return fmt.Errorf("%s; 自动恢复旧配置失败: %v", err, recoverErr)
		}
		s.lastError = err.Error()
		s.applied = false
		return err
	}
	return nil
}

func (s *routerService) rollback() error {
	s.mu.Lock()
	defer s.mu.Unlock()
	backupPath := s.configPath + ".bak"
	data, err := os.ReadFile(backupPath)
	if err != nil {
		return fmt.Errorf("没有可用的路由配置备份")
	}
	var cfg RouterConfig
	if err := json.Unmarshal(data, &cfg); err != nil {
		return fmt.Errorf("路由配置备份无效")
	}
	s.removeRulesLocked(s.config)
	if err := s.applyLocked(cfg); err != nil {
		return err
	}
	return nil
}

func (s *routerService) status() routerStatus {
	s.mu.Lock()
	defer s.mu.Unlock()
	cfg := s.config
	status := routerStatus{
		Config: cfg, Applied: s.applied, WANInterface: cfg.WAN, LANInterface: cfg.LAN,
		LastError: s.lastError, Warnings: []string{}, Leases: []routerLease{},
	}
	status.AppliedAt = ""
	if !s.appliedAt.IsZero() {
		status.AppliedAt = s.appliedAt.Format(time.RFC3339)
	}
	data, err := os.ReadFile("/proc/sys/net/ipv4/ip_forward")
	status.IPv4Forward = err == nil && strings.TrimSpace(string(data)) == "1"
	status.WANPresent = interfacePresent(cfg.WAN)
	status.LANPresent = interfacePresent(cfg.LAN)
	status.WANAddresses = interfaceAddresses(cfg.WAN)
	status.LANAddresses = interfaceAddresses(cfg.LAN)
	status.RulesPresent = chainRulePresent(cfg)
	status.DHCPRunning = processRunning("dnsmasq", "udhcpd", "dhcpd")
	status.DNSRunning = processRunning("dnsmasq")
	status.Leases = readRouterLeases()
	if !status.WANPresent {
		status.Warnings = append(status.Warnings, "WAN 接口当前不存在")
	}
	if !status.LANPresent {
		status.Warnings = append(status.Warnings, "LAN/tether 网桥当前不存在")
	}
	if cfg.DHCPEnabled && !status.DHCPRunning {
		status.Warnings = append(status.Warnings, "DHCP 服务未检测到运行进程")
	}
	if cfg.DNSEnabled && !status.DNSRunning {
		status.Warnings = append(status.Warnings, "DNS 服务未检测到运行进程")
	}
	return status
}

func interfacePresent(name string) bool {
	_, err := net.InterfaceByName(name)
	return err == nil
}

func interfaceAddresses(name string) []string {
	iface, err := net.InterfaceByName(name)
	if err != nil {
		return []string{}
	}
	addrs, err := iface.Addrs()
	if err != nil {
		return []string{}
	}
	out := make([]string, 0, len(addrs))
	for _, addr := range addrs {
		out = append(out, addr.String())
	}
	return out
}

func processRunning(names ...string) bool {
	out, err := exec.Command("ps").CombinedOutput()
	if err != nil {
		return false
	}
	text := string(out)
	for _, name := range names {
		if strings.Contains(text, name) {
			return true
		}
	}
	return false
}

func chainRulePresent(cfg RouterConfig) bool {
	out, err := exec.Command("/usr/sbin/iptables", "-w", "10", "-S", routerChain).CombinedOutput()
	if err != nil {
		return false
	}
	text := string(out)
	return strings.Contains(text, cfg.LAN) && strings.Contains(text, cfg.WAN)
}

func readRouterLeases() []routerLease {
	paths := []string{
		"/var/lib/misc/dnsmasq.leases",
		"/var/lib/dhcp/dhcpd.leases",
		"/var/lib/udhcpd/udhcpd.leases",
		"/tmp/dhcp.leases",
	}
	for _, path := range paths {
		data, err := os.ReadFile(path)
		if err != nil {
			continue
		}
		out := []routerLease{}
		for _, line := range strings.Split(strings.TrimSpace(string(data)), "\n") {
			fields := strings.Fields(line)
			if len(fields) == 0 {
				continue
			}
			if len(fields) >= 5 {
				expires, _ := strconv.ParseInt(fields[0], 10, 64)
				out = append(out, routerLease{Expires: expires, MAC: fields[1], IP: fields[2], Hostname: fields[3]})
			} else if len(fields) >= 3 {
				out = append(out, routerLease{MAC: fields[1], IP: fields[2]})
			}
		}
		if len(out) > 0 {
			return out
		}
	}
	return []routerLease{}
}

func writeJSONError(w http.ResponseWriter, status int, code, message string) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(map[string]interface{}{"ok": false, "error": message, "code": code})
}

func (s *routerService) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Cache-Control", "no-store")
	switch r.URL.Path {
	case "/air-api/router":
		if r.Method == http.MethodGet {
			_ = json.NewEncoder(w).Encode(s.status())
			return
		}
		if r.Method == http.MethodPut || r.Method == http.MethodPost {
			var cfg RouterConfig
			if err := json.NewDecoder(r.Body).Decode(&cfg); err != nil {
				writeJSONError(w, http.StatusBadRequest, "router_invalid_json", "请求 JSON 无效")
				return
			}
			if err := s.applyConfig(cfg); err != nil {
				writeJSONError(w, http.StatusBadRequest, "router_apply_failed", err.Error())
				return
			}
			_ = json.NewEncoder(w).Encode(map[string]interface{}{"ok": true, "applied": true, "config": s.status().Config, "timestamp": time.Now().Unix()})
			return
		}
		writeJSONError(w, http.StatusMethodNotAllowed, "router_method_not_allowed", "不支持的请求方法")
	case "/air-api/router/rollback":
		if r.Method != http.MethodPost {
			writeJSONError(w, http.StatusMethodNotAllowed, "router_method_not_allowed", "不支持的请求方法")
			return
		}
		if err := s.rollback(); err != nil {
			writeJSONError(w, http.StatusBadRequest, "router_rollback_failed", err.Error())
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]interface{}{"ok": true, "applied": true, "config": s.status().Config})
	case "/air-api/router/dhcp/leases":
		if r.Method != http.MethodGet {
			writeJSONError(w, http.StatusMethodNotAllowed, "router_method_not_allowed", "不支持的请求方法")
			return
		}
		st := s.status()
		_ = json.NewEncoder(w).Encode(map[string]interface{}{"ok": true, "leases": st.Leases, "dhcp_running": st.DHCPRunning})
	case "/air-api/router/diagnostics":
		if r.Method != http.MethodGet {
			writeJSONError(w, http.StatusMethodNotAllowed, "router_method_not_allowed", "不支持的请求方法")
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]interface{}{"ok": true, "status": s.status(), "rules": routerCommandDiagnostics(s)})
	default:
		http.NotFound(w, r)
	}
}

func routerCommandDiagnostics(s *routerService) map[string]interface{} {
	out, err := s.run("/usr/sbin/iptables", "-w", "10", "-S")
	text := ""
	if err == nil {
		text = out
	}
	return map[string]interface{}{
		"ipv4_forward": strings.TrimSpace(readSmallFile("/proc/sys/net/ipv4/ip_forward")),
		"iptables":     text,
		"last_error":   s.lastError,
	}
}

func readSmallFile(path string) string {
	data, err := os.ReadFile(path)
	if err != nil {
		return ""
	}
	return strings.TrimSpace(string(data))
}
