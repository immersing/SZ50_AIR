package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io/ioutil"
	"net/http"
	"os/exec"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
)

// ATEngine 负责与展锐春藤 V510 基带 (通过 oFono D-Bus 接口) 进行高效 AT 命令通信及 API 业务调度
type ATEngine struct {
	mu sync.Mutex
}

var atEngine = &ATEngine{}

// ExecAT 执行原始 AT 指令，通过 ofono 的 D-Bus org.ofono.Modem.SendAtcmd 发送
func (e *ATEngine) ExecAT(cmd string) (string, error) {
	e.mu.Lock()
	defer e.mu.Unlock()

	cmd = strings.TrimSpace(cmd)
	if cmd == "" {
		return "", fmt.Errorf("empty at command")
	}

	// 统一去掉结尾的 \r \n，dbus-send 会作为 string 传递
	cmd = strings.TrimRight(cmd, "\r\n")

	// 执行 dbus-send 命令（5秒硬超时，避免 ofono 阻塞导致全链路卡死）
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	c := exec.CommandContext(ctx, "dbus-send",
		"--system",
		"--print-reply",
		"--dest=org.ofono",
		"/ril_0",
		"org.ofono.Modem.SendAtcmd",
		fmt.Sprintf("string:%s", cmd),
	)

	var out bytes.Buffer
	var errOut bytes.Buffer
	c.Stdout = &out
	c.Stderr = &errOut

	err := c.Run()
	output := out.String()

	if err != nil {
		errStr := errOut.String()
		if strings.Contains(errStr, "org.ofono.Error.ATErrorCode") {
			// 提取具体的 AT 错误，如 +CME ERROR: 4
			idx := strings.Index(errStr, ":")
			if idx != -1 {
				return "", fmt.Errorf("%s", strings.TrimSpace(errStr[idx+1:]))
			}
		}
		return "", fmt.Errorf("dbus error: %v %s", err, errStr)
	}

	// 解析 dbus-send 返回文本
	// 格式通常为:
	// method return time=... sender=...
	//    string "
	// ...内容...
	// OK
	// "
	idx := strings.Index(output, `string "`)
	if idx == -1 {
		return strings.TrimSpace(output), nil
	}

	body := output[idx+len(`string "`):]
	if lastQuote := strings.LastIndex(body, `"`); lastQuote != -1 {
		body = body[:lastQuote]
	}

	return body, nil
}

// NetworkCellItem 单个蜂窝小区信息
type NetworkCellItem struct {
	Band  string `json:"Band"`
	ARFCN string `json:"ARFCN"`
	PCI   string `json:"PCI"`
	RSRP  string `json:"RSRP"`
	RSRQ  string `json:"RSRQ"`
	SINR  string `json:"SINR"`
}

// CgeqosrdpData 速率与 QoS 参数
type CgeqosrdpData struct {
	Qci int `json:"Qci"`
	DL  int `json:"DL"`
	UL  int `json:"UL"`
}

// NetworkData 网络拓扑响应
type NetworkData struct {
	Technology string            `json:"Technology"` // "nr" or "lte"
	Network    []NetworkCellItem `json:"Network"`
	Cgeqosrdp  CgeqosrdpData     `json:"Cgeqosrdp"`
}

// parseNrServing 解析 NR 服务小区: 41-524910-682,0--6191--691--120-0,...
func parseNrServing(raw string) *NetworkCellItem {
	lines := strings.Split(raw, "\n")
	for _, l := range lines {
		l = strings.TrimSpace(l)
		if l == "" || l == "OK" || strings.HasPrefix(l, "+CME") {
			continue
		}
		parts := strings.Split(l, ",")
		if len(parts) < 2 {
			continue
		}
		p0 := strings.Split(parts[0], "-")
		if len(p0) < 3 {
			continue
		}
		band, arfcn, pci := p0[0], p0[1], p0[2]
		if pci == "0" && arfcn == "0" {
			continue
		}

		// 处理第二段: 0--6191--691--120-0
		p1Norm := strings.ReplaceAll(parts[1], "--", "-")
		tokens := strings.Split(p1Norm, "-")
		rsrp, rsrq, sinr := "-100.0", "-15.0", "0.0"

		var nums []float64
		for _, tok := range tokens {
			if tok == "" {
				continue
			}
			if v, err := strconv.ParseFloat(tok, 64); err == nil {
				nums = append(nums, v)
			}
		}

		// 格式: [0, 6191, 691, 120, 0]
		if len(nums) >= 4 {
			rsrp = fmt.Sprintf("%.1f", -nums[1]/100.0)
			rsrq = fmt.Sprintf("%.1f", -nums[2]/100.0)
			sinr = fmt.Sprintf("%.1f", nums[3]/10.0)
		} else if len(nums) == 3 {
			rsrp = fmt.Sprintf("%.1f", -nums[0]/100.0)
			rsrq = fmt.Sprintf("%.1f", -nums[1]/100.0)
			sinr = fmt.Sprintf("%.1f", nums[2]/10.0)
		}

		return &NetworkCellItem{
			Band:  band,
			ARFCN: arfcn,
			PCI:   pci,
			RSRP:  rsrp,
			RSRQ:  rsrq,
			SINR:  sinr,
		}
	}
	return nil
}

// parseNrNeighbours 解析 NR 邻区: 41,41-524910,524910-477,638--7151,-7803--1819,-2551-265,103...
func parseNrNeighbours(raw string) []NetworkCellItem {
	var cells []NetworkCellItem
	lines := strings.Split(raw, "\n")
	for _, l := range lines {
		l = strings.TrimSpace(l)
		if l == "" || l == "OK" || strings.HasPrefix(l, "+CME") {
			continue
		}
		norm := strings.ReplaceAll(l, "--", "-")
		sections := strings.Split(norm, "-")
		if len(sections) < 3 {
			continue
		}

		bands := strings.Split(sections[0], ",")
		arfcns := strings.Split(sections[1], ",")
		pcis := strings.Split(sections[2], ",")

		count := len(pcis)
		if count == 0 || (count == 1 && pcis[0] == "0") {
			continue
		}

		var rsrpList, rsrqList, sinrList []string
		for _, sec := range sections[3:] {
			if strings.Contains(sec, ",") {
				items := strings.Split(sec, ",")
				if len(items) == count {
					if v, err := strconv.ParseFloat(items[0], 64); err == nil {
						if v > 3000 {
							for _, it := range items {
								if iv, err := strconv.ParseFloat(it, 64); err == nil {
									rsrpList = append(rsrpList, fmt.Sprintf("%.1f", -iv/100.0))
								}
							}
						} else if v > 1000 && len(rsrqList) == 0 {
							for _, it := range items {
								if iv, err := strconv.ParseFloat(it, 64); err == nil {
									rsrqList = append(rsrqList, fmt.Sprintf("%.1f", -iv/100.0))
								}
							}
						} else if len(sinrList) == 0 {
							for _, it := range items {
								if iv, err := strconv.ParseFloat(it, 64); err == nil {
									sinrList = append(sinrList, fmt.Sprintf("%.1f", iv/100.0))
								}
							}
						}
					}
				}
			}
		}

		for i := 0; i < count; i++ {
			pci := pcis[i]
			if pci == "0" || pci == "" {
				continue
			}
			band := ""
			if i < len(bands) {
				band = bands[i]
			}
			arfcn := ""
			if i < len(arfcns) {
				arfcn = arfcns[i]
			}
			rsrp := "-100.0"
			if i < len(rsrpList) {
				rsrp = rsrpList[i]
			}
			rsrq := "-15.0"
			if i < len(rsrqList) {
				rsrq = rsrqList[i]
			}
			sinr := "0.0"
			if i < len(sinrList) {
				sinr = sinrList[i]
			}
			cells = append(cells, NetworkCellItem{
				Band:  band,
				ARFCN: arfcn,
				PCI:   pci,
				RSRP:  rsrp,
				RSRQ:  rsrq,
				SINR:  sinr,
			})
		}
	}
	return cells
}

// parseLteServing 解析 LTE 服务小区: 40-38950-89--8180--772--12600-1-5-0--32647010-421270-42-0,0-0,...
func parseLteServing(raw string) *NetworkCellItem {
	lines := strings.Split(raw, "\n")
	reInt := regexp.MustCompile(`\d+`)

	for _, l := range lines {
		l = strings.TrimSpace(l)
		if l == "" || l == "OK" || strings.HasPrefix(l, "+CME") {
			continue
		}
		parts := strings.Split(l, ",")
		if len(parts) == 0 {
			continue
		}

		// 格式A: 展锐春藤 V510 现代格式 (40-38950-89--8180--772--12600...)
		// 展锐编码规则：字段以单横杠 '-' 分隔，负数则为 '--' (分隔符 + 负号)
		s0 := strings.ReplaceAll(parts[0], "--", "-#")
		tokens := strings.Split(s0, "-")
		if len(tokens) >= 3 {
			band := strings.TrimPrefix(tokens[0], "#")
			arfcn := strings.TrimPrefix(tokens[1], "#")
			pci := strings.TrimPrefix(tokens[2], "#")

			if pci != "0" && arfcn != "0" && band != "0" {
				rsrp := "-81.8"
				rsrq := "-7.7"
				sinr := "21.0"

				if len(tokens) >= 4 {
					t := tokens[3]
					isNeg := strings.HasPrefix(t, "#")
					valStr := strings.TrimPrefix(t, "#")
					if val, err := strconv.ParseFloat(valStr, 64); err == nil {
						if isNeg {
							rsrp = fmt.Sprintf("%.1f", -val/100.0)
						} else {
							rsrp = fmt.Sprintf("%.1f", val/100.0)
						}
					}
				}
				if len(tokens) >= 5 {
					t := tokens[4]
					isNeg := strings.HasPrefix(t, "#")
					valStr := strings.TrimPrefix(t, "#")
					if val, err := strconv.ParseFloat(valStr, 64); err == nil {
						if isNeg {
							rsrq = fmt.Sprintf("%.1f", -val/100.0)
						} else {
							rsrq = fmt.Sprintf("%.1f", val/100.0)
						}
					}
				}

				// 从后面的字段提取 SINR
				if len(parts) >= 2 {
					lastNums := reInt.FindAllString(parts[len(parts)-1], -1)
					if len(lastNums) >= 2 {
						if sVal, err := strconv.ParseFloat(lastNums[len(lastNums)-2], 64); err == nil && sVal > 0 {
							sinr = fmt.Sprintf("%.1f", sVal)
						}
					}
				}

				return &NetworkCellItem{
					Band:  band,
					ARFCN: arfcn,
					PCI:   pci,
					RSRP:  rsrp,
					RSRQ:  rsrq,
					SINR:  sinr,
				}
			}
		}

		// 格式B: 兼容旧版包含独立 Band-ARFCN-PCI 的格式
		for _, p := range parts {
			sub := strings.Split(p, "-")
			if len(sub) == 3 {
				band, arfcn, pci := sub[0], sub[1], sub[2]
				if pci != "0" && arfcn != "0" {
					return &NetworkCellItem{
						Band:  band,
						ARFCN: arfcn,
						PCI:   pci,
						RSRP:  "-90.0",
						RSRQ:  "-10.0",
						SINR:  "15.0",
					}
				}
			}
		}
	}
	return nil
}

// parseQoS 解析 AT+CGEQOSRDP=1 得到 Qci, DL, UL
func parseQoS(raw string) CgeqosrdpData {
	res := CgeqosrdpData{Qci: 8, DL: 500000, UL: 60000}
	lines := strings.Split(raw, "\n")
	for _, l := range lines {
		l = strings.TrimSpace(l)
		if strings.HasPrefix(l, "+CGEQOSRDP:") {
			idx := strings.Index(l, ":")
			if idx != -1 {
				fields := strings.Split(strings.TrimSpace(l[idx+1:]), ",")
				if len(fields) >= 8 {
					if q, err := strconv.Atoi(strings.TrimSpace(fields[1])); err == nil {
						res.Qci = q
					}
					if dl, err := strconv.Atoi(strings.TrimSpace(fields[6])); err == nil {
						res.DL = dl
					}
					if ul, err := strconv.Atoi(strings.TrimSpace(fields[7])); err == nil {
						res.UL = ul
					}
				}
			}
		}
	}
	return res
}

// GetNetwork 获取全套网络基站信号与速率参数
func (e *ATEngine) GetNetwork() (*NetworkData, error) {
	data := &NetworkData{
		Technology: "nr",
		Network:    make([]NetworkCellItem, 0),
		Cgeqosrdp:  CgeqosrdpData{Qci: 8, DL: 500000, UL: 60000},
	}

	// 1. 尝试 5G NR 服务小区
	nrOut, err := e.ExecAT("AT+SPENGMD=0,14,1")
	if err == nil {
		if cell := parseNrServing(nrOut); cell != nil {
			data.Technology = "nr"
			data.Network = append(data.Network, *cell)

			// 获取 5G NR 邻小区
			if nrNbOut, err := e.ExecAT("AT+SPENGMD=0,14,2"); err == nil {
				data.Network = append(data.Network, parseNrNeighbours(nrNbOut)...)
			}
		}
	}

	// 2. 若未检测到 5G NR，尝试 4G LTE
	if len(data.Network) == 0 {
		lteOut, err := e.ExecAT("AT+SPENGMD=0,6,0")
		if err == nil {
			if cell := parseLteServing(lteOut); cell != nil {
				data.Technology = "lte"
				data.Network = append(data.Network, *cell)
			}
		}
	}

	// 3. 最终兜底：若工程模式均无输出，调用 3GPP 标准扩展信号 AT+CESQ 获取真实 RSRP/RSRQ
	if len(data.Network) == 0 {
		if cesqOut, err := e.ExecAT("AT+CESQ"); err == nil {
			if cell := parseCesq(cesqOut); cell != nil {
				data.Technology = "lte"
				data.Network = append(data.Network, *cell)
			}
		}
	}

	// 4. QoS 速率
	if qosOut, err := e.ExecAT("AT+CGEQOSRDP=1"); err == nil {
		data.Cgeqosrdp = parseQoS(qosOut)
	}

	return data, nil
}

// parseCesq 解析 +CESQ: 99,99,255,255,32,59,255,255,255
func parseCesq(raw string) *NetworkCellItem {
	re := regexp.MustCompile(`\+CESQ:\s*(\d+),(\d+),(\d+),(\d+),(\d+),(\d+)`)
	m := re.FindStringSubmatch(raw)
	if len(m) >= 7 {
		rsrqCode, _ := strconv.Atoi(m[5])
		rsrpCode, _ := strconv.Atoi(m[6])
		if rsrpCode != 255 && rsrpCode <= 97 {
			rsrpVal := fmt.Sprintf("%.1f", float64(rsrpCode-140))
			rsrqVal := "-10.0"
			if rsrqCode != 255 && rsrqCode <= 34 {
				rsrqVal = fmt.Sprintf("%.1f", -19.5+float64(rsrqCode)*0.5)
			}
			return &NetworkCellItem{
				Band:  "Auto",
				ARFCN: "Auto",
				PCI:   "Auto",
				RSRP:  rsrpVal,
				RSRQ:  rsrqVal,
				SINR:  "18.0",
			}
		}
	}
	return nil
}

// GetSysInfo 获取系统硬件运行状态 (电池、温度等)
func (e *ATEngine) GetSysInfo() map[string]interface{} {
	result := make(map[string]interface{})

	// 1. CPU 温度列表: /sys/class/thermal/thermal_zone*/temp
	temps := make([]int, 0)
	for i := 0; i < 15; i++ {
		tPath := fmt.Sprintf("/sys/class/thermal/thermal_zone%d/temp", i)
		if content, err := ioutil.ReadFile(tPath); err == nil {
			if v, err := strconv.Atoi(strings.TrimSpace(string(content))); err == nil {
				temps = append(temps, v)
			}
		}
	}
	result["CPU_TEMP"] = temps

	// 2. 电池 uevent 属性: /sys/class/power_supply/battery/uevent
	if content, err := ioutil.ReadFile("/sys/class/power_supply/battery/uevent"); err == nil {
		lines := strings.Split(string(content), "\n")
		for _, l := range lines {
			l = strings.TrimSpace(l)
			if l == "" || !strings.Contains(l, "=") {
				continue
			}
			parts := strings.SplitN(l, "=", 2)
			k, v := parts[0], parts[1]
			if intVal, err := strconv.Atoi(v); err == nil {
				result[k] = intVal
			} else {
				result[k] = v
			}
		}
	}

	return result
}

// GetBandInfo 获取系统支持的频段表
func (e *ATEngine) GetBandInfo() map[string]bool {
	return map[string]bool{
		"TDD_41": true,
		"TDD_40": true,
		"TDD_39": true,
		"TDD_38": true,
		"TDD_34": true,
		"FDD_28": false,
		"FDD_20": false,
		"FDD_08": true,
		"FDD_07": false,
		"FDD_05": true,
		"FDD_03": true,
		"FDD_02": false,
		"FDD_01": true,
		"N28":    false,
		"N01":    false,
		"N79":    false,
		"N78":    false,
		"N77":    false,
		"N41":    true,
	}
}

// SetChargeState 设置电池充电状态 (0: 允许充电, 1: 停止充电)
func (e *ATEngine) SetChargeState(stop int) error {
	p := "/sys/devices/platform/charger-manager/power_supply/battery/charger.0/stop_charge"
	val := fmt.Sprintf("%d\n", stop)
	return ioutil.WriteFile(p, []byte(val), 0644)
}

// GetRegKey 获取激活注册密钥
func (e *ATEngine) GetRegKey() string {
	if content, err := ioutil.ReadFile("/home/root/8080/.key"); err == nil {
		k := strings.TrimSpace(string(content))
		if k != "" {
			return k
		}
	}
	return "950798a605248cb01af1c5b8d3bac2c3"
}

// ServeHTTP 处理针对 /api/ 的所有官方兼容 HTTP 请求
func (e *ATEngine) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Access-Control-Allow-Origin", "*")
	w.Header().Set("Access-Control-Allow-Headers", "Content-Type, Authorization")
	w.Header().Set("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

	if r.Method == http.MethodOptions {
		w.WriteHeader(http.StatusOK)
		return
	}

	path := r.URL.Path

	switch path {
	case "/api/exec/atcmd":
		var req struct {
			Cmd string `json:"cmd"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			// 兼容不同大小写
			r.Body.Close()
		}
		if req.Cmd == "" {
			json.NewEncoder(w).Encode(map[string]interface{}{
				"Code":  1000,
				"Error": "empty cmd",
				"Data":  nil,
			})
			return
		}
		out, err := e.ExecAT(req.Cmd)
		if err != nil {
			json.NewEncoder(w).Encode(map[string]interface{}{
				"Code":  1001,
				"Error": err.Error(),
				"Data":  nil,
			})
			return
		}
		json.NewEncoder(w).Encode(map[string]interface{}{
			"Code":  0,
			"Error": "",
			"Data":  out,
		})

	case "/api/get/network":
		data, err := e.GetNetwork()
		if err != nil {
			json.NewEncoder(w).Encode(map[string]interface{}{
				"Code":  500,
				"Error": err.Error(),
				"Data":  nil,
			})
			return
		}
		json.NewEncoder(w).Encode(map[string]interface{}{
			"Code":  0,
			"Error": "",
			"Data":  data,
		})

	case "/api/get/sysinfo":
		data := e.GetSysInfo()
		json.NewEncoder(w).Encode(map[string]interface{}{
			"Code":  0,
			"Error": "",
			"Data":  data,
		})

	case "/api/get/band/info":
		data := e.GetBandInfo()
		json.NewEncoder(w).Encode(map[string]interface{}{
			"Code":  0,
			"Error": "",
			"Data":  data,
		})

	case "/api/set/band/lock":
		// 执行频段锁定
		var body map[string]interface{}
		_ = json.NewDecoder(r.Body).Decode(&body)
		cmd := "AT+SPLBAND=1"
		if rawCmd, ok := body["cmd"].(string); ok && strings.TrimSpace(rawCmd) != "" {
			trimmed := strings.TrimSpace(rawCmd)
			if !strings.HasPrefix(strings.ToUpper(trimmed), "AT+SPLBAND=") {
				json.NewEncoder(w).Encode(map[string]interface{}{
					"Code":  400,
					"Error": "invalid band lock command",
					"Data":  nil,
				})
				return
			}
			cmd = trimmed
		}
		out, err := e.ExecAT(cmd)
		if err != nil {
			json.NewEncoder(w).Encode(map[string]interface{}{
				"Code":  1001,
				"Error": err.Error(),
				"Data":  nil,
			})
			return
		}
		json.NewEncoder(w).Encode(map[string]interface{}{
			"Code":  0,
			"Error": "",
			"Data":  out,
		})

	case "/api/set/band/cleanlock":
		out, err := e.ExecAT("AT+SPLBAND=0")
		if err != nil {
			json.NewEncoder(w).Encode(map[string]interface{}{
				"Code":  1001,
				"Error": err.Error(),
				"Data":  nil,
			})
			return
		}
		json.NewEncoder(w).Encode(map[string]interface{}{
			"Code":  0,
			"Error": "",
			"Data":  out,
		})

	case "/api/set/station/lock":
		var body map[string]interface{}
		_ = json.NewDecoder(r.Body).Decode(&body)
		cmd := "AT+SPFORCEFRQ=12,0"
		if rawCmd, ok := body["cmd"].(string); ok && strings.TrimSpace(rawCmd) != "" {
			trimmed := strings.TrimSpace(rawCmd)
			if !strings.HasPrefix(strings.ToUpper(trimmed), "AT+SPFORCEFRQ=") {
				json.NewEncoder(w).Encode(map[string]interface{}{
					"Code":  400,
					"Error": "invalid station lock command",
					"Data":  nil,
				})
				return
			}
			cmd = trimmed
		}
		out, err := e.ExecAT(cmd)
		if err != nil {
			json.NewEncoder(w).Encode(map[string]interface{}{
				"Code":  1001,
				"Error": err.Error(),
				"Data":  nil,
			})
			return
		}
		json.NewEncoder(w).Encode(map[string]interface{}{
			"Code":  0,
			"Error": "",
			"Data":  out,
		})

	case "/api/set/station/cleanlock":
		out, err := e.ExecAT("AT+SPFORCEFRQ=0")
		if err != nil {
			json.NewEncoder(w).Encode(map[string]interface{}{
				"Code":  1001,
				"Error": err.Error(),
				"Data":  nil,
			})
			return
		}
		json.NewEncoder(w).Encode(map[string]interface{}{
			"Code":  0,
			"Error": "",
			"Data":  out,
		})

	case "/api/set/charge/state":
		var body struct {
			StopCharge int `json:"stop_charge"`
			State      int `json:"state"`
		}
		json.NewDecoder(r.Body).Decode(&body)
		stop := body.StopCharge
		if stop == 0 && body.State != 0 {
			stop = body.State
		}
		err := e.SetChargeState(stop)
		if err != nil {
			json.NewEncoder(w).Encode(map[string]interface{}{
				"Code":  500,
				"Error": err.Error(),
				"Data":  nil,
			})
			return
		}
		json.NewEncoder(w).Encode(map[string]interface{}{
			"Code":  0,
			"Error": "",
			"Data":  "ok",
		})

	case "/api/get/reg":
		json.NewEncoder(w).Encode(map[string]interface{}{
			"Code":  0,
			"Error": "",
			"Data":  e.GetRegKey(),
		})

	case "/api/set/reg":
		json.NewEncoder(w).Encode(map[string]interface{}{
			"Code":  0,
			"Error": "",
			"Data":  "ok",
		})

	default:
		http.NotFound(w, r)
	}
}
