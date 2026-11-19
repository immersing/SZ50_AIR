package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"os/exec"
	"strings"
	"sync"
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
		out, err := exec.Command(name, args...).CombinedOutput()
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
			_ = os.WriteFile(s.configFile, d, 0644)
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
		_ = os.WriteFile(s.configFile, data, 0644)
	}
	return nil
}

// applyModeLocked 实际下发系统模式调优指令与硬件策略
func (s *systemService) applyModeLocked(targetMode SystemMode) {
	s.mode = targetMode

	// 持久化当前模式
	mcfg := modeConfig{Mode: targetMode}
	if d, err := json.Marshal(mcfg); err == nil {
		_ = os.WriteFile(s.modeFile, d, 0644)
	}

	switch targetMode {
	case ModeDownload:
		// 1. 开展锐 SFP 硬件旁路转发加速 (/proc/net/sfp/enable = 1)，并同步配置
		_ = os.WriteFile("/proc/net/sfp/enable", []byte("1\n"), 0644)
		sfpD, _ := json.Marshal(sfpConfig{Enabled: true})
		_ = os.WriteFile(s.configFile, sfpD, 0644)

		// 2. 彻底卸载 tc 队列与 ifb0 中间重定向设备，消除数据包二次拷贝
		trafficStats.teardown()

		// 3. Wi-Fi 发射功率保持全开 (20dBm = 2000 mBm)
		_, _ = s.runCmd("/usr/sbin/iw", "dev", "wlan0", "set", "txpower", "fixed", "2000")

		// 4. 内核 TCP 大吞吐强化：开启 BBR 拥塞控制 / fq 队列调度，扩大网卡接收队列积压缓冲
		_ = os.WriteFile("/proc/sys/net/ipv4/tcp_congestion_control", []byte("bbr\n"), 0644)
		_ = os.WriteFile("/proc/sys/net/core/netdev_max_backlog", []byte("5000\n"), 0644)
		_ = os.WriteFile("/proc/sys/net/ipv4/tcp_slow_start_after_idle", []byte("0\n"), 0644)

		// 5. 提高网关守护进程调度优先级
		_, _ = s.runCmd("/usr/bin/renice", "-n", "-5", "-p", fmt.Sprintf("%d", os.Getpid()))

	case ModeGame:
		// 1. 开启展锐硬件转发，保障基础吞吐，并同步配置
		_ = os.WriteFile("/proc/net/sfp/enable", []byte("1\n"), 0644)
		sfpD, _ := json.Marshal(sfpConfig{Enabled: true})
		_ = os.WriteFile(s.configFile, sfpD, 0644)

		// 2. 清除限速与 ifb0 队列
		trafficStats.teardown()

		// 3. 将 Wi-Fi 锁死固定在干净信道 56 (5GHz 80MHz 无干扰)
		if wifiRadar != nil {
			_ = wifiRadar.switchChannel(56, "5G")
		}

		// 4. 确保 Wi-Fi 功率充足并关闭 Wi-Fi 省电休眠 (powersave off)
		_, _ = s.runCmd("/usr/sbin/iw", "dev", "wlan0", "set", "power_save", "off")
		_, _ = s.runCmd("/usr/sbin/iw", "dev", "wlan0", "set", "txpower", "fixed", "2000")

		// 5. 电竞 UDP 快速路径与极低抖动优化：增大 UDP 接收缓存，开启 TCP 低延迟标志
		_ = os.WriteFile("/proc/sys/net/ipv4/tcp_low_latency", []byte("1\n"), 0644)
		_ = os.WriteFile("/proc/sys/net/ipv4/udp_rmem_min", []byte("16384\n"), 0644)
		_ = os.WriteFile("/proc/sys/net/ipv4/udp_wmem_min", []byte("16384\n"), 0644)

		// 6. 提至最高电竞进程调度优先级 (nice -10)
		_, _ = s.runCmd("/usr/bin/renice", "-n", "-10", "-p", fmt.Sprintf("%d", os.Getpid()))

	case ModeEco:
		// 1. 开展锐硬件旁路快速处理，降低 CPU 唤醒时间，并同步配置
		_ = os.WriteFile("/proc/net/sfp/enable", []byte("1\n"), 0644)
		sfpD, _ := json.Marshal(sfpConfig{Enabled: true})
		_ = os.WriteFile(s.configFile, sfpD, 0644)

		// 2. 调低 Wi-Fi 发射功率至 13dBm (1300 mBm)，大幅削减射频 PA 功耗，并开启 Wi-Fi 芯片省电睡眠
		_, _ = s.runCmd("/usr/sbin/iw", "dev", "wlan0", "set", "txpower", "fixed", "1300")
		_, _ = s.runCmd("/usr/sbin/iw", "dev", "wlan0", "set", "power_save", "on")

		// 3. 恢复默认内核缓存与 TCP 空闲慢启动（允许连接彻底休眠）
		_ = os.WriteFile("/proc/sys/net/ipv4/tcp_slow_start_after_idle", []byte("1\n"), 0644)

		// 4. 降低网关进程优先级 (nice 10)，释放能耗
		_, _ = s.runCmd("/usr/bin/renice", "-n", "10", "-p", fmt.Sprintf("%d", os.Getpid()))

	case ModeNormal:
		fallthrough
	default:
		s.mode = ModeNormal
		// 恢复常规平衡模式：常规模式下强制关闭 SFP 硬件加速，以确保精准流量采集与设备限速正常工作
		_ = os.WriteFile("/proc/net/sfp/enable", []byte("0\n"), 0644)
		sfpD, _ := json.Marshal(sfpConfig{Enabled: false})
		_ = os.WriteFile(s.configFile, sfpD, 0644)

		// 恢复标准发射功率 (20dBm) 与常规 powersave 状态
		_, _ = s.runCmd("/usr/sbin/iw", "dev", "wlan0", "set", "power_save", "off")
		_, _ = s.runCmd("/usr/sbin/iw", "dev", "wlan0", "set", "txpower", "fixed", "2000")

		// 恢复默认拥塞控制 cubic 与常规队列
		_ = os.WriteFile("/proc/sys/net/ipv4/tcp_congestion_control", []byte("cubic\n"), 0644)
		_ = os.WriteFile("/proc/sys/net/core/netdev_max_backlog", []byte("1000\n"), 0644)

		// 恢复进程常规优先级 (nice 0)
		_, _ = s.runCmd("/usr/bin/renice", "-n", "0", "-p", fmt.Sprintf("%d", os.Getpid()))

		// 重新拉起常规限速与流量统计队列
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
				desc = "极速暴风下载模式：保持代理自选，激活展锐硬件直推与满载射频，直冲极限网速"
			case ModeGame:
				desc = "电竞低延迟模式：保持代理自选，锁死信道56防跳Ping，小包极速直通"
			case ModeEco:
				desc = "极寒长续航模式：保持代理自选，降低发射功率至13dBm，深度节能长续航"
			default:
				desc = "常规平衡模式：全部功能正常运行，支持精准流量采集与限速"
			}
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":          true,
				"mode":        curMode,
				"description": desc,
				"timestamp":   time.Now().Unix(),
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
				"ok":   true,
				"mode": s.getMode(),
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
				"ok":   true,
				"mode": cur,
				"modes": []map[string]string{
					{"id": "rndis", "name": "RNDIS 模式", "desc": "Windows PC 默认高速免驱驱动，兼容性极佳"},
					{"id": "ncm", "name": "NCM 模式", "desc": "新一代网络控制模型，macOS / Linux / Win11 高性能"},
					{"id": "ecm", "name": "ECM 模式", "desc": "标准以太网控制模型，跨平台通用免驱"},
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
			// 清理历史旧日志和旧归档
			_ = exec.Command("sh", "-c", "rm -f /mnt/data/fy/log/*.tar.gz /mnt/data/fy/log/fylog_* /home/root/admin-auth/*.bak* /tmp/*.log").Run()
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":      true,
				"message": "已成功清理设备历史旧日志与临时文件",
			})
			return
		}
		http.Error(w, `{"error":"method not allowed"}`, http.StatusMethodNotAllowed)
		return
	}

	// 5. Sing-box 实验室控制 API (/air-api/singbox/status, /air-api/singbox/start, /air-api/singbox/stop)
	if strings.HasPrefix(r.URL.Path, "/air-api/singbox") {
		sub := strings.TrimPrefix(r.URL.Path, "/air-api/singbox")
		switch sub {
		case "/status":
			out, err := exec.Command("sh", "-c", "pidof sing-box || pidof sing-box-mini").Output()
			pidStr := strings.TrimSpace(string(out))
			running := err == nil && pidStr != ""
			_ = json.NewEncoder(w).Encode(map[string]interface{}{
				"ok":      true,
				"running": running,
				"pid":     pidStr,
				"memory":  "约 12 MB (轻量裁剪)",
			})
			return
		case "/start":
			if r.Method == http.MethodPost {
				_ = exec.Command("sh", "-c", "if [ -x /tmp/sing-box ]; then nohup /tmp/sing-box run -c /tmp/sing-box.json >/tmp/sing-box.log 2>&1 & elif [ -x /home/root/admin-auth/sing-box ]; then nohup /home/root/admin-auth/sing-box run -c /home/root/admin-auth/proxy/config.json >/tmp/sing-box.log 2>&1 & fi").Start()
				_ = json.NewEncoder(w).Encode(map[string]interface{}{
					"ok":      true,
					"message": "已成功启动 Sing-box 内核进程",
				})
				return
			}
		case "/stop":
			if r.Method == http.MethodPost {
				_ = exec.Command("killall", "sing-box", "sing-box-mini").Run()
				_ = json.NewEncoder(w).Encode(map[string]interface{}{
					"ok":      true,
					"message": "已停止 Sing-box 进程",
				})
				return
			}
		}
		http.Error(w, `{"error":"invalid singbox action"}`, http.StatusBadRequest)
		return
	}

	http.NotFound(w, r)
}

const usbModeCfgFile = "/mnt/data/usb_mode.cfg"

func (s *systemService) getUSBMode() string {
	b, err := os.ReadFile(usbModeCfgFile)
	if err == nil {
		m := strings.TrimSpace(string(b))
		if m != "" {
			return m
		}
	}
	return "rndis"
}

func (s *systemService) setUSBMode(mode string) error {
	mode = strings.ToLower(strings.TrimSpace(mode))
	var shMode string
	switch mode {
	case "rndis":
		shMode = "mode0"
	case "ncm":
		shMode = "mode1"
	case "ecm":
		shMode = "mode2"
	default:
		return fmt.Errorf("不支持的 USB 网卡模式: %s", mode)
	}

	_ = os.WriteFile(usbModeCfgFile, []byte(mode+"\n"), 0644)

	// 异步执行切换与网桥自愈
	go func() {
		_, _ = s.runCmd("/bin/sh", "/home/root/usbenum.sh", shMode)
		time.Sleep(1500 * time.Millisecond)
		for _, dev := range []string{"sipa_usb0", "usb0"} {
			_, _ = s.runCmd("/sbin/ifconfig", dev, "up")
			_, _ = s.runCmd("/sbin/brctl", "addif", "tether", dev)
		}
		_, _ = s.runCmd("/usr/bin/connmanctl", "enable", "gadget")
	}()

	return nil
}
