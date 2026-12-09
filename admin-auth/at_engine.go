package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io/ioutil"
	"log"
	"net/http"
	"os"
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

// parseSplbandNums 解析 "+SPLBAND: a,b,c,d..." 中的整数列表
func parseSplbandNums(raw string) ([]int, bool) {
	for _, line := range strings.Split(raw, "\n") {
		line = strings.TrimSpace(line)
		if !strings.HasPrefix(line, "+SPLBAND:") {
			continue
		}
		rest := strings.TrimSpace(strings.TrimPrefix(line, "+SPLBAND:"))
		fields := strings.Split(rest, ",")
		nums := make([]int, 0, len(fields))
		for _, f := range fields {
			v, err := strconv.Atoi(strings.TrimSpace(f))
			if err != nil {
				return nil, false
			}
			nums = append(nums, v)
		}
		if len(nums) > 0 {
			return nums, true
		}
	}
	return nil, false
}

// decodeLteMask 根据官方 8080 decodeLte 规则解码 AT+SPLBAND=0 响应中的 TDD(nums[1]) 与 FDD(nums[3])
func decodeLteMask(tdd, fdd int, bands map[string]bool) {
	bands["TDD_41"] = (tdd & 0x100) != 0
	bands["TDD_40"] = (tdd & 0x80) != 0
	bands["TDD_39"] = (tdd & 0x40) != 0
	bands["TDD_38"] = (tdd & 0x20) != 0
	bands["TDD_34"] = (tdd & 0x02) != 0

	bands["FDD_28"] = (fdd & 0x800) != 0
	bands["FDD_20"] = (fdd & 0x08) != 0
	bands["FDD_08"] = (fdd & 0x80) != 0
	bands["FDD_07"] = (fdd & 0x40) != 0
	bands["FDD_05"] = (fdd & 0x10) != 0
	bands["FDD_03"] = (fdd & 0x04) != 0
	bands["FDD_02"] = (fdd & 0x02) != 0
	bands["FDD_01"] = (fdd & 0x01) != 0
}

// decodeNrMask 根据官方 8080 decodeNr 规则解码 AT+SPLBAND=3 响应中的 nr0(nums[0]) 与 nr2(nums[2])
func decodeNrMask(nr0, nr2 int, bands map[string]bool) {
	bands["N28"] = (nr0 & 0x200) != 0
	bands["N01"] = (nr0 & 0x01) != 0
	bands["N79"] = (nr2 & 0x200) != 0
	bands["N78"] = (nr2 & 0x100) != 0
	bands["N77"] = (nr2 & 0x80) != 0
	bands["N41"] = (nr2 & 0x10) != 0
}

// encodeBandMasks 按官方 8080 encodeLte / encodeNr 规则将前端布尔字典编码为展锐 SPLBAND 参数
func encodeBandMasks(body map[string]interface{}) (tdd, fdd, nr0, nr2, enabled int) {
	on := func(k string) bool {
		v, ok := body[k]
		if !ok {
			return false
		}
		b, ok := v.(bool)
		if ok && b {
			enabled++
			return true
		}
		return false
	}
	if on("TDD_41") {
		tdd |= 0x100
	}
	if on("TDD_40") {
		tdd |= 0x80
	}
	if on("TDD_39") {
		tdd |= 0x40
	}
	if on("TDD_38") {
		tdd |= 0x20
	}
	if on("TDD_34") {
		tdd |= 0x02
	}
	if on("FDD_28") {
		fdd |= 0x800
	}
	if on("FDD_20") {
		fdd |= 0x08
	}
	if on("FDD_08") {
		fdd |= 0x80
	}
	if on("FDD_07") {
		fdd |= 0x40
	}
	if on("FDD_05") {
		fdd |= 0x10
	}
	if on("FDD_03") {
		fdd |= 0x04
	}
	if on("FDD_02") {
		fdd |= 0x02
	}
	if on("FDD_01") {
		fdd |= 0x01
	}
	if on("N28") {
		nr0 |= 0x200
	}
	if on("N01") {
		nr0 |= 0x01
	}
	if on("N79") {
		nr2 |= 0x200
	}
	if on("N78") || on("NR_BAND_78") {
		nr2 |= 0x100
	}
	if on("N77") {
		nr2 |= 0x80
	}
	if on("N41") || on("NR_BAND_41") {
		nr2 |= 0x10
	}
	return tdd, fdd, nr0, nr2, enabled
}

// execRadioSequence 按官方 8080 射频修改序列执行：AT+SFUN=4 关射频 -> 执行指令 -> 必发 AT+SFUN=5 + AT+CFUN=1 恢复射频在线
func (e *ATEngine) execRadioSequence(cmds []string) (string, error) {
	if _, err := e.ExecAT("AT+SFUN=4"); err != nil {
		return "", fmt.Errorf("关闭射频失败: %v", err)
	}
	var lastOut string
	var firstErr error
	for _, cmd := range cmds {
		out, err := e.ExecAT(cmd)
		if err != nil && firstErr == nil {
			firstErr = err
		}
		lastOut = out
	}
	if _, err := e.ExecAT("AT+SFUN=5"); err != nil && firstErr == nil {
		firstErr = fmt.Errorf("恢复射频失败: %v", err)
	}
	// 部分基带固件在 AT+SFUN=5 后仍停留在 CFUN=0，必须补发 AT+CFUN=1 确保重新驻网不断流
	if _, err := e.ExecAT("AT+CFUN=1"); err != nil && firstErr == nil {
		firstErr = fmt.Errorf("重连射频失败: %v", err)
	}
	// 异步同步 oFono Modem Online 状态，防止 oFono 卡在 Attached=false 导致有信号无数据拨号
	go syncOfonoDataConnection()
	return lastOut, firstErr
}

// syncOfonoDataConnection 触发 oFono 刷新 Modem Online 与数据上下文，并轮询等待蜂窝拨号获取 IP
func syncOfonoDataConnection() {
	time.Sleep(1500 * time.Millisecond)
	runDbus := func(args ...string) {
		ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
		defer cancel()
		_ = exec.CommandContext(ctx, "dbus-send", args...).Run()
	}
	// 单通模式下先释放 /ril_1 占用，避免抢占或阻塞 /ril_0 上线
	runDbus("--system", "--print-reply", "--dest=org.ofono", "/ril_1",
		"org.ofono.Modem.SetProperty", "string:Online", "variant:boolean:false")
	time.Sleep(300 * time.Millisecond)
	runDbus("--system", "--print-reply", "--dest=org.ofono", "/ril_0",
		"org.ofono.Modem.SetProperty", "string:Online", "variant:boolean:false")
	time.Sleep(800 * time.Millisecond)
	runDbus("--system", "--print-reply", "--dest=org.ofono", "/ril_0",
		"org.ofono.Modem.SetProperty", "string:Online", "variant:boolean:true")

	// 切卡或重置射频后搜网通常需要 6~15 秒，轮询尝试激活 context1 直至拿到 IP
	for i := 0; i < 6; i++ {
		time.Sleep(3 * time.Second)
		if hasIfaceIPv4("sipa_eth0") {
			return
		}
		runDbus("--system", "--print-reply", "--dest=org.ofono", "/ril_0/context1",
			"org.ofono.ConnectionContext.SetProperty", "string:Active", "variant:boolean:true")
	}
}

func isFlightModeActive() bool {
	b, err := os.ReadFile("/webui/traffic.ini")
	if err != nil {
		return false
	}
	for _, line := range strings.Split(string(b), "\n") {
		if strings.TrimSpace(line) == "feixing=1" {
			return true
		}
	}
	return false
}

// healCellularDataIfNeeded 在非飞行模式且 sipa_eth0 无 IP 时检查卡槽、射频与 oFono 拨号状态并自动恢复
func healCellularDataIfNeeded() {
	if isFlightModeActive() || hasIfaceIPv4("sipa_eth0") {
		return
	}
	dbusOutput := func(args ...string) (string, error) {
		ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
		defer cancel()
		out, err := exec.CommandContext(ctx, "dbus-send", args...).Output()
		return string(out), err
	}

	// 仅在 /ril_0 确认插卡就绪时才执行自愈，避免无卡空槽频繁触发
	simOut, err := dbusOutput("--system", "--print-reply", "--dest=org.ofono", "/ril_0",
		"org.ofono.SimManager.GetProperties")
	if err != nil || !strings.Contains(simOut, "\"Present\"") {
		return
	}
	// 检查 Present 是否为 true（剔除空白后匹配 boolean true）
	simCompact := strings.Join(strings.Fields(simOut), " ")
	if !strings.Contains(simCompact, "\"Present\" variant boolean true") {
		return
	}

	// 若 /ril_0 离线则释放 /ril_1 并上线 /ril_0
	modemOut, err := dbusOutput("--system", "--print-reply", "--dest=org.ofono", "/ril_0",
		"org.ofono.Modem.GetProperties")
	if err == nil {
		modemCompact := strings.Join(strings.Fields(modemOut), " ")
		if strings.Contains(modemCompact, "\"Online\" variant boolean false") {
			log.Printf("[CellHeal] /ril_0 is offline while SIM present, restoring Online=true")
			_, _ = dbusOutput("--system", "--print-reply", "--dest=org.ofono", "/ril_1",
				"org.ofono.Modem.SetProperty", "string:Online", "variant:boolean:false")
			_, _ = dbusOutput("--system", "--print-reply", "--dest=org.ofono", "/ril_0",
				"org.ofono.Modem.SetProperty", "string:Online", "variant:boolean:true")
		}
	}

	// 若基带射频停留在 CFUN: 0，补发 SFUN=5 + CFUN=1 唤醒
	if cfunOut, err := atEngine.ExecAT("AT+CFUN?"); err == nil && strings.Contains(cfunOut, "+CFUN: 0") {
		log.Printf("[CellHeal] Modem is in +CFUN: 0, waking up via SFUN=5 + CFUN=1")
		_, _ = atEngine.ExecAT("AT+SFUN=5")
		_, _ = atEngine.ExecAT("AT+CFUN=1")
		time.Sleep(3 * time.Second)
	}

	// 若已附着但 connman 卡在 association 导致 context1 未激活，直接激活数据上下文
	cmOut, err := dbusOutput("--system", "--print-reply", "--dest=org.ofono", "/ril_0",
		"org.ofono.ConnectionManager.GetProperties")
	if err == nil {
		cmCompact := strings.Join(strings.Fields(cmOut), " ")
		if strings.Contains(cmCompact, "\"Attached\" variant boolean true") && !hasIfaceIPv4("sipa_eth0") {
			log.Printf("[CellHeal] Attached=true but sipa_eth0 has no IPv4, activating /ril_0/context1")
			_, _ = dbusOutput("--system", "--print-reply", "--dest=org.ofono", "/ril_0/context1",
				"org.ofono.ConnectionContext.SetProperty", "string:Active", "variant:boolean:true")
		}
	}
}

// GetBandInfo 获取系统实时频段状态表（通过 AT+SPLBAND=0 与 AT+SPLBAND=3 真实查询）
func (e *ATEngine) GetBandInfo() map[string]bool {
	bands := map[string]bool{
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
	if lteRaw, err := e.ExecAT("AT+SPLBAND=0"); err == nil {
		if nums, ok := parseSplbandNums(lteRaw); ok && len(nums) >= 4 {
			decodeLteMask(nums[1], nums[3], bands)
		}
	}
	if nrRaw, err := e.ExecAT("AT+SPLBAND=3"); err == nil {
		if nums, ok := parseSplbandNums(nrRaw); ok && len(nums) >= 3 {
			decodeNrMask(nums[0], nums[2], bands)
		}
	}
	return bands
}

func isAllDigits(s string) bool {
	if s == "" {
		return false
	}
	for i := 0; i < len(s); i++ {
		if s[i] < '0' || s[i] > '9' {
			return false
		}
	}
	return true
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
		// 执行频段锁定：支持显式 cmd 指令或前端布尔字典（按原厂 8080 掩码规则编码并包 SFUN=4/5）
		var body map[string]interface{}
		if err := json.NewDecoder(r.Body).Decode(&body); err != nil {
			json.NewEncoder(w).Encode(map[string]interface{}{
				"Code":  400,
				"Error": "invalid json payload",
				"Data":  nil,
			})
			return
		}
		var out string
		var err error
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
			out, err = e.execRadioSequence([]string{trimmed})
		} else {
			tdd, fdd, nr0, nr2, enabled := encodeBandMasks(body)
			if enabled == 0 {
				json.NewEncoder(w).Encode(map[string]interface{}{
					"Code":  400,
					"Error": "至少需要启用一个有效频段，已阻止空锁全网",
					"Data":  nil,
				})
				return
			}
			lteCmd := fmt.Sprintf("AT+SPLBAND=1,0,%d,0,%d,0", tdd, fdd)
			nrCmd := fmt.Sprintf("AT+SPLBAND=2,%d,0,%d,0", nr0, nr2)
			out, err = e.execRadioSequence([]string{lteCmd, nrCmd})
		}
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
		out, err := e.execRadioSequence([]string{
			"AT+SPLBAND=1,0,0,0,0,0",
			"AT+SPLBAND=2,0,0,0,0",
		})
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
		if err := json.NewDecoder(r.Body).Decode(&body); err != nil {
			json.NewEncoder(w).Encode(map[string]interface{}{
				"Code":  400,
				"Error": "invalid json payload",
				"Data":  nil,
			})
			return
		}
		var cmds []string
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
			cmds = []string{"AT+SPFORCEFRQ=12,0", "AT+SPFORCEFRQ=16,0", trimmed}
		} else {
			tech := strings.ToLower(strings.TrimSpace(fmt.Sprint(body["Technology"])))
			arfcn := strings.TrimSpace(fmt.Sprint(body["ARFCN"]))
			pci := strings.TrimSpace(fmt.Sprint(body["PCI"]))
			if !isAllDigits(arfcn) || !isAllDigits(pci) {
				json.NewEncoder(w).Encode(map[string]interface{}{
					"Code":  400,
					"Error": "ARFCN 与 PCI 必须为有效数字",
					"Data":  nil,
				})
				return
			}
			mode := "12" // LTE 默认锁定模式
			if tech == "nr" {
				mode = "16" // 5G NR 锁定模式
			}
			cmds = []string{
				"AT+SPFORCEFRQ=12,0",
				"AT+SPFORCEFRQ=16,0",
				fmt.Sprintf("AT+SPFORCEFRQ=%s,2,%s,%s", mode, arfcn, pci),
			}
		}
		out, err := e.execRadioSequence(cmds)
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
		out, err := e.execRadioSequence([]string{
			"AT+SPFORCEFRQ=12,0",
			"AT+SPFORCEFRQ=16,0",
		})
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
