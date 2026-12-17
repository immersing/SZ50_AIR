package main

import (
	"context"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"math"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
)

type ScannedNetwork struct {
	BSSID     string `json:"bssid"`
	SSID      string `json:"ssid"`
	Freq      int    `json:"freq"`
	Channel   int    `json:"channel"`
	Band      string `json:"band"`      // "2.4G" or "5G"
	RSSI      int    `json:"rssi"`
	Flags     string `json:"flags"`
	Bandwidth int    `json:"bandwidth"` // MHz: 20 / 40 / 80 / 160
}

type ChannelScore struct {
	Channel int `json:"channel"`
	Score   int `json:"score"` // 0-100 (100 = cleanest, 0 = congested)
	APCount int `json:"ap_count"`
	MaxRSSI int `json:"max_rssi"`
}

type RadarResponse struct {
	CurrentChannel     int            `json:"current_channel"`
	CurrentFreq        int            `json:"current_freq"`
	CurrentMode        string         `json:"current_mode"` // "2.4G" or "5G"
	CurrentSSID        string         `json:"current_ssid"`
	RecommendedChannel int            `json:"recommended_channel"`
	BestChannel24G     int            `json:"best_channel_24g"`
	BestChannel5G      int            `json:"best_channel_5g"`
	Networks           []ScannedNetwork `json:"networks"`
	Scores24G          []ChannelScore `json:"scores_24g"`
	Scores5G           []ChannelScore `json:"scores_5g"`
	Timestamp          int64          `json:"timestamp"`
}

type wifiRadarService struct {
	mu                sync.Mutex
	lastScan          time.Time
	lastResult        *RadarResponse
	runCmd            func(string, ...string) (string, error)
	sleep             func(time.Duration)
	softapIniPath     string
	settingsPath      string        // connman settings 路径（空 = 默认 /var/lib/connman/settings；测试可注入）
	lastApplied       int           // 最近一次用户请求生效的信道
	lockWait          time.Duration // 等互斥锁的上限（0 = 默认 3 秒；测试可调小）
	carrierPath       string        // 无线接口 carrier 文件（0 = 默认 /sys/class/net/wlan0/carrier；测试可注入）
	lastDeepRecoverAt time.Time
}

// hotspotCarrier 读无线接口的 carrier 标志：AP 正在广播 = 1，射频下电/热点未起 = 0。
// 第二个返回值表示「是否成功读到」—— 读不到时（开发机、单元测试）调用方应回退到 connman 判据。
func (s *wifiRadarService) hotspotCarrier() (bool, bool) {
	path := s.carrierPath
	if path == "" {
		path = "/sys/class/net/wlan0/carrier"
	}
	b, err := os.ReadFile(path)
	if err != nil {
		return false, false
	}
	v := strings.TrimSpace(string(b))
	if v != "0" && v != "1" {
		return false, false
	}
	return v == "1", true
}

// waitHotspotUp 轮询直到热点真的在广播或超时；读不到 carrier/status 时直接返回 true。
// 实机特性（紫光展锐）：未连入无线客户端时 carrier 恒为 0，不能仅依赖 carrier，
// 必须同时优先以 tetheringUp (wpa_cli mode=AP / COMPLETED) 或 carrier=1 判定热点广播。
func (s *wifiRadarService) waitHotspotUp(d time.Duration) bool {
	deadline := time.Now().Add(d)
	for {
		if tetheringUp(s.runCmd) {
			return true
		}
		up, ok := s.hotspotCarrier()
		if ok && up {
			return true
		}
		if !time.Now().Before(deadline) {
			return false
		}
		s.sleep(400 * time.Millisecond)
	}
}

// errWifiBusy：等互斥锁超时。雷达扫描 scanNow() 全程持锁（多轮 wpa_cli scan + 2.5s 等待 +
// 带宽补读，实测持锁 10~30 秒），而 Wi-Fi 开关 / 切频段用的是同一把锁 —— 让它们无脑排队
// 会让请求长时间挂起（旧版前端 fetch 无超时，表现就是「开关卡死打不开」「频域图探测不了」）。
// 现在拿不到锁就快速返回 503 + 明确文案，由前端提示稍后重试。
var errWifiBusy = errors.New("设备正忙（正在执行信道扫描或热点重载），请稍后重试")

// lockWithinBusy 在 lockWait 之内尝试加锁：成功返回 true，超时返回 false（调用方返回 errWifiBusy）。
// 用 TryLock 轮询而不是直接 Lock，是为了给「等锁」设上限。
func (s *wifiRadarService) lockWithinBusy() bool {
	wait := s.lockWait
	if wait <= 0 {
		wait = 3 * time.Second
	}
	deadline := time.Now().Add(wait)
	for {
		if s.mu.TryLock() {
			return true
		}
		if !time.Now().Before(deadline) {
			return false
		}
		time.Sleep(80 * time.Millisecond)
	}
}

func newWifiRadarService() *wifiRadarService {
	return &wifiRadarService{
		runCmd: func(name string, args ...string) (string, error) {
			ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
			defer cancel()
			out, err := exec.CommandContext(ctx, name, args...).CombinedOutput()
			return string(out), err
		},
		sleep:         time.Sleep,
		softapIniPath: "/data/vendor/wifi/hostapd/softap.ini",
	}
}

var wifiRadar = newWifiRadarService()

func freqToChannel(freq int) (int, string) {
	if freq >= 2412 && freq <= 2484 {
		if freq == 2484 {
			return 14, "2.4G"
		}
		return (freq-2412)/5 + 1, "2.4G"
	}
	if freq >= 5180 && freq <= 5825 {
		return (freq - 5000) / 5, "5G"
	}
	return 0, "unknown"
}

// parseBSSBandwidth 从 IE 字节流解析带宽（MHz）。
// HT(45)/HT-OP(61)/VHT-OP(192) 三个 IE 足够覆盖 11n/11ac：
// 11ax 在 5GHz 沿用 VHT Operation 的带宽字段，在 2.4GHz 沿用 HT Operation，无需额外处理。
func parseBSSBandwidth(hexIE string) int {
	hexIE = strings.TrimSpace(hexIE)
	if hexIE == "" {
		return 0
	}
	data, err := hex.DecodeString(hexIE)
	if err != nil || len(data) < 2 {
		return 0
	}
	hasHT := false
	htSecondary := 0
	vhtWidth := -1
	vhtSeg1 := false
	for i := 0; i+2 <= len(data); {
		eid := data[i]
		elen := int(data[i+1])
		if i+2+elen > len(data) {
			break
		}
		body := data[i+2 : i+2+elen]
		switch eid {
		case 45: // HT Capabilities
			if elen >= 2 {
				hasHT = true
			}
		case 61: // HT Operation
			// 注意：body[0] 是 Primary Channel，body[1] 的低两位才是 Secondary Channel Offset
			// （0 = 不使用次信道 = 20MHz，1 = SCA，3 = SCB = 40MHz）。
			// 早期实现误用 body[0] 会拿主信道号当带宽标志 —— 例如主信道 11(0x0b) 会被误判成 40MHz。
			if elen >= 2 {
				htSecondary = int(body[1] & 0x03)
			}
		case 192: // VHT Operation
			// body[0] = Channel Width，body[1] = Center Frequency Segment 0，body[2] = Segment 1。
			// width=1(80MHz) 时若 seg1 非 0，实际是 160MHz（seg0/seg1 分别是两个 80MHz 段的中心频率）
			// —— 实测这类 AP（如 H3C Wi-Fi5）Cellular-Z 报 160MHz，只读 width 会误判成 80MHz。
			if elen >= 1 {
				vhtWidth = int(body[0])
			}
			if elen >= 3 && body[2] != 0 {
				vhtSeg1 = true
			}
		}
		i += 2 + elen
	}
	switch {
	case vhtWidth == 1:
		if vhtSeg1 {
			return 160
		}
		return 80
	case vhtWidth == 2 || vhtWidth == 3:
		return 160
	case vhtWidth == 0:
		if htSecondary != 0 {
			return 40
		}
		return 20
	}
	if htSecondary != 0 {
		return 40
	}
	if hasHT {
		return 20
	}
	return 20 // 11b/g/a 老式 AP 按 20MHz 记
}

// bandwidthWorkers 并发补读带宽的协程数。
// ⚠️ 实测 wpa_supplicant 的 ctrl 接口在并发请求下会**静默失败**（6 路并发时约 7% 的
// `wpa_cli bss` 拿不到 ie，串行则 8/8 全中），失败会被兜底成 20MHz 造成带宽误报。
// 因此并发压到 3 路，并在 bssBandwidth 里带退避重试。
const bandwidthWorkers = 3

// scanPlan 扫描计划：第一轮全频段（覆盖 2.4G 与所有 5G），第二轮只扫 5GHz 的 13 个信道。
// 原因：全信道扫描时每个信道驻留时间短，149-165（UNII-3）这类偏远的信道最容易被"跳过"——
// 实测同一环境下全频段轮只得到 8~9 个 149-165 的 AP，定向再扫一轮后可到 10 个以上，
// 而手机（天线更多、且不承担 AP 广播）能看到 18 个左右。
// ⚠️ 剩下的差距是物理层面的：设备在 AP 模式下只能用抢来的时隙扫描、且为 1x1 单天线，
// 与手机放在不同位置时的接收强度也不同，软件无法完全补齐。
var scanPlan = []string{
	"", // 全频段
	"freq=5180,5200,5220,5240,5260,5280,5300,5320,5745,5765,5785,5805,5825", // 5GHz 定向
}

func (s *wifiRadarService) bssBandwidth(bssid string) int {
	// 带退避重试：wpa_supplicant 的 ctrl 接口在并发/繁忙时会静默返回不含 ie 的结果，
	// 单次失败就把一个 160MHz 的 AP 兜底成 20MHz，因此最多试 3 次。
	for attempt := 0; attempt < 3; attempt++ {
		if attempt > 0 {
			s.sleep(time.Duration(150*attempt) * time.Millisecond)
		}
		out, err := s.runCmd("/usr/sbin/wpa_cli", "-i", "wlan0", "bss", bssid)
		if err != nil {
			continue
		}
		for _, line := range strings.Split(out, "\n") {
			line = strings.TrimSpace(line)
			if strings.HasPrefix(line, "ie=") {
				if bw := parseBSSBandwidth(strings.TrimPrefix(line, "ie=")); bw > 0 {
					return bw
				}
			}
		}
	}
	return 0
}

// fillBandwidths 为每个扫到的 AP 补读真实带宽。
// 三段式：① 并发 3 路快速补读 → ② 对仍取不到的重试（串行，实测串行 8/8 全中，
// 并发的少数静默失败就靠这一步捞回）→ ③ 最终仍无值的按 20MHz 记（最常见的值）。
func (s *wifiRadarService) fillBandwidths(networks []ScannedNetwork) {
	if len(networks) == 0 {
		return
	}
	sem := make(chan struct{}, bandwidthWorkers)
	var wg sync.WaitGroup
	for i := range networks {
		wg.Add(1)
		sem <- struct{}{}
		go func(idx int) {
			defer wg.Done()
			defer func() { <-sem }()
			networks[idx].Bandwidth = s.bssBandwidth(networks[idx].BSSID)
		}(i)
	}
	wg.Wait()

	retryIdx := make([]int, 0, 8)
	for i := range networks {
		if networks[i].Bandwidth <= 0 {
			retryIdx = append(retryIdx, i)
		}
	}
	for _, i := range retryIdx {
		if bw := s.bssBandwidth(networks[i].BSSID); bw > 0 {
			networks[i].Bandwidth = bw
		}
	}
	for i := range networks {
		if networks[i].Bandwidth <= 0 {
			networks[i].Bandwidth = 20
		}
	}
}

func parseScanResults(output string) []ScannedNetwork {
	lines := strings.Split(output, "\n")
	var networks []ScannedNetwork
	seen := make(map[string]bool)

	for _, line := range lines {
		line = strings.TrimSpace(line)
		if line == "" || strings.HasPrefix(line, "bssid") {
			continue
		}
		parts := strings.Split(line, "\t")
		if len(parts) < 4 {
			continue
		}
		bssid := strings.TrimSpace(parts[0])
		freq, err1 := strconv.Atoi(strings.TrimSpace(parts[1]))
		rssi, err2 := strconv.Atoi(strings.TrimSpace(parts[2]))
		if err1 != nil || err2 != nil {
			continue
		}
		flags := parts[3]
		ssid := ""
		if len(parts) >= 5 {
			ssid = strings.TrimSpace(parts[4])
		}

		ch, band := freqToChannel(freq)
		if ch == 0 {
			continue
		}

		// Deduplicate by BSSID
		if seen[bssid] {
			continue
		}
		seen[bssid] = true

		networks = append(networks, ScannedNetwork{
			BSSID:   bssid,
			SSID:    ssid,
			Freq:    freq,
			Channel: ch,
			Band:    band,
			RSSI:    rssi,
			Flags:   flags,
		})
	}

	// Sort by RSSI descending
	sort.Slice(networks, func(i, j int) bool {
		return networks[i].RSSI > networks[j].RSSI
	})

	return networks
}

func calculateScores(networks []ScannedNetwork) ([]ChannelScore, []ChannelScore, int, int) {
	return calculateScoresWithContext(networks, 0, "", "", "")
}

func calculateScoresWithContext(networks []ScannedNetwork, curCh int, curMode string, curSSID string, curBSSID string) ([]ChannelScore, []ChannelScore, int, int) {
	// 2.4G standard non-overlapping / usable channels: 1 to 13
	channels24G := []int{1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13}
	// 5G usable channels supported by sc2355 SoftAP (including channels 52, 56, 60, 64):
	// ⚠️ DFS 段是可用的（用户实测确认）—— 曾一度把它们当作「不可用」而排除，是误判：
	// 日志里的 `DFS start_dfs_cac() failed` 是**系统已经出问题之后**才产生的现象，不是病因。
	// 已回退，保持 DFS 可推荐/可切换。
	channels5G := []int{36, 40, 44, 48, 52, 56, 60, 64, 149, 153, 157, 161, 165}

	curBSSIDClean := strings.ToLower(strings.TrimSpace(curBSSID))
	curSSIDClean := strings.TrimSpace(curSSID)

	calcForChannels := func(candidateChannels []int, targetBand string, is24G bool) ([]ChannelScore, int) {
		scores := make([]ChannelScore, 0, len(candidateChannels))
		var minInterference float64 = math.MaxFloat64
		bestCh := candidateChannels[0]

		type chDetail struct {
			ch               int
			score            int
			apCount          int
			maxRSSI          int
			effectivePenalty float64
		}
		var details []chDetail

		for _, ch := range candidateChannels {
			var totalEnergy float64 = 0
			apCount := 0
			maxRSSI := -120

			for _, net := range networks {
				if net.Band != targetBand {
					continue
				}

				// Skip own AP signal if captured by active scan
				isSelf := false
				if curBSSIDClean != "" && strings.EqualFold(net.BSSID, curBSSIDClean) {
					isSelf = true
				} else if curSSIDClean != "" && net.SSID == curSSIDClean && net.Channel == curCh && targetBand == curMode {
					isSelf = true
				}
				if isSelf {
					continue
				}

				if is24G {
					diff := math.Abs(float64(net.Channel - ch))
					if diff == 0 {
						// Co-channel interference
						apCount++
						if net.RSSI > maxRSSI {
							maxRSSI = net.RSSI
						}
						energy := math.Pow(10, float64(net.RSSI+100)/10.0)
						totalEnergy += energy
					} else if diff < 5.0 {
						// Adjacent channel bleed (2.4G)
						weight := 1.0 - (diff / 5.0)
						energy := math.Pow(10, float64(net.RSSI+100)/10.0)
						totalEnergy += weight * energy * 0.4
					}
				} else {
					if net.Channel == ch {
						// Co-channel interference (5G)
						apCount++
						if net.RSSI > maxRSSI {
							maxRSSI = net.RSSI
						}
						energy := math.Pow(10, float64(net.RSSI+100)/10.0)
						totalEnergy += energy
					} else if math.Abs(float64(net.Channel-ch)) <= 4 {
						// Adjacent 5G channel bleed (minor)
						weight := 0.1
						energy := math.Pow(10, float64(net.RSSI+100)/10.0)
						totalEnergy += weight * energy
					}
				}
			}

			// Clean scoring logic:
			// 100 = completely clean (0 AP, 0 energy)
			var score int
			if apCount == 0 {
				if totalEnergy == 0 {
					score = 100
				} else {
					// Slight bleed penalty (at most 5-8 points)
					bleedPenalty := int(math.Min(8.0, totalEnergy/300.0))
					score = 100 - bleedPenalty
					if score < 92 {
						score = 92
					}
				}
				maxRSSI = 0
			} else {
				// Co-channel APs exist: must penalize noticeably!
				// Base penalty: 12 points per co-channel AP (capped at 30)
				basePenalty := apCount * 12
				if basePenalty > 30 {
					basePenalty = 30
				}
				// RSSI energy penalty
				energyPenalty := int(math.Min(50.0, totalEnergy/250.0))
				score = 100 - basePenalty - energyPenalty
				// Capped at 85 so an occupied channel NEVER scores higher than an empty one!
				if score > 85 {
					score = 85
				}
				if score < 10 {
					score = 10
				}
			}

			// Priority & Interference weight for best channel selection
			isPreferred24G := ch == 1 || ch == 6 || ch == 11
			effectivePenalty := totalEnergy + float64(apCount)*5000.0
			if is24G && !isPreferred24G {
				effectivePenalty += 2000.0 // penalty for non-standard 2.4G channels
			}

			details = append(details, chDetail{
				ch:               ch,
				score:            score,
				apCount:          apCount,
				maxRSSI:          maxRSSI,
				effectivePenalty: effectivePenalty,
			})

			scores = append(scores, ChannelScore{
				Channel: ch,
				Score:   score,
				APCount: apCount,
				MaxRSSI: maxRSSI,
			})
		}

		// Find candidate with lowest effective penalty
		for _, d := range details {
			if d.effectivePenalty < minInterference {
				minInterference = d.effectivePenalty
				bestCh = d.ch
			}
		}

		// Hysteresis / Stability Protection:
		// If current channel is in this band and is clean or nearly identical to the best candidate,
		// avoid recommending unnecessary channel changes (which drop active connections).
		if targetBand == curMode && curCh > 0 {
			var curDetail *chDetail
			for i := range details {
				if details[i].ch == curCh {
					curDetail = &details[i]
					break
				}
			}
			if curDetail != nil {
				var bestDetail *chDetail
				for i := range details {
					if details[i].ch == bestCh {
						bestDetail = &details[i]
						break
					}
				}
				if bestDetail != nil && curDetail.score >= bestDetail.score {
					bestCh = curCh
				} else if curDetail.apCount == 0 && curDetail.score >= 90 {
					bestCh = curCh
				} else if bestDetail != nil && (bestDetail.score-curDetail.score) < 10 {
					bestCh = curCh
				}
			}
		}

		return scores, bestCh
	}

	scores24G, best24G := calcForChannels(channels24G, "2.4G", true)
	scores5G, best5G := calcForChannels(channels5G, "5G", false)

	return scores24G, scores5G, best24G, best5G
}

func (s *wifiRadarService) getCurrentWifi() (int, int, string, string, string) {
	currentChannel := 0
	currentFreq := 0
	currentMode := "5G"
	currentSSID := ""
	currentBSSID := ""
	liveFreq := 0

	// 1. wpa_cli status：SSID / BSSID 与当前工作频段可信；同频段具体信道可能因驱动钩子而不一致。
	out, err := s.runCmd("/usr/sbin/wpa_cli", "-i", "wlan0", "status")
	if err == nil {
		for _, line := range strings.Split(out, "\n") {
			line = strings.TrimSpace(line)
			switch {
			case strings.HasPrefix(line, "freq="):
				if f, e := strconv.Atoi(strings.TrimPrefix(line, "freq=")); e == nil && f > 0 {
					liveFreq = f
				}
			case strings.HasPrefix(line, "ssid="):
				currentSSID = strings.TrimPrefix(line, "ssid=")
			case strings.HasPrefix(line, "bssid="):
				currentBSSID = strings.TrimPrefix(line, "bssid=")
			}
		}
	}

	liveCh, liveBand := freqToChannel(liveFreq)
	bandOfCh := func(ch int) string {
		if ch <= 14 {
			return "2.4G"
		}
		return "5G"
	}

	// 2. 真实射频信道：驱动 sc2355 sprdwl_ng.ko 每次 START_AP 前打印
	//    "sprdwl_hook_reset_channel done, reset channel X -> Y"，Y 才是驱动真正用于建 AP 的信道。
	hookCh := 0
	if dmesgOut, dErr := s.runCmd("/bin/dmesg"); dErr == nil {
		lines := strings.Split(dmesgOut, "\n")
		for i := len(lines) - 1; i >= 0; i-- {
			line := lines[i]
			if !strings.Contains(line, "sprdwl_hook_reset_channel done, reset channel") {
				continue
			}
			idx := strings.Index(line, "-> ")
			if idx == -1 {
				continue
			}
			fields := strings.Fields(strings.TrimSpace(line[idx+3:]))
			if len(fields) == 0 {
				continue
			}
			if v, e := strconv.Atoi(fields[0]); e == nil && v > 0 {
				hookCh = v
				break
			}
		}
	}

	// 3. 读取 connman settings 与 softap.ini（根分区只读时 softap.ini 可能滞留历史旧值，严禁跨频段覆盖）
	settingsPath := s.resolveSettingsPath()
	_, _, cfgMode, cfgCh24, cfgCh5, hasCfg := connmanWifiSettings(settingsPath)
	if currentSSID == "" {
		if data, rErr := os.ReadFile(settingsPath); rErr == nil {
			inWifi := false
			for _, l := range strings.Split(string(data), "\n") {
				trim := strings.TrimSpace(l)
				if strings.HasPrefix(trim, "[") && strings.HasSuffix(trim, "]") {
					inWifi = strings.EqualFold(trim, "[WiFi]")
					continue
				}
				if inWifi && strings.HasPrefix(trim, "Tethering.Identifier=") {
					currentSSID = strings.TrimSpace(strings.TrimPrefix(trim, "Tethering.Identifier="))
					break
				}
			}
		}
	}
	iniCh := s.readSoftapChannel()

	if liveBand == "2.4G" || liveBand == "5G" {
		if hookCh > 0 && bandOfCh(hookCh) == liveBand {
			currentChannel = hookCh
		} else if hasCfg {
			if liveBand == "2.4G" && cfgCh24 >= 1 && cfgCh24 <= 14 {
				currentChannel = cfgCh24
			} else if liveBand == "5G" && cfgCh5 > 14 {
				currentChannel = cfgCh5
			}
		}
		if currentChannel == 0 && iniCh > 0 && bandOfCh(iniCh) == liveBand {
			currentChannel = iniCh
		}
		if currentChannel == 0 && liveCh > 0 {
			currentChannel = liveCh
		}
	} else {
		if hookCh > 0 {
			currentChannel = hookCh
		} else if iniCh > 0 {
			currentChannel = iniCh
		} else if hasCfg {
			if strings.EqualFold(cfgMode, "2.4G") && cfgCh24 >= 1 && cfgCh24 <= 14 {
				currentChannel = cfgCh24
			} else if cfgCh5 > 14 {
				currentChannel = cfgCh5
			} else if cfgCh24 > 0 {
				currentChannel = cfgCh24
			}
		}
	}

	if currentChannel == 0 {
		currentChannel = 44
	}

	// 信道决定频段与频率
	if currentChannel <= 14 {
		currentMode = "2.4G"
	} else {
		currentMode = "5G"
	}
	if currentFreq <= 0 {
		currentFreq = channelToFreq(currentChannel, currentMode)
	}

	return currentChannel, currentFreq, currentMode, currentSSID, currentBSSID
}

// writeSoftapIni 原子写入驱动输入文件：先写临时文件再 rename。
// 直接 O_TRUNC 写有窗口期（掉电/进程被杀会留下 0 字节文件），
// 而空文件会让驱动打印 "Keywords channel not found" 并静默使用内部默认信道（实测 36），
// 表现就是用户看到的"信道自己跳回去了"。
func writeSoftapIni(path string, channel int) error {
	if path == "" || channel <= 0 {
		return nil
	}
	dir := filepath.Dir(path)
	if err := os.MkdirAll(dir, 0755); err != nil {
		return err
	}
	tmp := path + ".tmp"
	if err := os.WriteFile(tmp, []byte(fmt.Sprintf("channel=%d\n", channel)), 0666); err != nil {
		return err
	}
	return os.Rename(tmp, path)
}

// ensureSoftapIni 启动自愈：设备重启/掉电后 softap.ini 可能丢失或变成 0 字节，
// 此时用 connman 里保存的配置值重建它（都没有则回落到 44），并重载一次热点让驱动读到。
func (s *wifiRadarService) ensureSoftapIni() {
	if s.softapIniPath == "" {
		return
	}
	s.sleep(5 * time.Second) // 等开机流程先把热点拉起来
	if s.readSoftapChannel() > 0 {
		return
	}
	channel := connmanChannelFromSettings()
	if channel <= 0 {
		channel = 44
	}
	if err := writeSoftapIni(s.softapIniPath, channel); err != nil {
		return
	}
	go restartTethering(s.runCmd)
}

func (s *wifiRadarService) resolveSettingsPath() string {
	if s.settingsPath != "" {
		return s.settingsPath
	}
	return "/var/lib/connman/settings"
}

// startSoftapWatchdog 周期检查热点广播状态与驱动输入文件。
// 1. 当配置要求热点开启但 wpa_cli 不在 AP+COMPLETED 状态时，先执行第 1 级轻自愈（restartTethering）；
//    若轻自愈失败（典型为夜间休眠唤醒后 connmand 丢掉 AP 能力），间隔 >=10 分钟升级第 2 级深自愈重建 connmand。
// 2. 驱动输入文件 softap.ini 被清空时按当前模式（2.4G / 5G）安全还原有效信道，避免 2.4G 误写 5G 信道。
func (s *wifiRadarService) startSoftapWatchdog() {
	go func() {
		unhealthy := 0
		for {
			time.Sleep(30 * time.Second)

			if !tetherReloadMu.TryLock() {
				unhealthy = 0
				continue
			}
			tetherReloadMu.Unlock()

			cfgEnable, cfgTether, mode, ch24, ch5, hasCfg := connmanWifiSettings(s.resolveSettingsPath())
			shouldRunAP := s.wifiPowered()
			if hasCfg {
				shouldRunAP = cfgEnable && cfgTether
			}

			if shouldRunAP && !tetheringUp(s.runCmd) {
				unhealthy++
				if unhealthy >= 2 {
					unhealthy = 0
					s.mu.Lock()
					s.lastResult = nil
					s.mu.Unlock()
					go func() {
						log.Printf("[WifiWatchdog] SoftAP missing/inactive, running level-1 tether recovery...")
						if restartTethering(s.runCmd) {
							log.Printf("[WifiWatchdog] SoftAP level-1 recovery succeeded")
							return
						}
						s.mu.Lock()
						canDeep := s.lastDeepRecoverAt.IsZero() || time.Since(s.lastDeepRecoverAt) >= 10*time.Minute
						if canDeep {
							s.lastDeepRecoverAt = time.Now()
						}
						s.mu.Unlock()
						if canDeep {
							log.Printf("[WifiWatchdog] SoftAP level-1 recovery failed, escalating to level-2 connmand recovery...")
							_ = os.WriteFile("/dev/kmsg", []byte("[WifiWatchdog] SoftAP level-1 failed, escalating to connmand recovery\n"), 0644)
							if deepRecoverConnmanWifi(s.runCmd) {
								log.Printf("[WifiWatchdog] SoftAP level-2 connmand recovery succeeded")
							} else {
								log.Printf("[WifiWatchdog] SoftAP level-2 connmand recovery finished without AP completion")
							}
						}
					}()
					continue
				}
			} else {
				unhealthy = 0
			}

			// (b) 驱动输入文件自愈
			if s.softapIniPath == "" || !shouldRunAP {
				continue
			}
			if s.readSoftapChannel() > 0 {
				continue
			}
			s.mu.Lock()
			applied := s.lastApplied
			s.mu.Unlock()
			target := resolveFallbackChannel(mode, applied, ch24, ch5)
			if err := writeSoftapIni(s.softapIniPath, target); err == nil {
				s.mu.Lock()
				s.lastResult = nil
				s.mu.Unlock()
				go restartTethering(s.runCmd)
			}
		}
	}()
}

// connmanWifiSettings 解析 /var/lib/connman/settings 的 [WiFi] 段配置
func connmanWifiSettings(path string) (enable, tethering bool, mode string, ch24, ch5 int, ok bool) {
	data, err := os.ReadFile(path)
	if err != nil {
		return false, false, "", 0, 0, false
	}
	inWifi := false
	for _, l := range strings.Split(string(data), "\n") {
		line := strings.TrimSpace(l)
		if strings.HasPrefix(line, "[") && strings.HasSuffix(line, "]") {
			inWifi = strings.EqualFold(line, "[WiFi]")
			continue
		}
		if !inWifi {
			continue
		}
		parts := strings.SplitN(line, "=", 2)
		if len(parts) != 2 {
			continue
		}
		k := strings.TrimSpace(parts[0])
		v := strings.TrimSpace(parts[1])
		switch k {
		case "Enable":
			enable = strings.EqualFold(v, "true")
		case "Tethering":
			tethering = strings.EqualFold(v, "true")
		case "Tethering.Mode":
			mode = v
		case "Tethering.Channel":
			if ch, e := strconv.Atoi(v); e == nil && ch > 0 {
				ch24 = ch
			}
		case "Tethering.5gChannel":
			if ch, e := strconv.Atoi(v); e == nil && ch > 0 {
				ch5 = ch
			}
		}
	}
	return enable, tethering, mode, ch24, ch5, true
}

// resolveFallbackChannel 按当前无线频段计算安全的兜底信道，杜绝 2.4G 模式误写 5G 信道
func resolveFallbackChannel(mode string, lastApplied, ch24, ch5 int) int {
	if strings.EqualFold(strings.TrimSpace(mode), "2.4G") {
		if lastApplied >= 1 && lastApplied <= 14 {
			return lastApplied
		}
		if ch24 >= 1 && ch24 <= 14 {
			return ch24
		}
		return 6
	}
	if lastApplied > 14 {
		return lastApplied
	}
	if ch5 > 14 {
		return ch5
	}
	if ch24 >= 1 && ch24 <= 14 && strings.TrimSpace(mode) == "" {
		return ch24
	}
	return 44
}

// connmanChannelFromSettings 读取 /var/lib/connman/settings 里保存的 5G / 2.4G 信道
func connmanChannelFromSettings() int {
	_, _, mode, ch24, ch5, ok := connmanWifiSettings("/var/lib/connman/settings")
	if !ok {
		return 0
	}
	if strings.EqualFold(mode, "2.4G") && ch24 > 0 {
		return ch24
	}
	if ch5 > 0 {
		return ch5
	}
	return ch24
}

// tetheringUp 判定热点是否真的在广播：以 wpa_supplicant 的 AP COMPLETED 状态为准。
func tetheringUp(runCmd func(string, ...string) (string, error)) bool {
	out, err := runCmd("/usr/sbin/wpa_cli", "-i", "wlan0", "status")
	if err != nil || !strings.Contains(out, "wpa_state=COMPLETED") {
		return false
	}
	if strings.Contains(out, "mode=") && !strings.Contains(out, "mode=AP") {
		return false
	}
	return true
}

// wifiPowered 判定 Wi-Fi 射频是否开启（用户没有主动关掉 Wi-Fi）。
func (s *wifiRadarService) wifiPowered() bool {
	out, err := s.runCmd("/usr/bin/connmanctl", "technologies")
	if err != nil {
		return false
	}
	inWifi := false
	for _, l := range strings.Split(out, "\n") {
		trim := strings.TrimSpace(l)
		if strings.HasPrefix(trim, "/net/connman/technology/wifi") {
			inWifi = true
			continue
		}
		if strings.HasPrefix(trim, "/net/connman/technology/") {
			inWifi = false
		}
		if inWifi && strings.EqualFold(trim, "Powered = True") {
			return true
		}
	}
	return false
}

// restartTethering 异步重载热点：热点重启会重建 tether 桥 / USB 链路，
// 同步等待会让调用方的 HTTP 连接被重置（实测前端报 RemoteDisconnected，但其实切换已生效），
// 所以先让响应发出去，再重载射频。
//
// 实机教训（2026-09-26 复盘）：
//   ① off 之后太快 on 会失败 —— 这里等 2.5 秒再拉起（拆 bridge 需要时间）；
//   ② 旧版「重试 3 次就判失败，然后 disable/enable wifi 兜底」是**有害的**：DFS 信道的 CAC
//      需要几十秒，那一刀会打断 CAC；两次切换的 goroutine 交织还会撞出
//      `Add interface to bridge error`。现在改为「耐心轮询 + 全程串行化 + 绝不 disable」。
//   关于历史上「tether wifi on 一直返回 Not supported，热点永久起不来」：一旦发生，
//   软件层已无法恢复（disable/enable/tether/手工 hostapd/rmmod 全试过），只能重启设备 ——
//   所以重点是别让它发生。
// tetherReloadMu 串行化热点重载。restartTethering 是异步 goroutine：若用户在一次切换
// 刚完成时立刻再切一次（这正是「2.4G → 5G 点了没反应」的实际用法），两个 goroutine 会
// 交织操作 tethering —— 一个在 tether off / 拆 bridge，另一个在 tether on / 加 bridge，
// 实测报 `connmand: Add interface to bridge error Operation not supported` 与
// `hostapd_free_hapd_data: Interface wlan0 wasn't started`，热点直接起不来。
// 有了这把锁，后一次重载会等前一次彻底结束（前一次在热点就绪后最多 ~3 秒内返回）。
var tetherReloadMu sync.Mutex

func restartTethering(runCmd func(string, ...string) (string, error)) bool {
	tetherReloadMu.Lock()
	defer tetherReloadMu.Unlock()

	time.Sleep(800 * time.Millisecond)
	_, _ = runCmd("/usr/bin/connmanctl", "tether", "wifi", "off")
	// 拆 bridge 需要时间：太快 on 会让 connman 报 "Operation not supported" 且热点起不来
	time.Sleep(2500 * time.Millisecond)
	deadline := time.Now().Add(100 * time.Second)
	for time.Now().Before(deadline) {
		_, _ = runCmd("/usr/bin/connmanctl", "tether", "wifi", "on")
		for i := 0; i < 3; i++ {
			time.Sleep(1 * time.Second)
			if tetheringUp(runCmd) {
				return true
			}
		}
	}
	return false
}

// deepRecoverConnmanWifi 第 2 级深自愈：当 connmand 丢失 AP 能力或睡眠唤醒僵死导致 tether wifi on 失败时，
// 重载 Wi-Fi 驱动检查 + 重建 connmand 守护 + 重新拉起 gadget/wifi tethering 并同步网桥与代理防火墙。
func deepRecoverConnmanWifi(runCmd func(string, ...string) (string, error)) bool {
	tetherReloadMu.Lock()
	defer tetherReloadMu.Unlock()

	if mods, err := os.ReadFile("/proc/modules"); err == nil && !strings.Contains(string(mods), "sprdwl_ng") {
		_, _ = runCmd("/sbin/modprobe", "sprdwl_ng")
		time.Sleep(2 * time.Second)
	}

	_, _ = runCmd("/bin/sh", "-c", "killall -9 connmand 2>/dev/null || true")
	time.Sleep(3 * time.Second)
	_, _ = runCmd("/bin/sh", "-c", "nohup /usr/sbin/connmand -n -d >/dev/null 2>&1 </dev/null &")

	// 最多等待 15 秒待 connmand DBus 就绪
	for i := 0; i < 15; i++ {
		time.Sleep(1 * time.Second)
		if out, err := runCmd("/usr/bin/connmanctl", "technologies"); err == nil && strings.Contains(out, "/net/connman/technology/") {
			break
		}
	}

	_, _ = runCmd("/usr/bin/connmanctl", "enable", "gadget")
	_, _ = runCmd("/usr/bin/connmanctl", "tether", "gadget", "on")
	_, _ = runCmd("/usr/bin/connmanctl", "enable", "wifi")
	time.Sleep(2 * time.Second)

	ok := false
	for i := 0; i < 10; i++ {
		_, _ = runCmd("/usr/bin/connmanctl", "tether", "wifi", "on")
		time.Sleep(3 * time.Second)
		if tetheringUp(runCmd) {
			ok = true
			break
		}
	}
	bridgeManager.reconcileOnEvent()
	return ok
}

// readSoftapChannel 读取驱动输入文件里的信道（sc2355 sprdwl_ng.ko 建 AP 时读它）
func (s *wifiRadarService) readSoftapChannel() int {
	if s.softapIniPath == "" {
		return 0
	}
	data, err := os.ReadFile(s.softapIniPath)
	if err != nil {
		return 0
	}
	for _, line := range strings.Split(string(data), "\n") {
		line = strings.TrimSpace(line)
		if strings.HasPrefix(line, "channel=") {
			v := strings.TrimSpace(strings.TrimPrefix(line, "channel="))
			if ch, e := strconv.Atoi(v); e == nil && ch > 0 {
				return ch
			}
		}
	}
	return 0
}

func (s *wifiRadarService) scanNow() (*RadarResponse, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	// Return cached if scanned within 5 seconds
	if s.lastResult != nil && time.Since(s.lastScan) < 5*time.Second {
		return s.lastResult, nil
	}

	// 主动扫描：按 scanPlan 跑多轮并按 BSSID 合并（同 BSSID 取信号较强的一次；
	// 同名同信道不同 MAC 的 AP 各自保留），显著提高覆盖率。
	merged := map[string]ScannedNetwork{}
	for round, freqArg := range scanPlan {
		if round > 0 {
			s.sleep(600 * time.Millisecond)
		}
		if freqArg == "" {
			_, _ = s.runCmd("/usr/sbin/wpa_cli", "-i", "wlan0", "scan")
		} else {
			_, _ = s.runCmd("/usr/sbin/wpa_cli", "-i", "wlan0", "scan", freqArg)
		}
		s.sleep(2500 * time.Millisecond)

		out, err := s.runCmd("/usr/sbin/wpa_cli", "-i", "wlan0", "scan_results")
		if err != nil {
			continue
		}
		for _, n := range parseScanResults(out) {
			if n.BSSID == "" {
				continue
			}
			if prev, ok := merged[n.BSSID]; !ok || n.RSSI > prev.RSSI {
				merged[n.BSSID] = n
			}
		}
	}
	if len(merged) == 0 {
		// 实测（2026-09-26）：设备以 AP 模式运行时，驱动对扫描命令直接回
		// SPRDWL_CMD_STATUS_ARG_ERROR，sprdwl_event_scan_done error!，scan_results 恒为空
		// （/mnt/data/yocto.log 可见）。这不是前端或网关的问题，给一句可操作的中文原因，
		// 别让用户只看到英文的 "scan failed: no results"。
		return nil, fmt.Errorf("无线驱动未返回扫描结果（热点处于 AP 模式时偶发，重启 Wi-Fi 或设备后可恢复）")
	}

	networks := make([]ScannedNetwork, 0, len(merged))
	for _, n := range merged {
		networks = append(networks, n)
	}
	sort.Slice(networks, func(i, j int) bool { return networks[i].RSSI > networks[j].RSSI })
	s.fillBandwidths(networks)
	curCh, curFreq, curMode, curSSID, curBSSID := s.getCurrentWifi()
	scores24G, scores5G, best24G, best5G := calculateScoresWithContext(networks, curCh, curMode, curSSID, curBSSID)

	recCh := best5G
	if curMode == "2.4G" {
		recCh = best24G
	}

	resp := &RadarResponse{
		CurrentChannel:     curCh,
		CurrentFreq:        curFreq,
		CurrentMode:        curMode,
		CurrentSSID:        curSSID,
		RecommendedChannel: recCh,
		BestChannel24G:     best24G,
		BestChannel5G:      best5G,
		Networks:           networks,
		Scores24G:          scores24G,
		Scores5G:           scores5G,
		Timestamp:          time.Now().Unix(),
	}

	s.lastScan = time.Now()
	s.lastResult = resp
	return resp, nil
}

func channelToFreq(channel int, band string) int {
	if band == "2.4G" || (band == "" && channel <= 14) {
		if channel >= 1 && channel <= 13 {
			return 2412 + (channel-1)*5
		}
		if channel == 14 {
			return 2484
		}
	}
	if channel >= 36 && channel <= 165 {
		return 5000 + channel*5
	}
	return 0
}

func updateConnmanSettingsFile(propKey string, channel int, mode string) {
	settingsPath := "/var/lib/connman/settings"
	data, err := os.ReadFile(settingsPath)
	if err != nil {
		return
	}
	var configKey string
	if propKey == "TetheringChannel" {
		configKey = "Tethering.Channel"
	} else {
		configKey = "Tethering.5gChannel"
	}
	lines := strings.Split(string(data), "\n")
	foundChan := false
	foundMode := (mode == "")
	for i, l := range lines {
		trim := strings.TrimSpace(l)
		if strings.HasPrefix(trim, configKey+"=") {
			lines[i] = fmt.Sprintf("%s=%d", configKey, channel)
			foundChan = true
		}
		if mode != "" && strings.HasPrefix(trim, "Tethering.Mode=") {
			lines[i] = fmt.Sprintf("Tethering.Mode=%s", mode)
			foundMode = true
		}
	}
	if !foundChan {
		for i, l := range lines {
			if strings.TrimSpace(l) == "[WiFi]" {
				lines = append(lines[:i+1], append([]string{fmt.Sprintf("%s=%d", configKey, channel)}, lines[i+1:]...)...)
				foundChan = true
				break
			}
		}
	}
	if !foundMode && mode != "" {
		for i, l := range lines {
			if strings.TrimSpace(l) == "[WiFi]" {
				lines = append(lines[:i+1], append([]string{fmt.Sprintf("Tethering.Mode=%s", mode)}, lines[i+1:]...)...)
				foundMode = true
				break
			}
		}
	}
	_ = os.WriteFile(settingsPath, []byte(strings.Join(lines, "\n")), 0600)
}

func updateConnmanSetting(key, value string) {
	settingsPath := "/var/lib/connman/settings"
	data, err := os.ReadFile(settingsPath)
	if err != nil {
		return
	}
	lines := strings.Split(string(data), "\n")
	found := false
	inWifi := false
	for i, l := range lines {
		trim := strings.TrimSpace(l)
		if strings.HasPrefix(trim, "[") && strings.HasSuffix(trim, "]") {
			inWifi = strings.EqualFold(trim, "[WiFi]")
			continue
		}
		if inWifi && strings.HasPrefix(trim, key+"=") {
			lines[i] = fmt.Sprintf("%s=%s", key, value)
			found = true
			break
		}
	}
	if !found {
		for i, l := range lines {
			if strings.EqualFold(strings.TrimSpace(l), "[WiFi]") {
				lines = append(lines[:i+1], append([]string{fmt.Sprintf("%s=%s", key, value)}, lines[i+1:]...)...)
				found = true
				break
			}
		}
	}
	_ = os.WriteFile(settingsPath, []byte(strings.Join(lines, "\n")), 0600)
}

func (s *wifiRadarService) getWifiPower() (bool, bool, error) {
	out, err := s.runCmd("/usr/bin/connmanctl", "technologies")
	powered := false
	tethering := false
	sawWifi := false
	if err == nil {
		inWifi := false
		for _, l := range strings.Split(out, "\n") {
			trim := strings.TrimSpace(l)
			if strings.HasPrefix(trim, "/net/connman/technology/wifi") {
				inWifi = true
				sawWifi = true
				continue
			} else if strings.HasPrefix(trim, "/net/connman/technology/") {
				inWifi = false
			}
			if inWifi {
				if strings.EqualFold(trim, "Powered = True") {
					powered = true
				}
				if strings.EqualFold(trim, "Tethering = True") {
					tethering = true
				}
			}
		}
	}
	// 只有在根本没解析到 wifi 段时才回落到配置文件，而且必须按 [WiFi] 段解析：
	// 之前用 strings.Contains 全文搜 "Tethering=true" 会命中 [Gadget] 段，
	// 导致关掉 Wi-Fi 后接口依然回报"已启用"。
	if !sawWifi {
		if data, err := os.ReadFile("/var/lib/connman/settings"); err == nil {
			inWifi := false
			for _, l := range strings.Split(string(data), "\n") {
				trim := strings.TrimSpace(l)
				if strings.HasPrefix(trim, "[") && strings.HasSuffix(trim, "]") {
					inWifi = strings.EqualFold(trim, "[WiFi]")
					continue
				}
				if !inWifi {
					continue
				}
				if strings.EqualFold(trim, "Enable=true") {
					powered = true
				}
				if strings.EqualFold(trim, "Tethering=true") {
					tethering = true
				}
			}
		}
	}
	// 权威状态判定：
	// 紫光展锐 SC2355 驱动特性：没有 STA 客户端接入时，carrier 恒为 0！
	// 绝不能单以 carrier=1 判定热点是否存在，否则客户端断开瞬间就会被误判为 Wi-Fi 关闭！
	// 判定优先级：
	// 1. 若 tetheringUp (wpa_cli status 为 COMPLETED) 或 carrier=1，说明热点必然广播中；
	if tetheringUp(s.runCmd) {
		return true, true, nil
	}
	if up, ok := s.hotspotCarrier(); ok && up {
		return true, true, nil
	}
	// 2. 若 connman 显示 Tethering=True，说明在线
	if tethering {
		return true, true, nil
	}
	// 3. 否则根据 Powered 或配置文件状态返回
	return powered, tethering, nil
}

func (s *wifiRadarService) setWifiPower(enable bool) error {
	if !s.lockWithinBusy() {
		return errWifiBusy
	}
	defer s.mu.Unlock()

	if !enable {
		// 关闭 Wi-Fi：走原厂命令 —— connmanctl disable wifi 会真正下电无线射频并让驱动熄灭指示灯
		// （实测：Powered=False / Tethering=False / wifi_green=0，且不会自动恢复）。
		// 不再改写 /var/lib/connman/settings，避免 connman 配置与内存状态打架。
		_, _ = s.runCmd("/usr/bin/connmanctl", "disable", "wifi")
		_ = os.WriteFile("/sys/class/leds/wifi_green/brightness", []byte("0\n"), 0644)
		s.lastResult = nil
		return nil
	}

	// 开启 Wi-Fi: 确保驱动在线并启用射频与点亮指示灯
	if out, _ := s.runCmd("/sbin/lsmod"); !strings.Contains(out, "sprdwl_ng") {
		_, _ = s.runCmd("/sbin/modprobe", "sprdwl_ng")
		s.sleep(600 * time.Millisecond)
	}

	_, _ = s.runCmd("/usr/bin/connmanctl", "enable", "wifi")
	_ = os.WriteFile("/sys/class/leds/wifi_green/brightness", []byte("1\n"), 0644)
	s.sleep(1200 * time.Millisecond)

	// 重新拉起热点；信道由驱动输入文件 softap.ini 决定，disable/enable 不会清掉它，
	// 所以关闭再打开不会丢失用户选定的信道。
	_, _ = s.runCmd("/usr/bin/connmanctl", "tether", "wifi", "on")

	// ★ 复验并兜底：若 3 秒内未就绪，温和补发 tether wifi on，切勿执行 disable wifi
	// （原先执行 disable wifi 导致开关死锁，把热点反复掐死）。
	if !s.waitHotspotUp(3 * time.Second) {
		_, _ = s.runCmd("/usr/bin/connmanctl", "tether", "wifi", "on")
		_ = s.waitHotspotUp(4 * time.Second)
	}

	// ★ 保护 tether 网桥：确保 wlan0 桥接在 tether 网桥中（防止手机连上热点无法分配 IP 或断网）
	_, _ = s.runCmd("/sbin/brctl", "addif", "tether", "wlan0")

	s.lastResult = nil
	return nil
}

func (s *wifiRadarService) switchChannel(channel int, mode string) error {
	if !s.lockWithinBusy() {
		return errWifiBusy
	}
	defer s.mu.Unlock()

	if channel <= 0 {
		return fmt.Errorf("无效的信道")
	}


	if mode == "" {
		if channel <= 14 {
			mode = "2.4G"
		} else {
			mode = "5G"
		}
	}
	s.lastApplied = channel

	targetFreq := channelToFreq(channel, mode)
	if targetFreq == 0 {
		return fmt.Errorf("不支持的信道: %d", channel)
	}

	// 1. 写入真实驱动 ini 路径: /data/vendor/wifi/hostapd/softap.ini（原子写，掉电也不会留下空文件）
	_ = writeSoftapIni(s.softapIniPath, channel)

	// 2. 调用原厂 connmanctl 同步切换无线频段模式与信道，并持久化至 /var/lib/connman/settings
	// 注意：仅设 tethering_channel/tethering_5g_channel 不调用 tethering_mode 时，
	// connmand 内存仍停留在原频段，热点重启后无法真正跨 2.4G/5G 切换。
	if mode == "2.4G" || channel <= 14 {
		_, _ = s.runCmd("/usr/bin/connmanctl", "tethering_mode", "2.4")
		_, _ = s.runCmd("/usr/bin/connmanctl", "tethering_channel", strconv.Itoa(channel))
		updateConnmanSettingsFile("TetheringChannel", channel, "2.4G")
	} else {
		_, _ = s.runCmd("/usr/bin/connmanctl", "tethering_mode", "5")
		_, _ = s.runCmd("/usr/bin/connmanctl", "tethering_5g_channel", strconv.Itoa(channel))
		updateConnmanSettingsFile("Tethering5gChannel", channel, "5G")
	}

	// 3. 异步重载热点让新信道生效（同步等待会重置调用方的 HTTP 连接）
	s.lastResult = nil
	go restartTethering(s.runCmd)

	return nil
}

func (s *wifiRadarService) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Cache-Control", "no-store")

	if r.URL.Path == "/air-api/wifi/power" {
		if r.Method == "POST" || r.Method == "PUT" {
			var req struct {
				Enable *bool `json:"enable"`
			}
			if err := json.NewDecoder(r.Body).Decode(&req); err != nil || req.Enable == nil {
				jsonReply(w, 400, map[string]string{"error": "缺少或无效的 enable 参数"})
				return
			}
			if err := s.setWifiPower(*req.Enable); err != nil {
				code := http.StatusInternalServerError
				if errors.Is(err, errWifiBusy) {
					code = http.StatusServiceUnavailable
				}
				jsonReply(w, code, map[string]string{"error": err.Error()})
				return
			}
			statusText := "已开启"
			if !*req.Enable {
				statusText = "已关闭"
			}
			jsonReply(w, 200, map[string]interface{}{
				"status":  "success",
				"enabled": *req.Enable,
				"message": fmt.Sprintf("Wi-Fi 热点%s", statusText),
			})
			return
		}
		enabled, tether, _ := s.getWifiPower()
		curCh, curFreq, curMode, curSSID, _ := s.getCurrentWifi()
		jsonReply(w, 200, map[string]interface{}{
			"enabled":   enabled,
			"tethering": tether,
			"channel":   curCh,
			"freq":      curFreq,
			"mode":      curMode,
			"ssid":      curSSID,
		})
		return
	}

	if r.URL.Path == "/air-api/wifi/channel" {
		if r.Method == "POST" || r.Method == "PUT" {
			var req struct {
				Channel int    `json:"channel"`
				Mode    string `json:"mode"`
			}
			if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
				jsonReply(w, 400, map[string]string{"error": "无效的信道参数"})
				return
			}
			if err := s.switchChannel(req.Channel, req.Mode); err != nil {
				code := http.StatusInternalServerError
				if errors.Is(err, errWifiBusy) {
					code = http.StatusServiceUnavailable
				}
				jsonReply(w, code, map[string]string{"error": err.Error()})
				return
			}
			jsonReply(w, 200, map[string]interface{}{
				"status":  "success",
				"channel": req.Channel,
				"message": fmt.Sprintf("信道已切换至 %d，热点正在重启", req.Channel),
			})
			return
		}
		curCh, curFreq, curMode, curSSID, _ := s.getCurrentWifi()
		jsonReply(w, 200, map[string]interface{}{
			"current_channel": curCh,
			"current_freq":    curFreq,
			"current_mode":    curMode,
			"current_ssid":    curSSID,
		})
		return
	}

	// GET /air-api/wifi/radar
	if r.Method != "GET" {
		http.Error(w, "Method not allowed", 405)
		return
	}

	q := r.URL.Query()
	shouldScan := q.Get("force") == "1" || q.Get("scan") == "1"

	s.mu.Lock()
	cached := s.lastResult
	s.mu.Unlock()

	if !shouldScan {
		if cached != nil {
			jsonReply(w, 200, cached)
			return
		}
		// 无缓存且未要求主动扫描时，只返回当前信道基础信息，不切信道扫描
		curCh, curFreq, curMode, curSSID, _ := s.getCurrentWifi()
		emptyResp := &RadarResponse{
			CurrentChannel: curCh,
			CurrentFreq:    curFreq,
			CurrentMode:    curMode,
			CurrentSSID:    curSSID,
			Networks:       []ScannedNetwork{},
			Scores24G:      []ChannelScore{},
			Scores5G:       []ChannelScore{},
		}
		jsonReply(w, 200, emptyResp)
		return
	}

	resp, err := s.scanNow()
	if err != nil {
		jsonReply(w, 500, map[string]string{"error": err.Error()})
		return
	}

	jsonReply(w, 200, resp)
}
