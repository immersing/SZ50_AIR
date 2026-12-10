package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

type SystemMode string

const (
	ModeNormal   SystemMode = "normal"   // 常规平衡模式
	ModeDownload SystemMode = "download" // 极速暴风下载模式
	ModeGame     SystemMode = "game"     // 电竞超低延迟模式
	ModeEco      SystemMode = "eco"      // 极寒长续航省电模式
)

type systemService struct {
	mu         sync.Mutex
	configFile string
	modeFile   string
	mode       SystemMode
	modeAtomic atomic.Int32 // 0=normal, 1=download, 2=game, 3=eco
	runCmd     func(string, ...string) (string, error)
}

type sfpConfig struct {
	Enabled bool `json:"enabled"`
}

type modeConfig struct {
	Mode SystemMode `json:"mode"`
}

var systemManager = &systemService{
	configFile: "/home/root/admin-auth/sfp.json",
	modeFile:   "/home/root/admin-auth/system_mode.json",
	mode:       ModeNormal,
	runCmd: func(name string, args ...string) (string, error) {
		out, err := runCmdTimeout(15*time.Second, name, args...)
		return string(out), err
	},
}

func (s *systemService) start() {
	s.mu.Lock()
	defer s.mu.Unlock()

	// 1. 读取系统模式配置
	data, err := os.ReadFile(s.modeFile)
	if err == nil {
		var mcfg modeConfig
		if json.Unmarshal(data, &mcfg) == nil && mcfg.Mode != "" {
			s.mode = mcfg.Mode
		}
	}

	// 2. 如果当前属于三大模式之一，执行该模式生效逻辑；否则进入常规平衡模式（强制关闭 SFP 以保障流控）
	if s.mode != ModeNormal && s.mode != "" {
		s.applyModeLocked(s.mode)
	} else {
		s.applyModeLocked(ModeNormal)
	}

	extrasManager.start()
}

func modeToCode(m SystemMode) int32 {
	switch m {
	case ModeDownload:
		return 1
	case ModeGame:
		return 2
	case ModeEco:
		return 3
	default:
		return 0
	}
}

// shouldPauseAllPolling 在游戏模式与省电模式下中断全部非必要后台轮询
func (s *systemService) shouldPauseAllPolling() bool {
	c := s.modeAtomic.Load()
	return c == 2 || c == 3
}

// shouldPauseNonSpeedPolling 在下载/游戏/省电模式下中断基带监控、traffic.cgi 等非测速轮询
func (s *systemService) shouldPauseNonSpeedPolling() bool {
	c := s.modeAtomic.Load()
	return c == 1 || c == 2 || c == 3
}

func pauseSnifferIfRunning() {
	if globalSniffer == nil {
		return
	}
	globalSniffer.mu.Lock()
	if globalSniffer.running {
		globalSniffer.running = false
		saveSnifferRunning(false)
	}
	globalSniffer.mu.Unlock()
}

func (s *systemService) getMode() SystemMode {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.mode == "" {
		return ModeNormal
	}
	return s.mode
}

func (s *systemService) isSFPEnabled() bool {
	s.mu.Lock()
	defer s.mu.Unlock()

	// 优先读取底层硬件内核当前真实状态 (/proc/net/sfp/enable)
	b, err := os.ReadFile("/proc/net/sfp/enable")
	if err == nil {
		return strings.TrimSpace(string(b)) == "1"
	}

	// 兜底读持久化配置文件
	data, err := os.ReadFile(s.configFile)
	if err == nil {
		var cfg sfpConfig
		if json.Unmarshal(data, &cfg) == nil {
			return cfg.Enabled
		}
	}
	return false
}

func (s *systemService) applySFPCurrentLocked() {
	enabled := false
	data, err := os.ReadFile(s.configFile)
	if err == nil {
		var cfg sfpConfig
		if json.Unmarshal(data, &cfg) == nil {
			enabled = cfg.Enabled
		}
	} else {
		enabled = false
		cfg := sfpConfig{Enabled: false}
		if d, e := json.Marshal(cfg); e == nil {
			_ = writeFileAtomic(s.configFile, d, 0644)
		}
	}

	val := "0\n"
	if enabled {
		val = "1\n"
	}
	b, err := os.ReadFile("/proc/net/sfp/enable")
	if err == nil && strings.TrimSpace(string(b)) != strings.TrimSpace(val) {
		_ = os.WriteFile("/proc/net/sfp/enable", []byte(val), 0644)
	}
}

func (s *systemService) setSFPEnabled(enabled bool) error {
	s.mu.Lock()
	defer s.mu.Unlock()

	val := "0\n"
	if enabled {
		val = "1\n"
	}

	_ = os.WriteFile("/proc/net/sfp/enable", []byte(val), 0644)

	cfg := sfpConfig{Enabled: enabled}
	data, err := json.Marshal(cfg)
	if err == nil {
		_ = writeFileAtomic(s.configFile, data, 0644)
	}
	return nil
}

func (s *systemService) setSFPStateLocked(enabled bool) {
	val := "0\n"
	if enabled {
		val = "1\n"
	}
	_ = os.WriteFile("/proc/net/sfp/enable", []byte(val), 0644)
	if d, err := json.Marshal(sfpConfig{Enabled: enabled}); err == nil {
		_ = writeFileAtomic(s.configFile, d, 0644)
	}
}

func (s *systemService) setCPUGovernor(governor string) {
	for _, path := range []string{
		"/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor",
		"/sys/devices/system/cpu/cpu1/cpufreq/scaling_governor",
	} {
		_ = os.WriteFile(path, []byte(governor+"\n"), 0644)
	}
}

func readCurrentCPUGovernor() string {
	b, err := os.ReadFile("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")
	if err != nil {
		return ""
	}
	return strings.TrimSpace(string(b))
}

func applySysctlParams(params map[string]string) {
	for path, val := range params {
		_ = os.WriteFile(path, []byte(val+"\n"), 0644)
	}
}

func setIRQAfinity(affinities map[string]string) {
	for irq, mask := range affinities {
		_ = os.WriteFile("/proc/irq/"+irq+"/smp_affinity", []byte(mask+"\n"), 0644)
	}
}

func (s *systemService) setNetRPSAndQueue(rpsMap map[string]string, txqLen string, useSFQ bool) {
	for iface, mask := range rpsMap {
		_ = os.WriteFile("/sys/class/net/"+iface+"/queues/rx-0/rps_cpus", []byte(mask+"\n"), 0644)
		if txqLen != "" {
			_ = os.WriteFile("/sys/class/net/"+iface+"/tx_queue_len", []byte(txqLen+"\n"), 0644)
		}
		if useSFQ {
			_, _ = s.runCmd("tc", "qdisc", "replace", "dev", iface, "root", "sfq", "perturb", "10")
		} else {
			_, _ = s.runCmd("tc", "qdisc", "del", "dev", iface, "root")
		}
	}
}

// applyModeLocked 实际下发系统模式调优指令与硬件策略
func (s *systemService) applyModeLocked(targetMode SystemMode) {
	s.mode = targetMode
	s.modeAtomic.Store(modeToCode(targetMode))

	// 持久化当前模式
	mcfg := modeConfig{Mode: targetMode}
	if d, err := json.Marshal(mcfg); err == nil {
		_ = writeFileAtomic(s.modeFile, d, 0644)
	}

	switch targetMode {
	case ModeDownload:
		// 1. 开启展锐 SFP 硬件旁路直推，保留单设备速度采集但暂停抓包与非测速轮询
		s.setSFPStateLocked(true)
		pauseSnifferIfRunning()

		// 2. 双核 CPU 设为 performance，保障大吞吐转发
		s.setCPUGovernor("performance")

		// 3. 内核 TCP 大吞吐参数与双核 RPS 软中断分流
		applySysctlParams(map[string]string{
			"/proc/sys/net/ipv4/tcp_low_latency":          "0",
			"/proc/sys/net/core/netdev_max_backlog":       "4096",
			"/proc/sys/net/ipv4/tcp_slow_start_after_idle": "0",
			"/proc/sys/net/ipv4/tcp_autocorking":          "1",
			"/proc/sys/net/ipv4/tcp_notsent_lowat":        "4294967295",
			"/proc/sys/net/core/busy_poll":                "0",
			"/proc/sys/net/core/busy_read":                "0",
			"/proc/sys/net/netfilter/nf_conntrack_max":    "32768",
		})
		s.setNetRPSAndQueue(map[string]string{
			"sipa_eth0": "3",
			"wlan0":     "3",
			"usb0":      "3",
			"sipa_usb0": "3",
		}, "1000", false)
		setIRQAfinity(map[string]string{"24": "1", "30": "2", "32": "2", "40": "2", "52": "2", "53": "2", "103": "2"})

		// 4. 提高网关调度优先级并刷新单设备测速队列
		_, _ = s.runCmd("/usr/bin/renice", "-n", "-5", "-p", fmt.Sprintf("%d", os.Getpid()))
		go trafficStats.refresh()

	case ModeGame:
		// 1. 开启展锐 SFP 硬件旁路，卸载 HTB 限速队列并切换轻量级 SFQ 公平队列+小队列深度防止缓冲膨胀
		s.setSFPStateLocked(true)
		trafficStats.teardown()

		// 2. 双核 CPU 锁定 performance 最高主频，彻底消除变频唤醒延迟
		s.setCPUGovernor("performance")

		// 3. 电竞低延迟网络栈调优：关闭 tcp_autocorking、限制未发送积压、开启微秒级 busy_poll、扩大 conntrack 与 UDP 缓冲
		applySysctlParams(map[string]string{
			"/proc/sys/net/ipv4/tcp_low_latency":          "1",
			"/proc/sys/net/ipv4/tcp_slow_start_after_idle": "0",
			"/proc/sys/net/ipv4/tcp_autocorking":          "0",
			"/proc/sys/net/ipv4/tcp_notsent_lowat":        "16384",
			"/proc/sys/net/core/busy_poll":                "50",
			"/proc/sys/net/core/busy_read":                "50",
			"/proc/sys/net/netfilter/nf_conntrack_max":    "32768",
			"/proc/sys/net/core/netdev_max_backlog":       "4096",
			"/proc/sys/net/ipv4/udp_rmem_min":             "16384",
			"/proc/sys/net/ipv4/udp_wmem_min":             "16384",
		})

		// 4. 双核硬/软中断隔离分流（5G 基带留 CPU0，Wi-Fi 与 USB 移至 CPU1）+ 缩小 txqueuelen 为 128 + SFQ 公平防插队
		s.setNetRPSAndQueue(map[string]string{
			"sipa_eth0": "2",
			"wlan0":     "3",
			"usb0":      "3",
			"sipa_usb0": "3",
		}, "128", true)
		setIRQAfinity(map[string]string{"24": "1", "30": "2", "32": "2", "40": "2", "52": "2", "53": "2", "103": "2"})

		// 5. 提升网关与 sing-box 代理核心进程调度优先级，并暂停抓包与非必要后台轮询
		_, _ = s.runCmd("/usr/bin/renice", "-n", "-10", "-p", fmt.Sprintf("%d", os.Getpid()))
		for _, pidFile := range []string{"/var/run/sing-box.pid", "/var/run/xray.pid"} {
			if pidBytes, err := os.ReadFile(pidFile); err == nil {
				if xpid := strings.TrimSpace(string(pidBytes)); xpid != "" {
					_, _ = s.runCmd("/usr/bin/renice", "-n", "-5", "-p", xpid)
				}
			}
		}
		pauseSnifferIfRunning()

	case ModeEco:
		// 1. 开启展锐 SFP 硬件旁路降低 CPU 转发参与度，卸载 tc/ifb0 队列并恢复默认无 SFQ 队列
		s.setSFPStateLocked(true)
		trafficStats.teardown()

		// 2. 双核 CPU 锁定 powersave 低功耗频率，显著降温省电
		s.setCPUGovernor("powersave")

		// 3. 恢复省电友好的内核网络参数，允许连接休眠并减小积压缓冲
		applySysctlParams(map[string]string{
			"/proc/sys/net/ipv4/tcp_low_latency":          "0",
			"/proc/sys/net/ipv4/tcp_slow_start_after_idle": "1",
			"/proc/sys/net/ipv4/tcp_autocorking":          "1",
			"/proc/sys/net/ipv4/tcp_notsent_lowat":        "4294967295",
			"/proc/sys/net/core/busy_poll":                "0",
			"/proc/sys/net/core/busy_read":                "0",
			"/proc/sys/net/core/netdev_max_backlog":       "500",
		})
		s.setNetRPSAndQueue(map[string]string{
			"sipa_eth0": "3",
			"wlan0":     "3",
			"usb0":      "3",
			"sipa_usb0": "3",
		}, "1000", false)
		setIRQAfinity(map[string]string{"24": "1", "30": "2", "32": "2", "40": "2", "52": "2", "53": "2", "103": "2"})

		// 4. 降低网关进程优先级，并自动关闭高耗电的 raw socket 抓包监听
		_, _ = s.runCmd("/usr/bin/renice", "-n", "10", "-p", fmt.Sprintf("%d", os.Getpid()))
		pauseSnifferIfRunning()

	case ModeNormal:
		fallthrough
	default:
		s.mode = ModeNormal
		// 1. 常规平衡模式：关闭 SFP 硬件旁路，保障精准流量采集与单设备限速
		s.setSFPStateLocked(false)

		// 2. CPU 恢复动态按需调频 interactive
		s.setCPUGovernor("interactive")

		// 3. 恢复常规内核网络参数与双核均衡默认值
		applySysctlParams(map[string]string{
			"/proc/sys/net/ipv4/tcp_low_latency":          "0",
			"/proc/sys/net/ipv4/tcp_congestion_control":   "cubic",
			"/proc/sys/net/core/netdev_max_backlog":       "1000",
			"/proc/sys/net/ipv4/tcp_autocorking":          "1",
			"/proc/sys/net/ipv4/tcp_notsent_lowat":        "4294967295",
			"/proc/sys/net/core/busy_poll":                "0",
			"/proc/sys/net/core/busy_read":                "0",
			"/proc/sys/net/netfilter/nf_conntrack_max":    "16384",
		})
		s.setNetRPSAndQueue(map[string]string{
			"sipa_eth0": "3",
			"wlan0":     "3",
			"usb0":      "3",
			"sipa_usb0": "3",
		}, "1000", false)
		setIRQAfinity(map[string]string{"24": "1", "30": "2", "32": "2", "40": "2", "52": "2", "53": "2", "103": "2"})

		// 4. 恢复常规调度优先级
		_, _ = s.runCmd("/usr/bin/renice", "-n", "0", "-p", fmt.Sprintf("%d", os.Getpid()))
		for _, pidFile := range []string{"/var/run/sing-box.pid", "/var/run/xray.pid"} {
			if pidBytes, err := os.ReadFile(pidFile); err == nil {
				if xpid := strings.TrimSpace(string(pidBytes)); xpid != "" {
					_, _ = s.runCmd("/usr/bin/renice", "-n", "0", "-p", xpid)
				}
			}
		}

		// 5. 重新拉起常规限速与流量统计队列
		go trafficStats.refresh()
	}
}

func (s *systemService) disableProxyIfActive() {
	// 不主动下发关代理指令，保留用户自选的代理运行状态
}

func (s *systemService) setMode(targetMode SystemMode) error {
	s.mu.Lock()
	defer s.mu.Unlock()

	validModes := map[SystemMode]bool{
		ModeNormal:   true,
		ModeDownload: true,
		ModeGame:     true,
		ModeEco:      true,
	}

	if !validModes[targetMode] {
		return fmt.Errorf("未知系统模式: %s", targetMode)
	}

	s.applyModeLocked(targetMode)
	return nil
}

func (s *systemService) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Cache-Control", "no-store")

	// 1. 系统模式 API (/air-api/system/mode)
	if r.URL.Path == "/air-api/system/mode" {
		if r.Method == http.MethodGet {
			curMode := s.getMode()
			var desc string
			switch curMode {
			case ModeDownload:
				desc = "下载模式：跑满带宽，仅保留总网速与单设备速度显示"
			case ModeGame:
				desc = "游戏模式：低延迟防卡顿，暂停后台统计与抓包"
			case ModeEco:
				desc = "省电模式：降频降温省电，暂停后台轮询以延长续航"
			default:
				desc = "平衡模式：日常默认，支持设备限速与完整流量统计"
			}
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":           true,
				"mode":         curMode,
				"cpu_governor": readCurrentCPUGovernor(),
				"sfp_enabled":  s.isSFPEnabled(),
				"description":  desc,
				"timestamp":    time.Now().Unix(),
			})
			return
		}

		if r.Method == http.MethodPost || r.Method == http.MethodPut {
			var body struct {
				Mode SystemMode `json:"mode"`
			}
			if err := json.NewDecoder(r.Body).Decode(&body); err != nil {
				http.Error(w, `{"error":"invalid json"}`, http.StatusBadRequest)
				return
			}
			if err := s.setMode(body.Mode); err != nil {
				http.Error(w, fmt.Sprintf(`{"error":"%v"}`, err), http.StatusBadRequest)
				return
			}
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":           true,
				"mode":         s.getMode(),
				"cpu_governor": readCurrentCPUGovernor(),
				"sfp_enabled":  s.isSFPEnabled(),
			})
			return
		}

		http.Error(w, `{"error":"method not allowed"}`, http.StatusMethodNotAllowed)
		return
	}

	// 2. 展锐 SFP 硬件加速 API (/air-api/system/sfp)
	if r.URL.Path == "/air-api/system/sfp" {
		if r.Method == http.MethodGet {
			enabled := s.isSFPEnabled()
			statusStr := "0"
			if enabled {
				statusStr = "1"
			}
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":      true,
				"enabled": enabled,
				"status":  statusStr,
				"name":    "紫光展锐 SFP 硬件加速旁路",
			})
			return
		}

		if r.Method == http.MethodPost || r.Method == http.MethodPut {
			var body struct {
				Enabled bool `json:"enabled"`
			}
			if err := json.NewDecoder(r.Body).Decode(&body); err != nil {
				http.Error(w, `{"error":"invalid json"}`, http.StatusBadRequest)
				return
			}

			_ = s.setSFPEnabled(body.Enabled)
			statusStr := "0"
			if body.Enabled {
				statusStr = "1"
			}
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":      true,
				"enabled": body.Enabled,
				"status":  statusStr,
			})
			return
		}

		http.Error(w, `{"error":"method not allowed"}`, http.StatusMethodNotAllowed)
		return
	}

	// 3. USB 虚拟网卡模式 API (/air-api/system/usb-mode)
	if r.URL.Path == "/air-api/system/usb-mode" {
		if r.Method == http.MethodGet {
			cur := s.getUSBMode()
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":         true,
				"mode":       cur,
				"adb_active": checkProcessRunning("adbd"),
				"modes": []map[string]string{
					{"id": "rndis", "name": "RNDIS 模式", "desc": "Windows PC 默认高速免驱驱动，兼容性极佳"},
					{"id": "ncm", "name": "NCM 模式", "desc": "新一代网络控制模型，macOS / Linux / Win11 高性能"},
					{"id": "ecm", "name": "ECM 模式", "desc": "标准以太网控制模型，跨平台通用免驱"},
					{"id": "mbim", "name": "MBIM 模式", "desc": "标准 5G 宽带接口，Win11 / OpenWrt 原生高速直通"},
				},
			})
			return
		}

		if r.Method == http.MethodPost || r.Method == http.MethodPut {
			var body struct {
				Mode string `json:"mode"`
			}
			if err := json.NewDecoder(r.Body).Decode(&body); err != nil {
				http.Error(w, `{"error":"invalid json"}`, http.StatusBadRequest)
				return
			}
			if err := s.setUSBMode(body.Mode); err != nil {
				http.Error(w, fmt.Sprintf(`{"error":"%v"}`, err), http.StatusBadRequest)
				return
			}
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":   true,
				"mode": strings.ToLower(strings.TrimSpace(body.Mode)),
			})
			return
		}

		http.Error(w, `{"error":"method not allowed"}`, http.StatusMethodNotAllowed)
		return
	}

	// 4. 设备空间深度清理 API (/air-api/system/clean)
	if r.URL.Path == "/air-api/system/clean" {
		if r.Method == http.MethodPost {
			// 清理历史旧日志、截断活跃驱动日志释放 Flash 空间，并清理前端残留碎片
			_, _ = runCmdTimeout(15*time.Second, "sh", "-c", "[ -f /mnt/data/yocto.log ] && : > /mnt/data/yocto.log; rm -f /mnt/data/yocto.log.[0-9]* /mnt/data/fy/log/* /home/root/admin-auth/*.bak* /webui/*.bak* /webui/air-devi /webui/air-devic /webui/inde /tmp/*.log; [ -f /var/volatile/admin-auth.log ] && [ $(wc -c < /var/volatile/admin-auth.log) -gt 1048576 ] && tail -n 500 /var/volatile/admin-auth.log > /var/volatile/admin-auth.log.tmp && mv /var/volatile/admin-auth.log.tmp /var/volatile/admin-auth.log || true")
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":      true,
				"message": "已成功清理设备历史旧日志与临时文件",
			})
			return
		}
		http.Error(w, `{"error":"method not allowed"}`, http.StatusMethodNotAllowed)
		return
	}

	// 5. 高级 Wi-Fi 共享与访客隔离 (/air-api/system/wifi-advanced)
	if r.URL.Path == "/air-api/system/wifi-advanced" {
		extrasManager.ServeWifiAdvanced(w, r)
		return
	}

	// 6. 13 路 LED 灯语与物理按键交互 (/air-api/system/led)
	if r.URL.Path == "/air-api/system/led" {
		extrasManager.ServeLEDAndKey(w, r)
		return
	}

	http.NotFound(w, r)
}

const modeCfgFile = "/mnt/data/mode.cfg"

func (s *systemService) getUSBMode() string {
	b, err := os.ReadFile(modeCfgFile)
	if err == nil {
		switch strings.TrimSpace(string(b)) {
		case "1":
			return "ncm"
		case "2":
			return "ecm"
		case "3":
			return "rndis"
		case "6", "7":
			return "mbim"
		}
	}
	// 备用兼容判断
	if b, err := os.ReadFile("/mnt/data/usb_mode.cfg"); err == nil {
		m := strings.TrimSpace(string(b))
		if m != "" {
			return m
		}
	}
	return "rndis"
}

func (s *systemService) setUSBMode(mode string) error {
	mode = strings.ToLower(strings.TrimSpace(mode))
	var modeNum string
	switch mode {
	case "ncm":
		modeNum = "1"
	case "ecm":
		modeNum = "2"
	case "rndis":
		modeNum = "3"
	case "mbim":
		modeNum = "6"
	default:
		return fmt.Errorf("不支持的 USB 网卡模式: %s", mode)
	}

	// 1. 写入美格/展锐春藤 V510 原厂持久化模式文件
	_ = os.WriteFile(modeCfgFile, []byte(modeNum+"\n"), 0644)
	_ = os.WriteFile("/mnt/data/usb_mode.cfg", []byte(mode+"\n"), 0644)

	// 2. 异步在独立子进程中触发 USB Gadget 重枚举并自愈网桥与 adbd
	go func() {
		extraRestore := ""
		if mode != "mbim" {
			extraRestore = `killall -9 mbim-daemon change_mbim.sh 2>/dev/null || true
/usr/bin/rwini.sh /mnt/data/mbimmode.ini property startmbim 0 2>/dev/null || true
if ! pidof sprdrild >/dev/null 2>&1; then
    /etc/init.d/sprdrild-init start 2>/dev/null || true
    sleep 2
fi
`
		}
		script := fmt.Sprintf(`#!/bin/sh
%secho %s > /mnt/data/mode.cfg
/bin/sh /usr/bin/PRJ_udx710_modules.sh
sleep 1
if [ -d /sys/kernel/config/usb_gadget/g1 ]; then
    echo 29100000.dwc3 > /sys/kernel/config/usb_gadget/g1/UDC 2>/dev/null
fi
sleep 2
for iface in sipa_usb0 usb0; do
    ifconfig $iface up 2>/dev/null
    brctl addif tether $iface 2>/dev/null
done
connmanctl enable gadget 2>/dev/null
/etc/init.d/adbd-init start 2>/dev/null
`, extraRestore, modeNum)

		_ = os.WriteFile("/tmp/apply_usb_mode.sh", []byte(script), 0755)
		_, _ = runCmdTimeout(20*time.Second, "sh", "/tmp/apply_usb_mode.sh")
		if mode != "mbim" {
			syncOfonoDataConnection()
		}
	}()

	return nil
}
