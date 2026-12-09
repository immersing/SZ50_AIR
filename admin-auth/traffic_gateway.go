package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"os/exec"
	"strconv"
	"strings"
	"sync"
	"time"
)

// TrafficCgiStats 原厂 get_stats 兼容结构
type TrafficCgiStats struct {
	TodayResult   string `json:"today_result"`
	MonthResult   string `json:"month_result"`
	SetfxXianzhi  string `json:"setfxxianzhi"`
	XianzhiResult string `json:"xianzhi_result"`
	CompareResult string `json:"compare_result"`
	FlightStatus  string `json:"flight_status"`
	CurrentLimit  string `json:"current_limit"`
	LimitEnabled  string `json:"limit_enabled"`
	ServiceStatus string `json:"service_status"`
	VnstatdStatus string `json:"vnstatd_status"`
	// 扩展高频实时网速 (用于 WebSocket/SSE 推送)
	RxSpeedBps uint64 `json:"rx_speed_bps,omitempty"`
	TxSpeedBps uint64 `json:"tx_speed_bps,omitempty"`
	Timestamp  int64  `json:"timestamp,omitempty"`
}

type trafficGatewayManager struct {
	mu           sync.RWMutex
	statsCache    TrafficCgiStats
	wifiCache     map[string]string
	netModeCache  map[string]string
	lastUpdate    time.Time
	lastCgiUpdate time.Time
	clientsMu     sync.Mutex
	sseClients    map[chan []byte]bool

	// 速度采样（独立锁防止后台 ticker 与 HandleCGI 异步调用产生并发读写竞争）
	sampleMu       sync.Mutex
	lastSampleTime time.Time
	lastRxBytes    uint64
	lastTxBytes    uint64
	curRxSpeed     uint64
	curTxSpeed     uint64
}

var trafficGateway = &trafficGatewayManager{
	wifiCache:    make(map[string]string),
	netModeCache: make(map[string]string),
	sseClients:   make(map[chan []byte]bool),
}

func (m *trafficGatewayManager) start() {
	go m.backgroundLoop()
}

func (m *trafficGatewayManager) hasSSEClients() bool {
	m.clientsMu.Lock()
	n := len(m.sseClients)
	m.clientsMu.Unlock()
	return n > 0
}

// 后台定期采集流量与 WiFi 状态；无人浏览后台时自动降频，消除全天候高频子进程 fork
func (m *trafficGatewayManager) backgroundLoop() {
	ticker := time.NewTicker(1500 * time.Millisecond)
	defer ticker.Stop()

	// 初始先跑一次
	m.updateOnce()

	idleTick := 0
	for range ticker.C {
		if systemManager != nil && systemManager.shouldPauseNonSpeedPolling() {
			continue
		}
		if !m.hasSSEClients() && !isWebUIActive(30*time.Second) {
			idleTick++
			if idleTick < 4 {
				continue
			}
		}
		idleTick = 0
		m.updateOnce()
	}
}

// 采集 /proc/net/dev 中 sipa_eth0 / tether 的流量字节
func readInterfaceBytes(iface string) (rx uint64, tx uint64) {
	f, err := os.Open("/proc/net/dev")
	if err != nil {
		return 0, 0
	}
	defer f.Close()

	scanner := bufio.NewScanner(f)
	for scanner.Scan() {
		line := strings.TrimSpace(scanner.Text())
		if strings.HasPrefix(line, iface+":") {
			parts := strings.Fields(line[len(iface)+1:])
			if len(parts) >= 9 {
				rx, _ = strconv.ParseUint(parts[0], 10, 64)
				tx, _ = strconv.ParseUint(parts[8], 10, 64)
				return rx, tx
			}
		}
	}
	return 0, 0
}

// checkProcessRunning 直接通过 /proc/<pid>/comm 检测指定进程是否存活（零外部进程开销）
func checkProcessRunning(name string) bool {
	entries, err := os.ReadDir("/proc")
	if err != nil {
		return false
	}
	for _, e := range entries {
		if !e.IsDir() {
			continue
		}
		pidName := e.Name()
		if len(pidName) == 0 || pidName[0] < '0' || pidName[0] > '9' {
			continue
		}
		if comm, err := os.ReadFile("/proc/" + pidName + "/comm"); err == nil {
			if strings.TrimSpace(string(comm)) == name {
				return true
			}
		}
	}
	return false
}

// queryRealNetworkMode 从 oFono RadioSettings 或 AT 查询真实网络制式状态
func queryRealNetworkMode() map[string]string {
	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
	defer cancel()
	out, err := exec.CommandContext(ctx, "dbus-send", "--system", "--print-reply",
		"--dest=org.ofono", "/ril_0", "org.ofono.RadioSettings.GetProperties").Output()
	if err == nil {
		s := string(out)
		switch {
		case strings.Contains(s, `"nr-only"`), strings.Contains(s, `"nr"`):
			return map[string]string{
				"network_mode": "5G 模式",
				"mode_code":    "nr",
				"mode_desc":    "优先或锁定 5G NR 网络",
			}
		case strings.Contains(s, `"lte"`):
			return map[string]string{
				"network_mode": "4G LTE",
				"mode_code":    "lte",
				"mode_desc":    "4G LTE 网络制式",
			}
		case strings.Contains(s, `"any"`):
			return map[string]string{
				"network_mode": "自动模式",
				"mode_code":    "any",
				"mode_desc":    "自动选择 4G/5G 网络",
			}
		}
	}
	if netData, err := atEngine.GetNetwork(); err == nil && netData != nil {
		if strings.EqualFold(netData.Technology, "nr") {
			return map[string]string{
				"network_mode": "5G NR",
				"mode_code":    "nr",
				"mode_desc":    "当前驻留 5G NR 网络",
			}
		}
		if strings.EqualFold(netData.Technology, "lte") {
			return map[string]string{
				"network_mode": "4G LTE",
				"mode_code":    "lte",
				"mode_desc":    "当前驻留 4G LTE 网络",
			}
		}
	}
	return map[string]string{
		"network_mode": "未知",
		"mode_code":    "unknown",
		"mode_desc":    "暂未读取到基带制式",
	}
}

func (m *trafficGatewayManager) updateOnce() {
	now := time.Now()

	// 1. 读取实时网速
	rxB, txB := readInterfaceBytes("sipa_eth0")
	if rxB == 0 && txB == 0 {
		rxB, txB = readInterfaceBytes("tether")
	}

	var rxSpeed, txSpeed uint64
	m.sampleMu.Lock()
	if !m.lastSampleTime.IsZero() && now.After(m.lastSampleTime) {
		deltaSec := now.Sub(m.lastSampleTime).Seconds()
		if deltaSec > 0.5 {
			if rxB >= m.lastRxBytes {
				rxSpeed = uint64(float64(rxB-m.lastRxBytes) / deltaSec)
			}
			if txB >= m.lastTxBytes {
				txSpeed = uint64(float64(txB-m.lastTxBytes) / deltaSec)
			}
		}
	}
	m.lastSampleTime = now
	m.lastRxBytes = rxB
	m.lastTxBytes = txB
	m.curRxSpeed = rxSpeed
	m.curTxSpeed = txSpeed
	m.sampleMu.Unlock()

	// 2. 读取 traffic.ini
	limit := "1000"
	flight := "0"
	if b, err := os.ReadFile("/webui/traffic.ini"); err == nil {
		for _, line := range strings.Split(string(b), "\n") {
			line = strings.TrimSpace(line)
			if strings.HasPrefix(line, "liuliang=") {
				limit = strings.TrimPrefix(line, "liuliang=")
			} else if strings.HasPrefix(line, "feixing=") {
				flight = strings.TrimPrefix(line, "feixing=")
			}
		}
	}

	// 3. 读取 vnstat（保留上次有效值，若尚未获取则为空占位，避免展示虚假测试数据）
	m.mu.RLock()
	todayStr := m.statsCache.TodayResult
	monthStr := m.statsCache.MonthResult
	usagePct := m.statsCache.CompareResult
	m.mu.RUnlock()
	if todayStr == "" {
		todayStr = "暂无统计数据"
	}
	if monthStr == "" {
		monthStr = "暂无统计数据"
	}
	if usagePct == "" {
		usagePct = "使用情况：--"
	}

	// 按需节流调用原生 traffic.cgi 获取统计（活跃浏览时 >=4.5s 一次，空闲待机 >=60s 一次），消除日均 5.7 万次 fork
	cgiInterval := 60 * time.Second
	if m.hasSSEClients() || isWebUIActive(30*time.Second) {
		cgiInterval = 4500 * time.Millisecond
	}
	m.mu.RLock()
	needCgi := m.lastCgiUpdate.IsZero() || time.Since(m.lastCgiUpdate) >= cgiInterval
	m.mu.RUnlock()
	if needCgi {
		cgiCtx, cgiCancel := context.WithTimeout(context.Background(), 4*time.Second)
		cgiCmd := exec.CommandContext(cgiCtx, "/bin/sh", "-c", "cd /webui && QUERY_STRING='action=get_stats' ./cgi-bin/traffic.cgi 2>/dev/null")
		out, err := cgiCmd.Output()
		cgiCancel()
		m.mu.Lock()
		m.lastCgiUpdate = time.Now()
		m.mu.Unlock()
		if err == nil {
			if idx := bytes.Index(out, []byte("{")); idx >= 0 {
				var orig TrafficCgiStats
				if json.Unmarshal(out[idx:], &orig) == nil && orig.TodayResult != "" {
					todayStr = orig.TodayResult
					monthStr = orig.MonthResult
					usagePct = orig.CompareResult
					limit = orig.CurrentLimit
				}
			}
		}
	}

	flightDesc := "飞行模式已禁用"
	if flight == "1" {
		flightDesc = "飞行模式已启用"
	}

	limitDesc := "流量限制：已禁用"
	if limit != "" && limit != "0" {
		limitDesc = fmt.Sprintf("流量限制：%s GiB", limit)
	}

	compareResult := usagePct
	if !strings.HasPrefix(compareResult, "使用情况：") {
		compareResult = fmt.Sprintf("使用情况：%s", usagePct)
	}

	svcStatus := "未运行"
	if checkProcessRunning("sing-box") || checkProcessRunning("xray") {
		svcStatus = "运行中"
	}
	vnStatus := "未运行"
	if checkProcessRunning("vnstatd") {
		vnStatus = "运行中"
	}

	stats := TrafficCgiStats{
		TodayResult:   todayStr,
		MonthResult:   monthStr,
		SetfxXianzhi:  "流量限制：已禁用",
		XianzhiResult: limitDesc,
		CompareResult: compareResult,
		FlightStatus:  flightDesc,
		CurrentLimit:  limit,
		LimitEnabled:  "0",
		ServiceStatus: svcStatus,
		VnstatdStatus: vnStatus,
		RxSpeedBps:    rxSpeed,
		TxSpeedBps:    txSpeed,
		Timestamp:     now.Unix(),
	}

	m.mu.Lock()
	m.statsCache = stats
	m.lastUpdate = now
	m.mu.Unlock()

	// 广播给所有流式客户端 (SSE / WebSocket)
	m.broadcastSSE(stats)
}

func (m *trafficGatewayManager) broadcastSSE(stats TrafficCgiStats) {
	m.clientsMu.Lock()
	defer m.clientsMu.Unlock()

	if len(m.sseClients) == 0 {
		return
	}

	payload, err := json.Marshal(stats)
	if err != nil {
		return
	}
	msg := []byte(fmt.Sprintf("data: %s\n\n", payload))

	for ch := range m.sseClients {
		select {
		case ch <- msg:
		default:
			// 避免慢客户端阻塞
		}
	}
}

// HandleCGI 原生接管 /cgi-bin/traffic.cgi
func (m *trafficGatewayManager) HandleCGI(w http.ResponseWriter, r *http.Request) {
	if r.Method == http.MethodOptions {
		w.WriteHeader(http.StatusOK)
		return
	}

	// 提取 action
	action := r.URL.Query().Get("action")
	var postBody []byte
	if r.Method == http.MethodPost {
		postBody, _ = io.ReadAll(r.Body)
		vals, _ := url.ParseQuery(string(postBody))
		if a := vals.Get("action"); a != "" {
			action = a
		}
	}

	w.Header().Set("Content-Type", "application/json; charset=utf-8")

	switch action {
	case "get_stats":
		m.mu.RLock()
		data := m.statsCache
		m.mu.RUnlock()
		_ = json.NewEncoder(w).Encode(data)
		return

	case "get_network_mode":
		_ = json.NewEncoder(w).Encode(queryRealNetworkMode())
		return

	case "switch_sim":
		if r.Method != http.MethodPost {
			http.Error(w, `{"status":"error","message":"method not allowed"}`, http.StatusMethodNotAllowed)
			return
		}
		vals, _ := url.ParseQuery(string(postBody))
		targetSim := strings.ToUpper(strings.TrimSpace(vals.Get("target_sim")))
		if targetSim == "" {
			targetSim = strings.ToUpper(strings.TrimSpace(r.URL.Query().Get("target_sim")))
		}
		slotCmd := ""
		switch targetSim {
		case "SIM1":
			slotCmd = "AT+SPCONFIGSIMSLOT=66051"
		case "SIM2":
			slotCmd = "AT+SPCONFIGSIMSLOT=16777731"
		default:
			_ = json.NewEncoder(w).Encode(map[string]string{"status": "error", "message": "无效的 SIM 卡槽: " + targetSim})
			return
		}
		if _, err := atEngine.ExecAT(slotCmd); err != nil {
			_ = json.NewEncoder(w).Encode(map[string]string{"status": "error", "message": "切换卡槽失败: " + err.Error()})
			return
		}
		_, _ = atEngine.ExecAT("AT+SFUN=2")
		go func() {
			time.Sleep(2500 * time.Millisecond)
			_, _ = atEngine.ExecAT("AT+SFUN=5")
			_, _ = atEngine.ExecAT("AT+CFUN=1")
			syncOfonoDataConnection()
			m.updateOnce()
		}()
		_ = json.NewEncoder(w).Encode(map[string]string{
			"status":  "success",
			"message": "已切换至 " + targetSim + "，正在安全重连网络",
		})
		return

	case "switch_network_mode":
		if r.Method != http.MethodPost {
			http.Error(w, `{"status":"error","message":"method not allowed"}`, http.StatusMethodNotAllowed)
			return
		}
		vals, _ := url.ParseQuery(string(postBody))
		targetMode := strings.ToLower(strings.TrimSpace(vals.Get("target_mode")))
		if targetMode == "" {
			targetMode = strings.ToLower(strings.TrimSpace(r.URL.Query().Get("target_mode")))
		}
		var atCmd, ofonoPref, label string
		switch targetMode {
		case "auto":
			atCmd, ofonoPref, label = "AT+SPTESTMODE=131,3", "any", "自动模式"
		case "5g_only":
			atCmd, ofonoPref, label = "AT+SPTESTMODE=128,1", "nr-only", "仅5G模式"
		case "4g_only":
			atCmd, ofonoPref, label = "AT+SPTESTMODE=3,1", "lte", "仅4G模式"
		default:
			_ = json.NewEncoder(w).Encode(map[string]string{"status": "error", "message": "不支持的网络模式: " + targetMode})
			return
		}
		if _, err := atEngine.ExecAT(atCmd); err != nil {
			_ = json.NewEncoder(w).Encode(map[string]string{"status": "error", "message": "切换制式失败: " + err.Error()})
			return
		}
		go func(pref string) {
			ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
			_ = exec.CommandContext(ctx, "dbus-send", "--system", "--print-reply",
				"--dest=org.ofono", "/ril_0", "org.ofono.RadioSettings.SetProperty",
				"string:TechnologyPreference", "variant:string:"+pref).Run()
			cancel()
			time.Sleep(1500 * time.Millisecond)
			syncOfonoDataConnection()
			m.updateOnce()
		}(ofonoPref)
		_ = json.NewEncoder(w).Encode(map[string]string{
			"status":  "success",
			"message": "已切换至" + label + "，网络正在平稳重附着",
		})
		return

	default:
		// 其他写操作 (toggle_flight, set_limit, switch_sim 等)，交给原生 cgi 执行一次并刷新缓存
		env := os.Environ()
		env = append(env, fmt.Sprintf("REQUEST_METHOD=%s", r.Method))
		env = append(env, fmt.Sprintf("CONTENT_TYPE=%s", r.Header.Get("Content-Type")))
		env = append(env, fmt.Sprintf("CONTENT_LENGTH=%d", len(postBody)))
		env = append(env, fmt.Sprintf("QUERY_STRING=%s", r.URL.RawQuery))

		cgiCtx, cgiCancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cgiCancel()
		cmd := exec.CommandContext(cgiCtx, "/webui/cgi-bin/traffic.cgi")
		cmd.Dir = "/webui"
		cmd.Env = env
		if len(postBody) > 0 {
			cmd.Stdin = bytes.NewReader(postBody)
		}
		out, err := cmd.CombinedOutput()
		if err != nil {
			_ = json.NewEncoder(w).Encode(map[string]string{"status": "error", "message": err.Error()})
			return
		}

		// 剥离 CGI HTTP 头
		if idx := bytes.Index(out, []byte("\r\n\r\n")); idx >= 0 {
			out = out[idx+4:]
		} else if idx := bytes.Index(out, []byte("\n\n")); idx >= 0 {
			out = out[idx+2:]
		}

		w.Write(out)

		// 异步刷新一次状态
		go func() {
			time.Sleep(300 * time.Millisecond)
			m.updateOnce()
		}()
		return
	}
}

// ServeStream 原生 SSE (Server-Sent Events) 流式推送接口 (/air-api/traffic/stream)
func (m *trafficGatewayManager) ServeStream(w http.ResponseWriter, r *http.Request) {
	flusher, ok := w.(http.Flusher)
	if !ok {
		http.Error(w, "Streaming unsupported", http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")

	clientChan := make(chan []byte, 16)
	m.clientsMu.Lock()
	m.sseClients[clientChan] = true
	m.clientsMu.Unlock()

	defer func() {
		m.clientsMu.Lock()
		delete(m.sseClients, clientChan)
		close(clientChan)
		m.clientsMu.Unlock()
	}()

	// 连上后立即推一次当前数据
	m.mu.RLock()
	initData, _ := json.Marshal(m.statsCache)
	m.mu.RUnlock()
	fmt.Fprintf(w, "data: %s\n\n", initData)
	flusher.Flush()

	notify := r.Context().Done()
	for {
		select {
		case <-notify:
			return
		case msg := <-clientChan:
			w.Write(msg)
			flusher.Flush()
		}
	}
}
