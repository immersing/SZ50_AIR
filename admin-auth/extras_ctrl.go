package main

import (
	"context"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	extrasConfigPath    = "/home/root/admin-auth/extras_config.json"
	connmanSettingsPath = "/var/lib/connman/settings"
)

type ExtrasConfig struct {
	MaxStations    int    `json:"max_stations"`    // 4..16 (default 8)
	GuestIsolate   bool   `json:"guest_isolate"`   // 无线访客隔离（禁访后台与无线互访）
	AllLedOff      bool   `json:"all_led_off"`     // 立即全熄 LED
	NightQuiet     bool   `json:"night_quiet"`     // 夜间自动熄灯
	NightStart     string `json:"night_start"`     // HH:MM, e.g. 23:00
	NightEnd       string `json:"night_end"`       // HH:MM, e.g. 07:00
	ProxyIndicator bool   `json:"proxy_indicator"` // sc27xx:blue 映射透明代理状态
	ButtonAction   string `json:"button_action"`   // none | toggle_proxy | toggle_wifi
}

type ExtrasManager struct {
	mu             sync.Mutex
	cfg            ExtrasConfig
	configPath     string
	settingsPath   string
	ledRoot        string
	started        bool
	inputFd        uintptr
	lastCellHealAt time.Time
	cellHealActive bool
	cachedBearer   string
	lastBearerAt   time.Time
}

var extrasManager = newExtrasManager(extrasConfigPath, connmanSettingsPath, "/sys/class/leds")

func newExtrasManager(cfgPath, settingsPath, ledRoot string) *ExtrasManager {
	return &ExtrasManager{
		configPath:   cfgPath,
		settingsPath: settingsPath,
		ledRoot:      ledRoot,
		cfg: ExtrasConfig{
			MaxStations:    8,
			NightStart:     "23:00",
			NightEnd:       "07:00",
			ProxyIndicator: true,
			ButtonAction:   "triple_proxy",
		},
	}
}

func (em *ExtrasManager) start() {
	em.mu.Lock()
	if em.started {
		em.mu.Unlock()
		return
	}
	em.started = true
	em.loadLocked()
	if curMax := readConnmanMaxStations(em.settingsPath); curMax > 0 {
		em.cfg.MaxStations = curMax
	}
	cfg := em.cfg
	em.mu.Unlock()

	em.applyGuestIsolation(cfg.GuestIsolate)
	em.applyLEDs(cfg, time.Now())

	go func() {
		ticker := time.NewTicker(1 * time.Second)
		defer ticker.Stop()
		startedAt := time.Now()
		for now := range ticker.C {
			em.syncLEDWithTime(now)
			// 启动 10 秒后若蜂窝口仍无 IPv4，每 20 秒节流触发一次轻量自愈
			if now.Sub(startedAt) >= 10*time.Second && !hasIfaceIPv4("sipa_eth0") {
				em.maybeScheduleCellularHeal(now)
			}
		}
	}()

	go em.listenInputKey()
}

func (em *ExtrasManager) syncLED() {
	em.syncLEDWithTime(time.Now())
}

func (em *ExtrasManager) maybeScheduleCellularHeal(now time.Time) {
	em.mu.Lock()
	if em.cellHealActive || (!em.lastCellHealAt.IsZero() && now.Sub(em.lastCellHealAt) < 20*time.Second) {
		em.mu.Unlock()
		return
	}
	em.cellHealActive = true
	em.lastCellHealAt = now
	em.mu.Unlock()

	go func() {
		defer func() {
			em.mu.Lock()
			em.cellHealActive = false
			em.mu.Unlock()
		}()
		healCellularDataIfNeeded()
	}()
}

func (em *ExtrasManager) syncLEDWithTime(now time.Time) {
	em.mu.Lock()
	c := em.cfg
	em.mu.Unlock()
	em.applyLEDs(c, now)
}

func (em *ExtrasManager) loadLocked() {
	b, err := os.ReadFile(em.configPath)
	if err != nil {
		return
	}
	var loaded ExtrasConfig
	if err := json.Unmarshal(b, &loaded); err == nil {
		if loaded.MaxStations < 4 || loaded.MaxStations > 16 {
			loaded.MaxStations = 8
		}
		if loaded.NightStart == "" {
			loaded.NightStart = "23:00"
		}
		if loaded.NightEnd == "" {
			loaded.NightEnd = "07:00"
		}
		if loaded.ButtonAction == "" {
			loaded.ButtonAction = "triple_proxy"
		}
		em.cfg = loaded
	}
}

func (em *ExtrasManager) saveLocked() {
	if b, err := json.MarshalIndent(em.cfg, "", "  "); err == nil {
		_ = writeFileAtomic(em.configPath, b, 0644)
	}
}

func readConnmanMaxStations(path string) int {
	b, err := os.ReadFile(path)
	if err != nil {
		return 0
	}
	re := regexp.MustCompile(`(?m)^Tethering\.MaxStations=(\d+)\s*$`)
	m := re.FindSubmatch(b)
	if len(m) < 2 {
		return 0
	}
	v, err := strconv.Atoi(string(m[1]))
	if err != nil {
		return 0
	}
	return v
}

func writeConnmanMaxStations(path string, maxStations int) error {
	b, err := os.ReadFile(path)
	if err != nil {
		return err
	}
	content := string(b)
	re := regexp.MustCompile(`(?m)^Tethering\.MaxStations=\d+\s*$`)
	line := fmt.Sprintf("Tethering.MaxStations=%d", maxStations)
	if re.MatchString(content) {
		content = re.ReplaceAllString(content, line)
	} else if strings.Contains(content, "[WiFi]") {
		content = strings.Replace(content, "[WiFi]", "[WiFi]\n"+line, 1)
	} else {
		content += "\n[WiFi]\n" + line + "\n"
	}
	return os.WriteFile(path, []byte(content), 0644)
}

func (em *ExtrasManager) applyGuestIsolation(enabled bool) {
	if os.Geteuid() != 0 {
		return
	}
	ports := "80,8080,7681,9998,5555,18080,18081,17681,19998"
	for _, fw := range []string{"iptables", "ip6tables"} {
		// 先清理旧规则，保证幂等
		_, _ = runCmdTimeout(8*time.Second, fw, "-w", "5", "-D", "INPUT", "-m", "physdev", "--physdev-in", "wlan0", "-p", "tcp", "-m", "multiport", "--dports", ports, "-j", "DROP")
		_, _ = runCmdTimeout(8*time.Second, fw, "-w", "5", "-D", "FORWARD", "-m", "physdev", "--physdev-in", "wlan0", "--physdev-out", "wlan0", "-j", "DROP")
		if enabled {
			_, _ = runCmdTimeout(8*time.Second, fw, "-w", "5", "-I", "INPUT", "1", "-m", "physdev", "--physdev-in", "wlan0", "-p", "tcp", "-m", "multiport", "--dports", ports, "-j", "DROP")
			_, _ = runCmdTimeout(8*time.Second, fw, "-w", "5", "-I", "FORWARD", "1", "-m", "physdev", "--physdev-in", "wlan0", "--physdev-out", "wlan0", "-j", "DROP")
		}
	}
}

func parseHHMM(s string) (int, bool) {
	parts := strings.Split(strings.TrimSpace(s), ":")
	if len(parts) != 2 {
		return 0, false
	}
	h, err1 := strconv.Atoi(parts[0])
	m, err2 := strconv.Atoi(parts[1])
	if err1 != nil || err2 != nil || h < 0 || h > 23 || m < 0 || m > 59 {
		return 0, false
	}
	return h*60 + m, true
}

func isInNightWindow(now time.Time, startStr, endStr string) bool {
	s, ok1 := parseHHMM(startStr)
	e, ok2 := parseHHMM(endStr)
	if !ok1 || !ok2 || s == e {
		return false
	}
	cur := now.Hour()*60 + now.Minute()
	if s < e {
		return cur >= s && cur < e
	}
	// 跨午夜，如 23:00 -> 07:00
	return cur >= s || cur < e
}

func setLedSolid(ledRoot, name, val string) {
	trigPath := filepath.Join(ledRoot, name, "trigger")
	if tb, err := os.ReadFile(trigPath); err != nil || !strings.Contains(string(tb), "[none]") {
		_ = os.WriteFile(trigPath, []byte("none"), 0644)
	}
	brPath := filepath.Join(ledRoot, name, "brightness")
	if bb, err := os.ReadFile(brPath); err != nil || strings.TrimSpace(string(bb)) != val {
		_ = os.WriteFile(brPath, []byte(val), 0644)
	}
}

func hasIfaceIPv4(ifaceName string) bool {
	iface, err := net.InterfaceByName(ifaceName)
	if err != nil || (iface.Flags&net.FlagUp) == 0 {
		return false
	}
	addrs, err := iface.Addrs()
	if err != nil {
		return false
	}
	for _, a := range addrs {
		if ipNet, ok := a.(*net.IPNet); ok && ipNet.IP.To4() != nil {
			return true
		}
	}
	return false
}

func isIfaceUp(ifaceName string) bool {
	iface, err := net.InterfaceByName(ifaceName)
	return err == nil && (iface.Flags&net.FlagUp) != 0
}

func isLedTimerActive(ledRoot, name string) bool {
	b, err := os.ReadFile(filepath.Join(ledRoot, name, "trigger"))
	return err == nil && strings.Contains(string(b), "[timer]")
}

func setLedTimer(ledRoot, name, delayOn, delayOff string) {
	if isLedTimerActive(ledRoot, name) {
		onB, err1 := os.ReadFile(filepath.Join(ledRoot, name, "delay_on"))
		offB, err2 := os.ReadFile(filepath.Join(ledRoot, name, "delay_off"))
		if err1 == nil && err2 == nil && strings.TrimSpace(string(onB)) == delayOn && strings.TrimSpace(string(offB)) == delayOff {
			return
		}
	}
	_ = os.WriteFile(filepath.Join(ledRoot, name, "trigger"), []byte("timer"), 0644)
	_ = os.WriteFile(filepath.Join(ledRoot, name, "delay_on"), []byte(delayOn), 0644)
	_ = os.WriteFile(filepath.Join(ledRoot, name, "delay_off"), []byte(delayOff), 0644)
}

func readBatteryState() (pct int, charging bool) {
	pct = 100
	if b, err := os.ReadFile("/sys/class/power_supply/battery/capacity"); err == nil {
		if v, err := strconv.Atoi(strings.TrimSpace(string(b))); err == nil {
			pct = v
		}
	}
	if b, err := os.ReadFile("/sys/class/power_supply/battery/status"); err == nil {
		if strings.EqualFold(strings.TrimSpace(string(b)), "Charging") {
			charging = true
		}
	}
	if charging {
		if b, err := os.ReadFile("/sys/class/power_supply/battery/charger.0/stop_charge"); err == nil {
			if strings.TrimSpace(string(b)) == "1" {
				charging = false
			}
		}
	}
	return pct, charging
}

func queryOfonoBearer() string {
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel()
	out, err := exec.CommandContext(ctx, "dbus-send", "--system", "--print-reply",
		"--dest=org.ofono", "/ril_0", "org.ofono.ConnectionManager.GetProperties").Output()
	if err == nil {
		s := strings.ToLower(string(out))
		if idx := strings.Index(s, `"bearer"`); idx >= 0 {
			sub := s[idx:]
			if len(sub) > 120 {
				sub = sub[:120]
			}
			if strings.Contains(sub, `"lte"`) || strings.Contains(sub, `"eutran"`) {
				return "lte"
			}
			if strings.Contains(sub, `"nr"`) {
				return "nr"
			}
		}
	}
	// 兜底检查 RadioSettings
	ctx2, cancel2 := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel2()
	out2, err2 := exec.CommandContext(ctx2, "dbus-send", "--system", "--print-reply",
		"--dest=org.ofono", "/ril_0", "org.ofono.RadioSettings.GetProperties").Output()
	if err2 == nil {
		s2 := strings.ToLower(string(out2))
		if strings.Contains(s2, `"lte only"`) || strings.Contains(s2, `"lte"`) {
			return "lte"
		}
	}
	return "nr"
}

func setWifiYellowSolid(ledRoot string, enabled bool) {
	if enabled {
		setLedSolid(ledRoot, "wifi_red", "1")
		setLedSolid(ledRoot, "wifi_green", "1")
		return
	}
	setLedSolid(ledRoot, "wifi_red", "0")
	if isIfaceUp("wlan0") {
		setLedSolid(ledRoot, "wifi_green", "1")
	} else {
		setLedSolid(ledRoot, "wifi_green", "0")
	}
}

func (em *ExtrasManager) getCachedBearer(now time.Time) string {
	em.mu.Lock()
	cached := em.cachedBearer
	expired := cached == "" || em.lastBearerAt.IsZero() || now.Sub(em.lastBearerAt) >= 10*time.Second
	em.mu.Unlock()
	if !expired {
		return cached
	}
	bearer := queryOfonoBearer()
	em.mu.Lock()
	em.cachedBearer = bearer
	em.lastBearerAt = now
	em.mu.Unlock()
	return bearer
}

// applyLEDs 由 Go 全量独立接管 13 路 LED，完全替代原厂 /sbin/test
func (em *ExtrasManager) applyLEDs(cfg ExtrasConfig, now time.Time) {
	entries, err := os.ReadDir(em.ledRoot)
	if err != nil {
		return
	}
	quiet := cfg.AllLedOff || (cfg.NightQuiet && isInNightWindow(now, cfg.NightStart, cfg.NightEnd))
	if quiet {
		for _, entry := range entries {
			setLedSolid(em.ledRoot, entry.Name(), "0")
		}
		return
	}

	// 1. 蜂窝状态灯（nr_* / lte_*）：无网亮红灯，5G 亮 nr_green，4G 亮 lte_green
	if !hasIfaceIPv4("sipa_eth0") {
		setLedSolid(em.ledRoot, "nr_green", "0")
		setLedSolid(em.ledRoot, "lte_green", "0")
		setLedSolid(em.ledRoot, "nr_red", "1")
		setLedSolid(em.ledRoot, "lte_red", "1")
	} else {
		bearer := em.getCachedBearer(now)
		setLedSolid(em.ledRoot, "nr_red", "0")
		setLedSolid(em.ledRoot, "lte_red", "0")
		if bearer == "lte" {
			setLedSolid(em.ledRoot, "nr_green", "0")
			setLedSolid(em.ledRoot, "lte_green", "1")
		} else {
			setLedSolid(em.ledRoot, "lte_green", "0")
			setLedSolid(em.ledRoot, "nr_green", "1")
		}
	}

	// 2. 电池电量灯（vbat_*）：充电中亮多暗少闪烁（850ms 亮 / 250ms 灭），<=15% 亮红灯，其余绿灯常亮
	pct, charging := readBatteryState()
	if charging {
		setLedSolid(em.ledRoot, "vbat_red", "0")
		setLedTimer(em.ledRoot, "vbat_green", "850", "250")
	} else if pct <= 15 {
		setLedSolid(em.ledRoot, "vbat_green", "0")
		setLedSolid(em.ledRoot, "vbat_red", "1")
	} else {
		setLedSolid(em.ledRoot, "vbat_red", "0")
		setLedSolid(em.ledRoot, "vbat_green", "1")
	}

	// 3. Wi-Fi 灯（wifi_*）：开启代理且启用指示时黄灯常亮，否则正常绿灯
	proxyOn := cfg.ProxyIndicator && proxyService != nil && proxyService.isRunning()
	setWifiYellowSolid(em.ledRoot, proxyOn)

	// 4. 其余未焊/辅助 LED 保持熄灭
	for _, offName := range []string{"nr_blue", "lte_blue", "sc27xx:red", "sc27xx:green", "sc27xx:blue"} {
		setLedSolid(em.ledRoot, offName, "0")
	}
}

// listenInputKey 使用 EVIOCGRAB 独占抓取 /dev/input/event0：短按 3 下切代理、长按 >=3s 关机（已彻底删除单按休眠）
func (em *ExtrasManager) listenInputKey() {
	for {
		f, err := os.Open("/dev/input/event0")
		if err != nil {
			time.Sleep(5 * time.Second)
			continue
		}
		em.mu.Lock()
		em.inputFd = f.Fd()
		needGrab := em.cfg.ButtonAction != "none"
		em.mu.Unlock()
		grabInputEvent(f.Fd(), needGrab)
		log.Printf("[InputKey] Listening /dev/input/event0 (grab=%v)", needGrab)

		buf := make([]byte, 24)
		var pressAt time.Time
		var lastTrigger time.Time
		var clicks []time.Time
		var clickMu sync.Mutex

		for {
			n, err := f.Read(buf)
			if err != nil || n != 24 {
				log.Printf("[InputKey] event0 read ended: n=%d err=%v", n, err)
				break
			}
			evType := binary.LittleEndian.Uint16(buf[16:18])
			evCode := binary.LittleEndian.Uint16(buf[18:20])
			evValue := int32(binary.LittleEndian.Uint32(buf[20:24]))
			if evType != 1 { // EV_KEY
				continue
			}
			if evValue == 1 {
				pressAt = time.Now()
			} else if evValue == 0 {
				dur := time.Duration(0)
				if !pressAt.IsZero() {
					dur = time.Since(pressAt)
				}
				pressAt = time.Time{}
				log.Printf("[InputKey] key release code=%d dur=%v", evCode, dur)
				// 长按 >= 3 秒：安全关机
				if dur >= 3*time.Second {
					clickMu.Lock()
					clicks = nil
					clickMu.Unlock()
					log.Printf("[InputKey] long press >=3s detected, powering off")
					_ = exec.Command("poweroff").Run()
					continue
				}
				// 仅响应 20ms ~ 1200ms 的短按
				if dur > 0 && (dur < 20*time.Millisecond || dur > 1200*time.Millisecond) {
					continue
				}
				now := time.Now()
				em.mu.Lock()
				action := em.cfg.ButtonAction
				em.mu.Unlock()

				if action == "triple_proxy" {
					clickMu.Lock()
					kept := clicks[:0]
					for _, t := range clicks {
						if now.Sub(t) <= 2500*time.Millisecond {
							kept = append(kept, t)
						}
					}
					clicks = append(kept, now)
					cnt := len(clicks)
					log.Printf("[InputKey] triple_proxy click count=%d/3", cnt)
					if cnt >= 3 && now.Sub(lastTrigger) > 2*time.Second {
						clicks = nil
						lastTrigger = now
						clickMu.Unlock()
						log.Printf("[InputKey] triple_proxy triggered!")
						em.execButtonAction("toggle_proxy")
					} else {
						clickMu.Unlock()
					}
				} else if action != "none" && now.Sub(lastTrigger) > 2*time.Second {
					lastTrigger = now
					em.execButtonAction(action)
				}
			}
		}
		grabInputEvent(f.Fd(), false)
		em.mu.Lock()
		em.inputFd = 0
		em.mu.Unlock()
		_ = f.Close()
		time.Sleep(2 * time.Second)
	}
}

func (em *ExtrasManager) execButtonAction(action string) {
	switch action {
	case "toggle_proxy":
		if proxyService != nil {
			proxyService.mu.Lock()
			proxyService.state.Enabled = !proxyService.state.Enabled
			_ = proxyService.saveState()
			_ = proxyService.applyLocked()
			proxyService.mu.Unlock()
			em.mu.Lock()
			cfg := em.cfg
			em.mu.Unlock()
			em.applyLEDs(cfg, time.Now())
		}
	case "toggle_wifi":
		out, err := runCmdTimeout(8*time.Second, "connmanctl", "technologies")
		if err == nil {
			txt := string(out)
			if strings.Contains(txt, "Powered = True") {
				_, _ = runCmdTimeout(8*time.Second, "connmanctl", "disable", "wifi")
			} else {
				_, _ = runCmdTimeout(8*time.Second, "connmanctl", "enable", "wifi")
			}
		}
	}
}

func (em *ExtrasManager) ServeWifiAdvanced(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	if r.Method == http.MethodGet {
		em.mu.Lock()
		if cur := readConnmanMaxStations(em.settingsPath); cur > 0 {
			em.cfg.MaxStations = cur
		}
		resp := map[string]interface{}{
			"ok":            true,
			"max_stations":  em.cfg.MaxStations,
			"guest_isolate": em.cfg.GuestIsolate,
		}
		em.mu.Unlock()
		_ = json.NewEncoder(w).Encode(resp)
		return
	}
	if r.Method == http.MethodPost || r.Method == http.MethodPut {
		var req struct {
			MaxStations  *int  `json:"max_stations"`
			GuestIsolate *bool `json:"guest_isolate"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, `{"error":"invalid request"}`, http.StatusBadRequest)
			return
		}
		em.mu.Lock()
		if req.MaxStations != nil {
			v := *req.MaxStations
			if v < 4 || v > 16 {
				em.mu.Unlock()
				http.Error(w, `{"error":"最大连接数范围应为 4 到 16"}`, http.StatusBadRequest)
				return
			}
			if err := writeConnmanMaxStations(em.settingsPath, v); err == nil || os.IsNotExist(err) {
				em.cfg.MaxStations = v
			}
		}
		if req.GuestIsolate != nil {
			em.cfg.GuestIsolate = *req.GuestIsolate
		}
		em.saveLocked()
		isolate := em.cfg.GuestIsolate
		maxS := em.cfg.MaxStations
		em.mu.Unlock()

		em.applyGuestIsolation(isolate)
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":            true,
			"max_stations":  maxS,
			"guest_isolate": isolate,
		})
		return
	}
	http.Error(w, `{"error":"method not allowed"}`, http.StatusMethodNotAllowed)
}

func (em *ExtrasManager) ServeLEDAndKey(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	if r.Method == http.MethodGet {
		em.mu.Lock()
		cfg := em.cfg
		em.mu.Unlock()
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":              true,
			"all_led_off":     cfg.AllLedOff,
			"night_quiet":     cfg.NightQuiet,
			"night_start":     cfg.NightStart,
			"night_end":       cfg.NightEnd,
			"proxy_indicator": cfg.ProxyIndicator,
			"button_action":   cfg.ButtonAction,
		})
		return
	}
	if r.Method == http.MethodPost || r.Method == http.MethodPut {
		var req struct {
			AllLedOff      *bool   `json:"all_led_off"`
			NightQuiet     *bool   `json:"night_quiet"`
			NightStart     *string `json:"night_start"`
			NightEnd       *string `json:"night_end"`
			ProxyIndicator *bool   `json:"proxy_indicator"`
			ButtonAction   *string `json:"button_action"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, `{"error":"invalid request"}`, http.StatusBadRequest)
			return
		}
		em.mu.Lock()
		if req.AllLedOff != nil {
			em.cfg.AllLedOff = *req.AllLedOff
		}
		if req.NightQuiet != nil {
			em.cfg.NightQuiet = *req.NightQuiet
		}
		if req.NightStart != nil {
			if _, ok := parseHHMM(*req.NightStart); ok {
				em.cfg.NightStart = strings.TrimSpace(*req.NightStart)
			}
		}
		if req.NightEnd != nil {
			if _, ok := parseHHMM(*req.NightEnd); ok {
				em.cfg.NightEnd = strings.TrimSpace(*req.NightEnd)
			}
		}
		if req.ProxyIndicator != nil {
			em.cfg.ProxyIndicator = *req.ProxyIndicator
		}
		if req.ButtonAction != nil {
			switch *req.ButtonAction {
			case "none", "triple_proxy", "toggle_proxy", "toggle_wifi":
				em.cfg.ButtonAction = *req.ButtonAction
			}
		}
		em.saveLocked()
		cfg := em.cfg
		inFd := em.inputFd
		em.mu.Unlock()

		if inFd != 0 {
			grabInputEvent(inFd, cfg.ButtonAction != "none")
		}
		em.applyLEDs(cfg, time.Now())
		_ = json.NewEncoder(w).Encode(map[string]interface{}{
			"ok":              true,
			"all_led_off":     cfg.AllLedOff,
			"night_quiet":     cfg.NightQuiet,
			"night_start":     cfg.NightStart,
			"night_end":       cfg.NightEnd,
			"proxy_indicator": cfg.ProxyIndicator,
			"button_action":   cfg.ButtonAction,
		})
		return
	}
	http.Error(w, `{"error":"method not allowed"}`, http.StatusMethodNotAllowed)
}
