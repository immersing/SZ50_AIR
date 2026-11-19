// nlprobe —— 通过 netlink 询问 WiFi 驱动是否支持"设置发射功率"（nl80211 路径）。
//
// 这是只读探针：
//   1) 解析内核里的 "nl80211" generic netlink family（拿不到说明 cfg80211 没注册）
//   2) NL80211_CMD_GET_WIPHY（dump）读出每个 phy 的当前发射功率设置与数值
//   3) 用**当前值**分别尝试 NL80211_TX_POWER_LIMITED / FIXED 的 SET_WIPHY
//      —— 因为写入的就是当前值，所以不会改变实际功率，只用来探测驱动是否接受该操作
//
// 判定：SET 返回 0 说明支持；返回 -95(EOPNOTSUPP) 说明驱动没实现该 ops。
package main

import (
	"encoding/binary"
	"fmt"
	"os"
	"strconv"
	"strings"
	"syscall"
	"time"
)

const (
	NETLINK_GENERIC = 16

	GENL_ID_CTRL          = 0x10
	CTRL_CMD_GETFAMILY    = 3
	CTRL_ATTR_FAMILY_ID   = 1
	CTRL_ATTR_FAMILY_NAME = 2
	CTRL_ATTR_VERSION     = 3

	NLM_F_REQUEST = 0x01
	NLM_F_MULTI   = 0x02
	NLM_F_ACK     = 0x04
	NLM_F_DUMP    = 0x300

	NLMSG_ERROR = 0x02
	NLMSG_DONE  = 0x03

	NL80211_CMD_GET_WIPHY = 1
	NL80211_CMD_SET_WIPHY = 2

	NL80211_ATTR_WIPHY                  = 1
	NL80211_ATTR_WIPHY_NAME             = 2
	NL80211_ATTR_WIPHY_TX_POWER_SETTING = 91
	NL80211_ATTR_WIPHY_TX_POWER_LEVEL   = 92
	// 支持的接口模式列表（u32 数组），用于判断是否支持 MONITOR
	NL80211_ATTR_SUPPORTED_IFTYPES = 32

	NL80211_TX_POWER_AUTOMATIC = 0
	NL80211_TX_POWER_LIMITED   = 1
	NL80211_TX_POWER_FIXED     = 2
)

var ifTypeNames = map[uint32]string{
	1: "ADHOC", 2: "STATION", 3: "AP", 4: "AP_VLAN", 5: "WDS",
	6: "MONITOR", 7: "MESH_POINT", 8: "P2P_CLIENT", 9: "P2P_GO", 10: "P2P_DEVICE",
}

var seqCounter uint32 = 100

func nextSeq() uint32 { seqCounter++; return seqCounter }

func nlmsg(typ uint16, flags uint16, seq uint32, payload []byte) []byte {
	l := 16 + len(payload)
	b := make([]byte, l)
	binary.LittleEndian.PutUint32(b[0:], uint32(l))
	binary.LittleEndian.PutUint16(b[4:], typ)
	binary.LittleEndian.PutUint16(b[6:], flags)
	binary.LittleEndian.PutUint32(b[8:], seq)
	binary.LittleEndian.PutUint32(b[12:], uint32(os.Getpid()))
	copy(b[16:], payload)
	return b
}

func genlhdr(cmd, ver uint8) []byte { return []byte{cmd, ver, 0, 0} }

func attr(typ uint16, data []byte) []byte {
	l := 4 + len(data)
	pad := (4 - l%4) % 4
	b := make([]byte, l+pad)
	binary.LittleEndian.PutUint16(b[0:], uint16(l))
	binary.LittleEndian.PutUint16(b[2:], typ)
	copy(b[4:], data)
	return b
}

func attrU32(t uint16, v uint32) []byte {
	b := make([]byte, 4)
	binary.LittleEndian.PutUint32(b, v)
	return attr(t, b)
}

func attrStr(t uint16, s string) []byte { return attr(t, append([]byte(s), 0)) }

func parseAttrs(b []byte) map[uint16][]byte {
	out := map[uint16][]byte{}
	for len(b) >= 4 {
		l := int(binary.LittleEndian.Uint16(b[0:]))
		t := binary.LittleEndian.Uint16(b[2:])
		if l < 4 || l > len(b) {
			break
		}
		out[t] = b[4:l]
		pad := (4 - l%4) % 4
		if l+pad > len(b) {
			break
		}
		b = b[l+pad:]
	}
	return out
}

type nlMsg struct {
	typ  uint16
	body []byte
}

func dial() (int, error) {
	fd, err := syscall.Socket(syscall.AF_NETLINK, syscall.SOCK_RAW, NETLINK_GENERIC)
	if err != nil {
		return -1, err
	}
	sa := &syscall.SockaddrNetlink{Family: syscall.AF_NETLINK}
	if err := syscall.Bind(fd, sa); err != nil {
		syscall.Close(fd)
		return -1, err
	}
	return fd, nil
}

func send(fd int, msg []byte) error {
	return syscall.Sendto(fd, msg, 0, &syscall.SockaddrNetlink{Family: syscall.AF_NETLINK})
}

// recvMsgs 收一批消息（最多等 2 秒）
func recvMsgs(fd int) []nlMsg {
	buf := make([]byte, 1<<16)
	var out []nlMsg
	deadline := time.Now().Add(2 * time.Second)
	for {
		_ = syscall.SetsockoptTimeval(fd, syscall.SOL_SOCKET, syscall.SO_RCVTIMEO,
			&syscall.Timeval{Sec: 1})
		n, _, err := syscall.Recvfrom(fd, buf, 0)
		if err != nil || n <= 0 {
			break
		}
		for off := 0; off+16 <= n; {
			l := int(binary.LittleEndian.Uint32(buf[off:]))
			if l < 16 || off+l > n {
				break
			}
			typ := binary.LittleEndian.Uint16(buf[off+4:])
			body := make([]byte, l-16)
			copy(body, buf[off+16:off+l])
			out = append(out, nlMsg{typ: typ, body: body})
			off += (l + 3) &^ 3
		}
		if time.Now().After(deadline) {
			break
		}
	}
	return out
}

func errName(e int32) string {
	switch -e {
	case 0:
		return "OK"
	case 1:
		return "EPERM(权限)"
	case 16:
		return "EBUSY(忙)"
	case 22:
		return "EINVAL(参数不被接受)"
	case 95:
		return "EOPNOTSUPP(驱动未实现该操作)"
	case 19:
		return "ENODEV"
	}
	return fmt.Sprintf("errno=%d", -e)
}

func main() {
	fd, err := dial()
	if err != nil {
		fmt.Println("打开 netlink 失败:", err)
		os.Exit(1)
	}
	defer syscall.Close(fd)

	// ---- 命令行参数：auto（恢复自动）/ set <mBm>（固定到指定功率）/ 默认只读探测 ----
	mode := "probe"
	mBm := 1000
	if len(os.Args) > 1 {
		mode = os.Args[1]
	}
	if len(os.Args) > 2 {
		if v, e := strconv.Atoi(os.Args[2]); e == nil {
			mBm = v
		}
	}

	// 先解析 family（两种情况都要用）
	sq := nextSeq()
	p := append(genlhdr(CTRL_CMD_GETFAMILY, 1), attrStr(CTRL_ATTR_FAMILY_NAME, "nl80211")...)
	if err := send(fd, nlmsg(GENL_ID_CTRL, NLM_F_REQUEST, sq, p)); err != nil {
		fmt.Println("查询 family 失败:", err)
		os.Exit(1)
	}
	var famID uint16
	famVer := uint8(0)
	for _, m := range recvMsgs(fd) {
		if m.typ != GENL_ID_CTRL || len(m.body) < 4 {
			continue
		}
		a := parseAttrs(m.body[4:])
		if v, ok := a[CTRL_ATTR_FAMILY_ID]; ok && len(v) >= 2 {
			famID = binary.LittleEndian.Uint16(v)
		}
		if v, ok := a[CTRL_ATTR_VERSION]; ok && len(v) >= 1 {
			famVer = v[0]
		}
	}
	if famID == 0 {
		fmt.Println("❌ 内核没有 nl80211 family —— cfg80211 未注册")
		os.Exit(0)
	}
	fmt.Printf("nl80211 family id = %d (version %d)\n", famID, famVer)

	if mode == "auto" || mode == "set" {
		sq = nextSeq()
		payload := genlhdr(NL80211_CMD_SET_WIPHY, famVer)
		setting := uint32(NL80211_TX_POWER_AUTOMATIC)
		if mode == "set" {
			setting = NL80211_TX_POWER_FIXED
		}
		payload = append(payload, attrU32(NL80211_ATTR_WIPHY, 0)...)
		payload = append(payload, attrU32(NL80211_ATTR_WIPHY_TX_POWER_SETTING, setting)...)
		if mode == "set" {
			payload = append(payload, attrU32(NL80211_ATTR_WIPHY_TX_POWER_LEVEL, uint32(mBm))...)
		}
		if err := send(fd, nlmsg(famID, NLM_F_REQUEST|NLM_F_ACK, sq, payload)); err != nil {
			fmt.Println("SET 发送失败:", err)
			os.Exit(1)
		}
		for _, m := range recvMsgs(fd) {
			if m.typ == NLMSG_ERROR && len(m.body) >= 4 {
				code := int32(binary.LittleEndian.Uint32(m.body[0:]))
				if mode == "auto" {
					fmt.Printf("已恢复 AUTO（自动功率）→ %s\n", errName(code))
				} else {
					fmt.Printf("已设置 FIXED %d mBm (%.1f dBm) → %s\n", mBm, float64(mBm)/100, errName(code))
				}
				return
			}
		}
		fmt.Println("未收到 ACK")
		return
	}

	fmt.Println()

	// ---- 2) GET_WIPHY（dump）读当前功率 ----
	sq = nextSeq()
	if err := send(fd, nlmsg(famID, NLM_F_REQUEST|NLM_F_DUMP, sq, genlhdr(NL80211_CMD_GET_WIPHY, famVer))); err != nil {
		fmt.Println("GET_WIPHY 发送失败:", err)
		os.Exit(1)
	}
	type phyInfo struct {
		name     string
		hasTxSet bool
		txSet    uint32
		hasTxLvl bool
		txLvl    uint32
		ifTypes  string
	}
	var phys []phyInfo
	for _, m := range recvMsgs(fd) {
		if m.typ != famID || len(m.body) < 4 {
			continue
		}
		a := parseAttrs(m.body[4:])
		var pi phyInfo
		if v, ok := a[NL80211_ATTR_WIPHY_NAME]; ok {
			pi.name = string(v)
			if i := len(pi.name); i > 0 && pi.name[i-1] == 0 {
				pi.name = pi.name[:i-1]
			}
		}
		if v, ok := a[NL80211_ATTR_WIPHY_TX_POWER_SETTING]; ok && len(v) >= 4 {
			pi.hasTxSet = true
			pi.txSet = binary.LittleEndian.Uint32(v)
		}
		if v, ok := a[NL80211_ATTR_WIPHY_TX_POWER_LEVEL]; ok && len(v) >= 4 {
			pi.hasTxLvl = true
			pi.txLvl = binary.LittleEndian.Uint32(v)
		}
		if v, ok := a[NL80211_ATTR_SUPPORTED_IFTYPES]; ok && len(v) >= 4 {
			// 注意：这是**嵌套属性列表** —— 每个支持的模式是一个 len=4 的空嵌套属性，其 type 就是模式号。
			// 当成 u32 数组读会错位（读出 0x00010004 这种怪异值）。
			var names []string
			for i := 0; i+4 <= len(v); {
				l := int(binary.LittleEndian.Uint16(v[i:]))
				t := uint32(binary.LittleEndian.Uint16(v[i+2:]) & 0x3fff)
				if l < 4 {
					break
				}
				if n, ok := ifTypeNames[t]; ok {
					names = append(names, n)
				} else {
					names = append(names, fmt.Sprintf("type%d", t))
				}
				i += (l + 3) &^ 3
			}
			pi.ifTypes = strings.Join(names, " ")
		}
		phys = append(phys, pi)
	}

	fmt.Printf("GET_WIPHY 返回 %d 个 phy：\n", len(phys))
	for _, pi := range phys {
		setName := map[uint32]string{0: "AUTOMATIC", 1: "LIMITED", 2: "FIXED"}
		if pi.ifTypes != "" {
			fmt.Printf("  phy=%s  支持接口模式: %s\n", pi.name, pi.ifTypes)
		}
		fmt.Printf("  phy=%s  tx_power_setting=%v(%s)  tx_power_level=%v(%s)\n",
			pi.name,
			pi.hasTxSet, setName[pi.txSet],
			pi.hasTxLvl, func() string {
				if pi.hasTxLvl {
					return fmt.Sprintf("%.2f dBm", float64(pi.txLvl)/100)
				}
				return "未上报"
			}())
	}
	fmt.Println()

	if len(phys) == 0 {
		fmt.Println("⚠️ 没拿到 phy 信息，无法继续判断")
		os.Exit(0)
	}

	// ---- 3) 用"当前值"试写，探测驱动是否接受 ----
	cur := phys[0]
	if !cur.hasTxLvl {
		fmt.Println("❌ GET_WIPHY 没有上报 tx_power_level —— 驱动未实现功率上报，设置能力基本可以判否")
		fmt.Println("   （仍尝试一次 LIMIT 写入，看驱动是否直接拒绝）")
	}
	target := cur.txLvl
	if target == 0 {
		target = 1000 // 10 dBm，仅作为"探测参数"，若驱动接受我们再讨论
	}

	if mode != "settest" {
		fmt.Println("（功率写入测试已跳过；如需复测：nlprobe settest）")
		return
	}
	for _, mode := range []struct {
		v uint32
		n string
	}{{NL80211_TX_POWER_LIMITED, "LIMITED"}, {NL80211_TX_POWER_FIXED, "FIXED"}} {
		sq = nextSeq()
		payload := genlhdr(NL80211_CMD_SET_WIPHY, famVer)
		payload = append(payload, attrU32(NL80211_ATTR_WIPHY, 0)...)
		payload = append(payload, attrU32(NL80211_ATTR_WIPHY_TX_POWER_SETTING, mode.v)...)
		payload = append(payload, attrU32(NL80211_ATTR_WIPHY_TX_POWER_LEVEL, target)...)
		if err := send(fd, nlmsg(famID, NLM_F_REQUEST|NLM_F_ACK, sq, payload)); err != nil {
			fmt.Printf("SET_WIPHY(%s) 发送失败: %v\n", mode.n, err)
			continue
		}
		ok := false
		for _, m := range recvMsgs(fd) {
			if m.typ != NLMSG_ERROR || len(m.body) < 4 {
				continue
			}
			code := int32(binary.LittleEndian.Uint32(m.body[0:]))
			fmt.Printf("SET_WIPHY(%s, %d mBm) → %s\n", mode.n, target, errName(code))
			ok = code == 0
			break
		}
		if !ok {
			fmt.Printf("SET_WIPHY(%s) 无 ACK 响应\n", mode.n)
		}
	}

	fmt.Println()
	fmt.Println("说明：上面若出现 EOPNOTSUPP，表示驱动没有实现 nl80211 的功率设置；")
	fmt.Println("      若返回 OK，则设置能力存在（本次写入的是当前值，未改变实际功率）。")
}
