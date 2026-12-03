package main

import (
	"context"
	"encoding/json"
	"errors"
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
	"unicode/utf8"
)

// wifiDevice 代表网络接入终端的实体模型
// 严格区分两类数据：
// 1. 用户意图属性：Note（由用户显式设置，持久化存储，绝无任何自动篡改或跨设备继承）
// 2. 物理探测属性：Online, Source, Connected, Addresses, LastSeen（100% 来源于底层硬件与驱动实时探针）
type wifiDevice struct {
	MAC       string    `json:"mac"`
	Name      string    `json:"name,omitempty"`      // 探测/推导出的友好设备名称
	Online    bool      `json:"online"`
	Connected *int64    `json:"connected_seconds"`
	Addresses []string  `json:"addresses"`
	Note      string    `json:"note"`
	Source    string    `json:"source,omitempty"` // "wifi" (wlan0) 或 "usb" (sipa_usb0)
	LastSeen  time.Time `json:"last_seen"`
}

// defaultUSBMAC 保留作备注表历史数据兼容参考，不再用于强行覆写实机检测到的真实 USB 宿主机 MAC
const defaultUSBMAC = "fa:73:4d:6b:7b:f7"

// inferDeviceName 根据物理介质、IP 与 MAC 特征推导友好设备名称
func inferDeviceName(d wifiDevice) string {
	if strings.TrimSpace(d.Note) != "" {
		return strings.TrimSpace(d.Note)
	}
	if d.Source == "usb" {
		return "USB 宿主电脑"
	}
	for _, a := range d.Addresses {
		if a == "192.168.0.200" {
			return "电脑终端"
		}
	}
	// 根据 MAC OUI 特征识别常见设备厂商
	m := strings.ToLower(d.MAC)
	if strings.HasPrefix(m, "22:85:6b") || strings.HasPrefix(m, "36:86:04") || strings.HasPrefix(m, "46:78:f0") {
		return "华为设备"
	}
	if strings.HasPrefix(m, "12:c4:6a") || strings.HasPrefix(m, "6e:cd:2b") || strings.HasPrefix(m, "e0:c2:64") {
		return "苹果设备"
	}
	if strings.HasPrefix(m, "42:a1:55") || strings.HasPrefix(m, "ba:2d:aa") {
		return "安卓设备"
	}
	return "Wi-Fi 设备"
}

type deviceService struct {
	mu             sync.Mutex
	devices        map[string]wifiDevice // 当前内存中的全量设备列表（以规范化 MAC 为主键）
	notes          map[string]string     // 唯一权威的用户备注数据库（MAC -> Note，严格独立绑定）
	path           string
	run            func(string, ...string) (string, error)
	sampled        time.Time
	lastWrite      time.Time
	problem        string
	addressWarning bool
	storageWarning bool
}

// canonicalMAC 将 MAC 地址格式化为标准小写冒号分隔形式 (xx:xx:xx:xx:xx:xx)
func canonicalMAC(s string) string {
	m, e := net.ParseMAC(strings.TrimSpace(s))
	if e != nil || len(m) != 6 {
		return ""
	}
	return m.String()
}

// deviceCommand 执行底层系统命令，带严格的超时与容错
func deviceCommand(name string, args ...string) (string, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	b, e := exec.CommandContext(ctx, name, args...).Output()

	// 固件特殊兼容：紫光展锐 SC2355 固件的 wpa_cli all_sta 在遍历完成时可能返回 exit 255，但输出内容是结构化有效的
	var exitError *exec.ExitError
	if name == "/usr/sbin/wpa_cli" && len(args) == 3 && args[2] == "all_sta" && ctx.Err() == nil && errors.As(e, &exitError) && exitError.ExitCode() == 255 && len(exitError.Stderr) == 0 {
		if _, parseError := parseStations(string(b)); parseError == nil {
			e = nil
		}
	}
	return string(b), e
}

// newDeviceService 构造设备管理服务并恢复持久化数据
func newDeviceService(path string) *deviceService {
	s := &deviceService{
		devices: make(map[string]wifiDevice),
		notes:   make(map[string]string),
		path:    path,
		run:     deviceCommand,
	}

	// 1. 读取专属备注持久化文件 (_notes.json)，作为用户备注的最高真值源
	notesPath := strings.TrimSuffix(path, ".json") + "_notes.json"
	if nb, nerr := os.ReadFile(notesPath); nerr == nil {
		var storedNotes map[string]string
		if json.Unmarshal(nb, &storedNotes) == nil {
			for mac, note := range storedNotes {
				cMAC := canonicalMAC(mac)
				cleanNote := strings.TrimSpace(note)
				if cMAC != "" && cleanNote != "" {
					s.notes[cMAC] = cleanNote
				}
			}
		}
	}

	// 2. 读取设备历史运行记录文件 (devices.json)
	if b, e := os.ReadFile(path); e == nil {
		var records []wifiDevice
		if len(b) <= 1<<20 && json.Unmarshal(b, &records) == nil && len(records) <= 256 {
			for _, d := range records {
				cMAC := canonicalMAC(d.MAC)
				if cMAC == "" {
					continue
				}
				d.MAC = cMAC
				// 冷启动时物理链路尚未探测，统一初始化为离线状态并清空过期 IP，防止误占在线设备 IP
				d.Online = false
				d.Connected = nil
				d.Addresses = []string{}

				// Note 属性严格从权威备注表绑定，保证单一数据源
				if n, ok := s.notes[cMAC]; ok {
					d.Note = n
				} else if strings.TrimSpace(d.Note) != "" {
					d.Note = strings.TrimSpace(d.Note)
					s.notes[cMAC] = d.Note
				} else {
					d.Note = ""
				}

				if d.Source != "usb" {
					d.Source = "wifi"
				}
				s.devices[cMAC] = d
			}
		} else {
			s.storageWarning = true
		}
	} else if !os.IsNotExist(e) {
		s.storageWarning = true
	}

	return s
}

// parseStations 解析 wpa_cli -i wlan0 all_sta 的输出，返回经 802.11 鉴权关联的真实 Wi-Fi 客户端
func parseStations(raw string) ([]wifiDevice, error) {
	out := []wifiDevice{}
	var current *wifiDevice

	for _, line := range strings.Split(raw, "\n") {
		line = strings.TrimSpace(line)
		if line == "" || strings.HasPrefix(line, "Selected interface") {
			continue
		}
		if mac := canonicalMAC(line); mac != "" {
			out = append(out, wifiDevice{
				MAC:       mac,
				Source:    "wifi",
				Addresses: []string{},
			})
			current = &out[len(out)-1]
			continue
		}
		if current == nil || !strings.Contains(line, "=") {
			return nil, errors.New("invalid station response")
		}
		k, v, _ := strings.Cut(line, "=")
		if k == "flags" {
			current.Online = strings.Contains(v, "[ASSOC]")
		}
		if k == "connected_time" {
			if n, e := strconv.ParseInt(v, 10, 64); e == nil && n >= 0 {
				current.Connected = &n
			}
		}
	}
	return out, nil
}

// parseNeighbors 解析 /sbin/ip neigh show dev tether，获取有效的 IP -> MAC 邻居映射
func parseNeighbors(raw string) map[string][]string {
	out := make(map[string][]string)
	for _, line := range strings.Split(raw, "\n") {
		f := strings.Fields(line)
		if len(f) < 4 || net.ParseIP(f[0]) == nil {
			continue
		}
		// 过滤失效或未完成的 ARP 条目
		if strings.Contains(line, "FAILED") || strings.Contains(line, "INCOMPLETE") {
			continue
		}
		for i := 1; i+1 < len(f); i++ {
			if f[i] == "lladdr" {
				mac := canonicalMAC(f[i+1])
				if mac != "" {
					ip := f[0]
					exists := false
					for _, existing := range out[mac] {
						if existing == ip {
							exists = true
							break
						}
					}
					if !exists {
						out[mac] = append(out[mac], ip)
					}
				}
				break
			}
		}
	}
	return out
}

// persistLocked 将当前设备列表与权威备注表原子写入磁盘（调用方须持有 s.mu）
func (s *deviceService) persistLocked() error {
	// 1. 同步更新备注映射表
	for mac, d := range s.devices {
		cleanNote := strings.TrimSpace(d.Note)
		if cleanNote != "" {
			s.notes[mac] = cleanNote
		} else {
			delete(s.notes, mac)
		}
	}

	// 2. 原子写入 devices.json
	records := make([]wifiDevice, 0, len(s.devices))
	for _, d := range s.devices {
		records = append(records, d)
	}
	b, err := json.Marshal(records)
	if err != nil {
		return err
	}
	tmpPath := s.path + ".tmp"
	f, err := os.OpenFile(tmpPath, os.O_WRONLY|os.O_CREATE|os.O_TRUNC, 0600)
	if err != nil {
		return err
	}
	if _, err = f.Write(b); err != nil {
		_ = f.Close()
		return err
	}
	_ = f.Sync()
	_ = f.Close()
	if err = os.Rename(tmpPath, s.path); err != nil {
		return err
	}

	// 3. 原子写入 devices_notes.json
	notesPath := strings.TrimSuffix(s.path, ".json") + "_notes.json"
	nb, err := json.Marshal(s.notes)
	if err == nil {
		tmpNotes := notesPath + ".tmp"
		if nf, nerr := os.OpenFile(tmpNotes, os.O_WRONLY|os.O_CREATE|os.O_TRUNC, 0600); nerr == nil {
			_, _ = nf.Write(nb)
			_ = nf.Sync()
			_ = nf.Close()
			_ = os.Rename(tmpNotes, notesPath)
		}
	}

	s.lastWrite = time.Now()
	return nil
}

// isUSBCarrierOnline 检测随身 Wi-Fi 的 USB 物理网络共享接口 (sipa_usb0) 是否处于物理载波连接状态
func isUSBCarrierOnline() bool {
	// 紫光展锐 SC2355 架构中，USB 虚拟网卡为 sipa_usb0
	b, err := os.ReadFile("/sys/class/net/sipa_usb0/carrier")
	return err == nil && strings.TrimSpace(string(b)) == "1"
}

// getUSBBridgePortNo 获取 sipa_usb0 在网桥 tether 中的精确端口号
func getUSBBridgePortNo() string {
	b, err := os.ReadFile("/sys/class/net/sipa_usb0/brport/port_no")
	if err != nil {
		return ""
	}
	raw := strings.TrimSpace(string(b))
	if strings.HasPrefix(raw, "0x") || strings.HasPrefix(raw, "0X") {
		if val, err := strconv.ParseUint(raw[2:], 16, 64); err == nil {
			return strconv.FormatUint(val, 10)
		}
	}
	return raw
}

// refresh 驱动级设备状态扫描（确定性物理状态机）
func (s *deviceService) refresh() {
	var toMerge [][2]string
	s.mu.Lock()
	defer func() {
		s.mu.Unlock()
		if trafficStats != nil && len(toMerge) > 0 {
			for _, pair := range toMerge {
				trafficStats.mergeClients(pair[0], pair[1])
			}
		}
	}()
	s.problem = ""

	now := time.Now()

	// ----------------------------------------------------
	// 阶段 1：扫描 Wi-Fi (wlan0) 物理介质
	// ----------------------------------------------------
	status, e := s.run("/usr/sbin/wpa_cli", "-i", "wlan0", "status")
	if e != nil || !strings.Contains(status, "mode=AP") || !strings.Contains(status, "wpa_state=COMPLETED") {
		s.problem = "热点状态暂不可用，保持上次记录"
		if s.sampled.IsZero() {
			s.sampled = now
		}
		return
	}

	rawStations, e := s.run("/usr/sbin/wpa_cli", "-i", "wlan0", "all_sta")
	if e != nil {
		s.problem = "无法获取 Wi-Fi 列表"
		if s.sampled.IsZero() {
			s.sampled = now
		}
		return
	}
	stations, e := parseStations(rawStations)
	if e != nil {
		s.problem = "Wi-Fi 列表响应异常"
		if s.sampled.IsZero() {
			s.sampled = now
		}
		return
	}

	// ----------------------------------------------------
	// 阶段 2：扫描 ARP 邻居表获取 IP 地址映射
	// ----------------------------------------------------
	neighbors, e := s.run("/sbin/ip", "neigh", "show", "dev", "tether")
	s.addressWarning = (e != nil)
	addresses := parseNeighbors(neighbors)

	// 先将内存中现存的所有设备标记为未见（准备按本轮探测事实更新）
	seenMACs := make(map[string]bool)

	// ----------------------------------------------------
	// 阶段 3：确定性处理 Wi-Fi 在线设备
	// ----------------------------------------------------
	for _, sta := range stations {
		if !sta.Online {
			continue
		}
		mac := sta.MAC
		seenMACs[mac] = true

		d := s.devices[mac]
		d.MAC = mac
		d.Online = true
		d.Source = "wifi"
		d.Connected = sta.Connected
		d.LastSeen = now

		// IP 地址绑定
		d.Addresses = addresses[mac]
		if len(d.Addresses) == 0 && len(s.devices[mac].Addresses) > 0 {
			// 若瞬时邻居表未刷新，保留上一采样周期的有效 IP
			d.Addresses = s.devices[mac].Addresses
		}
		if d.Addresses == nil {
			d.Addresses = []string{}
		}

		// 备注严格来源于权威独立备注表
		if n, ok := s.notes[mac]; ok {
			d.Note = n
		} else {
			d.Note = ""
		}
		d.Name = inferDeviceName(d)

		s.devices[mac] = d
	}

	// ----------------------------------------------------
	// 阶段 4：确定性处理 USB (sipa_usb0) 物理介质（方案二：物理 USB 独占单例化）
	// ----------------------------------------------------
	// 准则 1：硬件级载波检查。若随身 Wi-Fi 物理上未插在宿主电脑上，绝对不可能存在任何在线 USB 客户端！
	usbOnline := isUSBCarrierOnline()

	if !usbOnline {
		// 物理 USB 未插线：所有 USB 记录统一标记为离线
		for mac, d := range s.devices {
			if d.Source == "usb" && d.Online {
				d.Online = false
				d.Connected = nil
				d.Addresses = []string{}
				s.devices[mac] = d
			}
		}
	} else {
		// 物理 USB 已插线：随身 Wi-Fi 物理上只有一个 USB 口，强制收敛为独占单例
		usbPort := getUSBBridgePortNo()
		bridgeOut, _ := s.run("/usr/bin/brctl", "showmacs", "tether")

		var activeUSBMAC string
		for _, line := range strings.Split(bridgeOut, "\n") {
			f := strings.Fields(line)
			// 标准 brctl showmacs 格式：port no, mac addr, is local?, ageing timer
			if len(f) < 3 || f[2] != "no" {
				continue
			}
			portNo := f[0]
			// 严格端口匹配：必须属于 sipa_usb0 网卡端口！来自 wlan0 端口的 MAC 100% 严禁判定为 USB！
			if usbPort != "" && portNo != usbPort {
				continue
			}
			mac := canonicalMAC(f[1])
			if mac == "" || seenMACs[mac] {
				continue
			}
			addrs := addresses[mac]
			if len(addrs) == 0 || firstIPv4(addrs) == "" {
				continue
			}
			activeUSBMAC = mac
			break // 物理硬件只有一个 USB 口，最多允许 1 个活跃 USB 宿主
		}

		// 仅使用实机检测到的真实 USB 宿主机 MAC，不再强行收敛到硬编码 MAC
		targetUSBMAC := activeUSBMAC
		var detectedAddrs []string
		if targetUSBMAC != "" {
			detectedAddrs = addresses[targetUSBMAC]
		} else {
			// 若桥接表暂未老化出当前帧，尝试匹配已有 USB 设备中仍在 ARP 表内的地址
			for mac, existing := range s.devices {
				if existing.Source == "usb" && len(addresses[mac]) > 0 && firstIPv4(addresses[mac]) != "" {
					targetUSBMAC = mac
					detectedAddrs = addresses[mac]
					break
				}
			}
		}

		if targetUSBMAC != "" {
			seenMACs[targetUSBMAC] = true
			d := s.devices[targetUSBMAC]
			d.MAC = targetUSBMAC
			d.Online = true
			d.Source = "usb"
			d.Connected = nil
			if len(detectedAddrs) > 0 {
				d.Addresses = detectedAddrs
			}
			d.LastSeen = now
			d.Name = "USB 宿主电脑"

			// 备注严格来源于权威独立备注表
			if n, ok := s.notes[targetUSBMAC]; ok && n != "" {
				d.Note = n
			} else if strings.TrimSpace(d.Note) != "" {
				d.Note = strings.TrimSpace(d.Note)
				s.notes[targetUSBMAC] = d.Note
			}

			s.devices[targetUSBMAC] = d

			// 彻底清理并合并其他所有历史遗留的废弃 USB 记录
			for oldMAC, old := range s.devices {
				if old.Source == "usb" && oldMAC != targetUSBMAC {
					toMerge = append(toMerge, [2]string{oldMAC, targetUSBMAC})
					delete(s.devices, oldMAC)
					delete(s.notes, oldMAC)
				}
			}
		}
	}

	// ----------------------------------------------------
	// 阶段 5：将本轮探测未见的设备更新为离线
	// ----------------------------------------------------
	for mac, d := range s.devices {
		if !seenMACs[mac] && d.Online {
			d.Online = false
			d.Connected = nil
			d.Addresses = []string{}
			s.devices[mac] = d
		}
		if d.Name == "" {
			d.Name = inferDeviceName(d)
			s.devices[mac] = d
		}
	}

	// ----------------------------------------------------
	// 阶段 6：方案三 —— 智能合并与去重（同名或同备注设备自动聚合流量并清除废弃记录）
	// ----------------------------------------------------
	for mac, d := range s.devices {
		if !d.Online {
			continue
		}
		// 用户显式设置的备注（Note）是最高等级的设备身份判定
		targetKey := strings.TrimSpace(d.Note)
		if targetKey == "" {
			continue
		}

		for oldMAC, oldDev := range s.devices {
			if oldMAC == mac || oldDev.Online {
				continue
			}
			oldKey := strings.TrimSpace(oldDev.Note)
			if oldKey != "" && oldKey == targetKey {
				// 匹配到同名离线设备（如手机更换随机 MAC 重连）：自动转移历史流量并删除废弃记录
				toMerge = append(toMerge, [2]string{oldMAC, mac})
				delete(s.devices, oldMAC)
				delete(s.notes, oldMAC)
			}
		}
	}

	// 限制历史设备总数上限为 256，淘汰最久未见的离线设备
	for len(s.devices) > 256 {
		oldest := ""
		for mac, d := range s.devices {
			if !d.Online && (oldest == "" || d.LastSeen.Before(s.devices[oldest].LastSeen)) {
				oldest = mac
			}
		}
		if oldest == "" {
			break
		}
		delete(s.devices, oldest)
	}

	s.sampled = now

	// 每 30 分钟持久化一次状态
	if time.Since(s.lastWrite) >= 30*time.Minute {
		s.storageWarning = (s.persistLocked() != nil)
	}
}

// start 启动定时后台设备刷新循环 (每 15 秒扫描一次)
func (s *deviceService) start() {
	go func() {
		s.refresh()
		ticker := time.NewTicker(15 * time.Second)
		defer ticker.Stop()
		for range ticker.C {
			if systemManager != nil && systemManager.shouldPauseAllPolling() {
				continue
			}
			s.refresh()
		}
	}()
}

// ServeHTTP 提供干净规范的设备管理 HTTP API
func (s *deviceService) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	if strings.HasPrefix(r.URL.Path, "/air-api/devices/sniff") {
		getSnifferService(s).ServeHTTP(w, r)
		return
	}

	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Cache-Control", "no-store")

	if r.URL.Path != "/air-api/devices" && r.URL.Path != "/air-api/devices/kick" && r.URL.Path != "/air-api/devices/unnoted" {
		http.NotFound(w, r)
		return
	}

	var toMerge [][2]string
	s.mu.Lock()
	defer func() {
		s.mu.Unlock()
		if trafficStats != nil && len(toMerge) > 0 {
			for _, pair := range toMerge {
				trafficStats.mergeClients(pair[0], pair[1])
			}
		}
	}()

	// 1. 清理未备注的历史离线设备：DELETE /air-api/devices/unnoted
	if r.URL.Path == "/air-api/devices/unnoted" {
		if r.Method != http.MethodDelete {
			w.Header().Set("Allow", "DELETE")
			http.Error(w, "Method not allowed", 405)
			return
		}
		removed := 0
		kept := make(map[string]wifiDevice, len(s.devices))
		for mac, d := range s.devices {
			if d.Online || strings.TrimSpace(d.Note) != "" {
				kept[mac] = d
				continue
			}
			removed++
		}
		if removed > 0 {
			previous := s.devices
			s.devices = kept
			if s.persistLocked() != nil {
				s.devices = previous
				s.storageWarning = true
				http.Error(w, "Cannot clear devices", 500)
				return
			}
		}
		s.storageWarning = false
		_ = json.NewEncoder(w).Encode(map[string]int{"cleared": removed})
		return
	}

	// 2. 强制踢下线：POST /air-api/devices/kick
	if r.URL.Path == "/air-api/devices/kick" {
		if r.Method != http.MethodPost {
			w.Header().Set("Allow", "POST")
			http.Error(w, "Method not allowed", 405)
			return
		}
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
		d, ok := s.devices[mac]
		if !ok {
			http.Error(w, "Unknown device", 404)
			return
		}
		if !d.Online {
			http.Error(w, "Device is already offline", 409)
			return
		}
		out, err := s.run("/usr/sbin/wpa_cli", "-i", "wlan0", "deauthenticate", mac)
		if err != nil || strings.TrimSpace(out) != "OK" {
			http.Error(w, "Cannot disconnect device", 502)
			return
		}
		d.Online = false
		d.Connected = nil
		d.Addresses = []string{}
		s.devices[mac] = d
		_ = json.NewEncoder(w).Encode(map[string]bool{"disconnected": true})
		return
	}

	// 3. 标准 CRUD：/air-api/devices
	switch r.Method {
	case http.MethodGet:
		records := make([]wifiDevice, 0, len(s.devices))
		for _, d := range s.devices {
			records = append(records, d)
		}
		// 排序规则：在线设备排在前面，同状态按 MAC 字典序升序
		sort.Slice(records, func(i, j int) bool {
			if records[i].Online != records[j].Online {
				return records[i].Online
			}
			return records[i].MAC < records[j].MAC
		})
		_ = json.NewEncoder(w).Encode(struct {
			Devices        []wifiDevice `json:"devices"`
			Sampled        time.Time    `json:"sampled_at"`
			Error          string       `json:"error"`
			AddressWarning bool         `json:"address_warning"`
			StorageWarning bool         `json:"storage_warning"`
		}{records, s.sampled, s.problem, s.addressWarning, s.storageWarning})

	case http.MethodPut:
		if !strings.HasPrefix(r.Header.Get("Content-Type"), "application/json") {
			http.Error(w, "JSON required", 415)
			return
		}
		var input struct {
			MAC  string `json:"mac"`
			Note string `json:"note"`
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
		d, ok := s.devices[mac]
		if !ok {
			http.Error(w, "Unknown device", 404)
			return
		}
		cleanNote := strings.TrimSpace(input.Note)
		if !utf8.ValidString(cleanNote) || utf8.RuneCountInString(cleanNote) > 64 {
			http.Error(w, "Note too long", 400)
			return
		}

		previousDevice := d
		d.Note = cleanNote
		s.devices[mac] = d

		if cleanNote != "" {
			s.notes[mac] = cleanNote
			// 方案三：如果库中存在同名的已离线设备（如手机换随机 MAC 前的旧记录），自动合并流量并清除旧废弃记录
			for oldMAC, oldDev := range s.devices {
				if oldMAC != mac && !oldDev.Online && strings.TrimSpace(oldDev.Note) == cleanNote {
					toMerge = append(toMerge, [2]string{oldMAC, mac})
					delete(s.devices, oldMAC)
					delete(s.notes, oldMAC)
				}
			}
		} else {
			delete(s.notes, mac)
		}

		if s.persistLocked() != nil {
			s.devices[mac] = previousDevice
			s.storageWarning = true
			http.Error(w, "Cannot save note", 500)
			return
		}
		s.storageWarning = false
		_ = json.NewEncoder(w).Encode(map[string]bool{"saved": true})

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
		d, ok := s.devices[mac]
		if !ok {
			http.Error(w, "Unknown device", 404)
			return
		}
		if d.Online {
			http.Error(w, "Online device cannot be deleted", 409)
			return
		}
		delete(s.devices, mac)
		delete(s.notes, mac)

		if s.persistLocked() != nil {
			s.devices[mac] = d
			s.storageWarning = true
			http.Error(w, "Cannot delete device", 500)
			return
		}
		s.storageWarning = false
		_ = json.NewEncoder(w).Encode(map[string]bool{"deleted": true})

	default:
		w.Header().Set("Allow", "GET, PUT, DELETE")
		http.Error(w, "Method not allowed", 405)
	}
}

var wifiDevices = newDeviceService("/home/root/admin-auth/devices.json")
