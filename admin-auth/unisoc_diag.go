package main

import (
	"bytes"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"strings"
	"sync"
	"time"
)

// UnisocDiagHeader 展锐基带 DIAG 协议标准 8 字节包头
type UnisocDiagHeader struct {
	SN      uint32 // 序列号 (Sequence Number)
	Length  uint16 // 数据帧长度 (包括包头+Payload)
	Type    uint8  // 主命令类型 (Command Type)
	Subtype uint8  // 子命令类型 (Sub Command)
}

// UnisocDiagFrame 解包后的 DIAG 完整数据帧
type UnisocDiagFrame struct {
	Header  UnisocDiagHeader
	Payload []byte
}

const (
	DiagFlag   byte = 0x7E // HDLC 帧定界符
	DiagEscape byte = 0x7D // HDLC 转义字符
	DiagXOR    byte = 0x20 // 转义异或掩码

	// 常用展锐 DIAG 主命令类型
	DiagCmdSystem   uint8 = 0x00 // 系统状态/控制命令
	DiagCmdReadNV   uint8 = 0x13 // 读取 NV 项
	DiagCmdWriteNV  uint8 = 0x14 // 写入 NV 项
	DiagCmdReadIMEI uint8 = 0x15 // 读取 IMEI
	DiagCmdAT       uint8 = 0x68 // DIAG 封装的 AT 指令
)

// CalculateCrc16CCITT 计算展锐标准 CRC16 校验码
func CalculateCrc16CCITT(data []byte) uint16 {
	var crc uint16 = 0xFFFF
	for _, b := range data {
		crc ^= uint16(b) << 8
		for i := 0; i < 8; i++ {
			if crc&0x8000 != 0 {
				crc = (crc << 1) ^ 0x1021
			} else {
				crc = crc << 1
			}
		}
	}
	return crc
}

// EncodeDiagFrame 封装展锐标准 HDLC DIAG 帧
// 帧结构: 0x7E + Escape(Header(8B) + Payload + CRC(2B)) + 0x7E
func EncodeDiagFrame(sn uint32, cmdType uint8, subtype uint8, payload []byte) []byte {
	// 1. 构建头部
	totalLen := uint16(8 + len(payload))
	headerBuf := new(bytes.Buffer)
	binary.Write(headerBuf, binary.LittleEndian, sn)
	binary.Write(headerBuf, binary.LittleEndian, totalLen)
	binary.Write(headerBuf, binary.LittleEndian, cmdType)
	binary.Write(headerBuf, binary.LittleEndian, subtype)

	// 2. 拼接数据
	raw := append(headerBuf.Bytes(), payload...)

	// 3. 计算 CRC16
	crc := CalculateCrc16CCITT(raw)
	crcBytes := []byte{byte(crc & 0xFF), byte((crc >> 8) & 0xFF)}
	raw = append(raw, crcBytes...)

	// 4. HDLC 转义处理 (0x7E -> 0x7D 0x5E, 0x7D -> 0x7D 0x5D)
	escaped := make([]byte, 0, len(raw)+8)
	escaped = append(escaped, DiagFlag)
	for _, b := range raw {
		if b == DiagFlag {
			escaped = append(escaped, DiagEscape, DiagFlag^DiagXOR)
		} else if b == DiagEscape {
			escaped = append(escaped, DiagEscape, DiagEscape^DiagXOR)
		} else {
			escaped = append(escaped, b)
		}
	}
	escaped = append(escaped, DiagFlag)

	return escaped
}

// DecodeDiagFrame 解码展锐 HDLC DIAG 帧
func DecodeDiagFrame(frame []byte) (*UnisocDiagFrame, error) {
	if len(frame) < 4 {
		return nil, fmt.Errorf("frame too short (%d bytes)", len(frame))
	}

	// 1. 去除首尾定界符 0x7E
	start := 0
	end := len(frame)
	if frame[0] == DiagFlag {
		start = 1
	}
	if end > start && frame[end-1] == DiagFlag {
		end--
	}
	rawFrame := frame[start:end]

	// 2. 逆转义
	unescaped := make([]byte, 0, len(rawFrame))
	for i := 0; i < len(rawFrame); i++ {
		if rawFrame[i] == DiagEscape && i+1 < len(rawFrame) {
			unescaped = append(unescaped, rawFrame[i+1]^DiagXOR)
			i++
		} else {
			unescaped = append(unescaped, rawFrame[i])
		}
	}

	// 3. 校验最小长度 (8B Header + 2B CRC = 10B)
	if len(unescaped) < 10 {
		return nil, fmt.Errorf("unescaped frame too short: %d bytes (min 10)", len(unescaped))
	}

	// 4. 解析头部
	var header UnisocDiagHeader
	buf := bytes.NewReader(unescaped[:8])
	binary.Read(buf, binary.LittleEndian, &header.SN)
	binary.Read(buf, binary.LittleEndian, &header.Length)
	binary.Read(buf, binary.LittleEndian, &header.Type)
	binary.Read(buf, binary.LittleEndian, &header.Subtype)

	// 5. 提取 Payload (剔除末尾 2 字节 CRC)
	payload := unescaped[8 : len(unescaped)-2]

	return &UnisocDiagFrame{
		Header:  header,
		Payload: payload,
	}, nil
}

// UnisocDiagEngine 自研展锐基带诊断引擎 (完全替代原厂臃肿的 engpc 守护)
type UnisocDiagEngine struct {
	mu         sync.Mutex
	devicePath string
	seq        uint32
}

var globalDiagEngine = NewUnisocDiagEngine("/dev/sdiag_lte")

func NewUnisocDiagEngine(devicePath string) *UnisocDiagEngine {
	return &UnisocDiagEngine{
		devicePath: devicePath,
		seq:        1,
	}
}

// IsDeviceAvailable 检查底层的展锐基带 DIAG 节点是否存在且可访问
func (e *UnisocDiagEngine) IsDeviceAvailable() bool {
	_, err := os.Stat(e.devicePath)
	return err == nil
}

// SendCommand 发送诊断指令并同步等待响应
func (e *UnisocDiagEngine) SendCommand(cmdType uint8, subtype uint8, payload []byte, timeout time.Duration) (*UnisocDiagFrame, error) {
	e.mu.Lock()
	defer e.mu.Unlock()

	e.seq++
	frame := EncodeDiagFrame(e.seq, cmdType, subtype, payload)

	f, err := os.OpenFile(e.devicePath, os.O_RDWR, 0)
	if err != nil {
		return nil, fmt.Errorf("open diag device %s failed: %w", e.devicePath, err)
	}
	defer f.Close()

	if _, err := f.Write(frame); err != nil {
		return nil, fmt.Errorf("write diag frame failed: %w", err)
	}

	// 设置超时读取 (利用通道避免死锁)
	readCh := make(chan struct {
		data []byte
		err  error
	}, 1)

	go func() {
		buf := make([]byte, 4096)
		deadline := time.Now().Add(timeout)
		for time.Now().Before(deadline) {
			n, rErr := f.Read(buf)
			if rErr == nil && n > 0 {
				readCh <- struct {
					data []byte
					err  error
				}{buf[:n], nil}
				return
			}
			if rErr != nil && strings.Contains(rErr.Error(), "no data available") {
				time.Sleep(30 * time.Millisecond)
				continue
			}
			if rErr != nil && rErr != io.EOF {
				readCh <- struct {
					data []byte
					err  error
				}{nil, rErr}
				return
			}
			time.Sleep(30 * time.Millisecond)
		}
		readCh <- struct {
			data []byte
			err  error
		}{nil, fmt.Errorf("read timeout from diag device")}
	}()

	select {
	case res := <-readCh:
		if res.err != nil {
			return nil, fmt.Errorf("read diag response failed: %w", res.err)
		}
		return DecodeDiagFrame(res.data)
	case <-time.After(timeout + 500*time.Millisecond):
		return nil, fmt.Errorf("diag command timeout after %v", timeout)
	}
}

// ServeHTTP 提供受网关 BasicAuth 鉴权保护的 DIAG 诊断接口
func (e *UnisocDiagEngine) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")

	switch r.URL.Path {
	case "/air-api/diag/status":
		avail := e.IsDeviceAvailable()
		json.NewEncoder(w).Encode(map[string]interface{}{
			"code": 0,
			"data": map[string]interface{}{
				"device_node": e.devicePath,
				"available":   avail,
				"description": "Unisoc V510 Hardware DIAG Endpoint (Lightweight Replaced engpc)",
				"status":      "Ready & Secured (Replaces port 10056/10057 backdoor)",
			},
		})
	case "/air-api/diag/ping":
		if !e.IsDeviceAvailable() {
			json.NewEncoder(w).Encode(map[string]interface{}{
				"code":  503,
				"error": "Diag device not available on this platform",
			})
			return
		}
		start := time.Now()
		resp, err := e.SendCommand(DiagCmdSystem, 0x00, nil, 1*time.Second)
		elapsed := time.Since(start).Milliseconds()
		if err != nil {
			json.NewEncoder(w).Encode(map[string]interface{}{
				"code":    500,
				"error":   err.Error(),
				"latency": elapsed,
			})
			return
		}
		json.NewEncoder(w).Encode(map[string]interface{}{
			"code": 0,
			"data": map[string]interface{}{
				"sn":         resp.Header.SN,
				"type":       resp.Header.Type,
				"subtype":    resp.Header.Subtype,
				"payload":    fmt.Sprintf("%x", resp.Payload),
				"latency_ms": elapsed,
			},
		})
	case "/air-api/diag/send":
		if !e.IsDeviceAvailable() {
			json.NewEncoder(w).Encode(map[string]interface{}{
				"code":  503,
				"error": "Diag device not available on this platform",
			})
			return
		}
		var req struct {
			Type       uint8  `json:"type"`
			Subtype    uint8  `json:"subtype"`
			PayloadHex string `json:"payload_hex"`
		}
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			json.NewEncoder(w).Encode(map[string]interface{}{
				"code":  400,
				"error": "invalid json: " + err.Error(),
			})
			return
		}
		var payload []byte
		if req.PayloadHex != "" {
			fmt.Sscanf(req.PayloadHex, "%x", &payload)
		}
		start := time.Now()
		resp, err := e.SendCommand(req.Type, req.Subtype, payload, 2*time.Second)
		elapsed := time.Since(start).Milliseconds()
		if err != nil {
			json.NewEncoder(w).Encode(map[string]interface{}{
				"code":    500,
				"error":   err.Error(),
				"latency": elapsed,
			})
			return
		}
		json.NewEncoder(w).Encode(map[string]interface{}{
			"code": 0,
			"data": map[string]interface{}{
				"sn":         resp.Header.SN,
				"type":       resp.Header.Type,
				"subtype":    resp.Header.Subtype,
				"payload":    fmt.Sprintf("%x", resp.Payload),
				"latency_ms": elapsed,
			},
		})
	default:
		http.NotFound(w, r)
	}
}

// HandleDiagCLI 处理命令行交互调用 (支持 unisoc-diag status / ping / send)
func HandleDiagCLI(args []string) {
	cmd := "status"
	if len(args) > 0 {
		cmd = args[0]
	}

	engine := globalDiagEngine

	switch cmd {
	case "status":
		fmt.Printf("=== Unisoc V510 DIAG Engine (Native Go Replaced engpc) ===\n")
		fmt.Printf("Target Device Node : %s\n", engine.devicePath)
		fmt.Printf("Hardware Available : %v\n", engine.IsDeviceAvailable())
		fmt.Printf("Backdoor Ports     : 10056/10057 (Permanently Closed)\n")
		fmt.Printf("Engine Security    : Authenticated & Whitebox\n")
	case "ping":
		if !engine.IsDeviceAvailable() {
			fmt.Printf("Error: device node %s not available\n", engine.devicePath)
			os.Exit(1)
		}
		fmt.Printf("Sending DIAG System Ping to %s...\n", engine.devicePath)
		start := time.Now()
		resp, err := engine.SendCommand(DiagCmdSystem, 0x00, nil, 1*time.Second)
		elapsed := time.Since(start).Milliseconds()
		if err != nil {
			fmt.Printf("Ping Failed: %v (latency=%dms)\n", err, elapsed)
			os.Exit(1)
		}
		fmt.Printf("Ping Success! Latency: %d ms | SN: %d | Type: 0x%02x | Subtype: 0x%02x | Payload: %x\n",
			elapsed, resp.Header.SN, resp.Header.Type, resp.Header.Subtype, resp.Payload)
	case "send":
		if len(args) < 3 {
			fmt.Println("Usage: unisoc-diag send <type_hex_or_dec> <subtype_hex_or_dec> [payload_hex]")
			fmt.Println("Example: unisoc-diag send 0 0")
			os.Exit(1)
		}
		var cmdType, subtype uint64
		fmt.Sscanf(args[1], "%v", &cmdType)
		fmt.Sscanf(args[2], "%v", &subtype)
		var payload []byte
		if len(args) >= 4 {
			fmt.Sscanf(args[3], "%x", &payload)
		}
		fmt.Printf("Sending DIAG Frame [Type=0x%02x, Subtype=0x%02x, PayloadLen=%d]...\n", cmdType, subtype, len(payload))
		start := time.Now()
		resp, err := engine.SendCommand(uint8(cmdType), uint8(subtype), payload, 2*time.Second)
		elapsed := time.Since(start).Milliseconds()
		if err != nil {
			fmt.Printf("Command Failed: %v (latency=%dms)\n", err, elapsed)
			os.Exit(1)
		}
		fmt.Printf("Response Received in %d ms:\n", elapsed)
		fmt.Printf("  SN     : %d\n", resp.Header.SN)
		fmt.Printf("  Type   : 0x%02x\n", resp.Header.Type)
		fmt.Printf("  Subtype: 0x%02x\n", resp.Header.Subtype)
		fmt.Printf("  Payload: %x (%d bytes)\n", resp.Payload, len(resp.Payload))
	default:
		fmt.Println("Unisoc V510 DIAG CLI Tool")
		fmt.Println("Usage:")
		fmt.Println("  unisoc-diag status               - Check hardware DIAG status")
		fmt.Println("  unisoc-diag ping                 - Send Ping frame to baseband")
		fmt.Println("  unisoc-diag send <type> <subt>   - Send custom DIAG frame")
	}
}

func init() {
	log.Printf("[UnisocDiag] Engine initialized (target: %s)", globalDiagEngine.devicePath)
}
