package main

import (
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

// 互斥锁被长时间持有时（雷达扫描 scanNow() 全程持锁 10~30 秒），Wi-Fi 开关与切频段
// 必须「快速返回忙」，而不是排队干等 —— 旧版是直接 Lock 无限排队，前端 fetch 又没有超时，
// 结果就是用户看到的「Wi-Fi 开关卡死打不开、频域图探测不了」。
func TestWifiOpsFastFailWhenBusy(t *testing.T) {
	svc := &wifiRadarService{
		runCmd:        func(string, ...string) (string, error) { return "", nil },
		sleep:         func(time.Duration) {},
		softapIniPath: filepath.Join(t.TempDir(), "softap.ini"),
		lockWait:      120 * time.Millisecond,
	}
	svc.mu.Lock() // 模拟雷达扫描正在持锁
	defer svc.mu.Unlock()

	start := time.Now()
	if err := svc.setWifiPower(true); !errors.Is(err, errWifiBusy) {
		t.Fatalf("持锁时 setWifiPower 应返回 errWifiBusy，实际: %v", err)
	}
	if d := time.Since(start); d > 2*time.Second {
		t.Fatalf("setWifiPower 等锁过久（%v），应快速失败", d)
	}

	start = time.Now()
	if err := svc.switchChannel(44, "5G"); !errors.Is(err, errWifiBusy) {
		t.Fatalf("持锁时 switchChannel 应返回 errWifiBusy，实际: %v", err)
	}
	if d := time.Since(start); d > 2*time.Second {
		t.Fatalf("switchChannel 等锁过久（%v），应快速失败", d)
	}
}

// 锁空闲时两条路径行为不变：正常开关与正常切频段仍应成功。
func TestWifiOpsSucceedWhenIdle(t *testing.T) {
	svc := &wifiRadarService{
		runCmd:        func(string, ...string) (string, error) { return "", nil },
		sleep:         func(time.Duration) {},
		softapIniPath: filepath.Join(t.TempDir(), "softap.ini"),
		lockWait:      120 * time.Millisecond,
	}
	if err := svc.setWifiPower(true); err != nil {
		t.Fatalf("空闲时 setWifiPower 应成功，实际: %v", err)
	}
	if err := svc.switchChannel(44, "5G"); err != nil {
		t.Fatalf("空闲时 switchChannel 应成功，实际: %v", err)
	}
}

// connmanTechOutput 生成 connmanctl technologies 的输出片段。
func connmanTechOutput(powered, tethering bool) string {
	b := func(v bool) string {
		if v {
			return "True"
		}
		return "False"
	}
	return "/net/connman/technology/wifi\n  Name = WiFi\n  Type = wifi\n" +
		"  Powered = " + b(powered) + "\n  Connected = False\n  Tethering = " + b(tethering) + "\n"
}

// 射频实况优先：connman 说 Tethering=False 但 carrier=1（热点其实在广播）时必须报告「已启用」——
// 这是「Wi-Fi 实际开着、界面开关却显示关闭、点也点不动」的根因。
func TestGetWifiPowerPrefersCarrier(t *testing.T) {
	carrier := filepath.Join(t.TempDir(), "carrier")
	if err := os.WriteFile(carrier, []byte("1\n"), 0644); err != nil {
		t.Fatal(err)
	}
	svc := &wifiRadarService{
		sleep:       func(time.Duration) {},
		carrierPath: carrier,
		runCmd: func(string, ...string) (string, error) {
			return connmanTechOutput(true, false), nil
		},
	}
	enabled, tethering, err := svc.getWifiPower()
	if err != nil {
		t.Fatalf("getWifiPower() 返回错误: %v", err)
	}
	if !enabled || !tethering {
		t.Fatalf("carrier=1 时即使 connman Tethering=False 也应报告已启用，得到 enabled=%v tethering=%v", enabled, tethering)
	}

	// 展锐实机特性：无 STA 接入时 carrier=0，但只要 connman Tethering=True 或 wpa_cli 为 AP 模式，就应报告已启用
	if err := os.WriteFile(carrier, []byte("0\n"), 0644); err != nil {
		t.Fatal(err)
	}
	svc.runCmd = func(string, ...string) (string, error) { return connmanTechOutput(true, true), nil }
	enabled, tethering, err = svc.getWifiPower()
	if err != nil {
		t.Fatalf("getWifiPower() 返回错误: %v", err)
	}
	if !enabled || !tethering {
		t.Fatalf("carrier=0 但 connman Tethering=True 时应报告已启用，得到 enabled=%v tethering=%v", enabled, tethering)
	}

	// 真正下电关闭：carrier=0 且 connman Powered=False / Tethering=False 且 wpa_cli 非 COMPLETED 时报告未启用
	svc.runCmd = func(string, ...string) (string, error) { return connmanTechOutput(false, false), nil }
	enabled, tethering, err = svc.getWifiPower()
	if err != nil {
		t.Fatalf("getWifiPower() 返回错误: %v", err)
	}
	if enabled || tethering {
		t.Fatalf("Wi-Fi 完全下电时应报告未启用，得到 enabled=%v tethering=%v", enabled, tethering)
	}
}

// 开启 Wi-Fi 时若热点未立即就绪，温和补发 tether wifi on 并在最后保证网桥桥接，
// 严禁执行掐死射频的 connmanctl disable wifi。
func TestSetWifiPowerRetriesWhenHotspotNotUp(t *testing.T) {
	dir := t.TempDir()
	carrier := filepath.Join(dir, "carrier")
	if err := os.WriteFile(carrier, []byte("0\n"), 0644); err != nil {
		t.Fatal(err)
	}
	var cmds []string
	svc := &wifiRadarService{
		sleep:         func(time.Duration) {},
		carrierPath:   carrier,
		softapIniPath: filepath.Join(dir, "softap.ini"),
		runCmd: func(name string, args ...string) (string, error) {
			cmds = append(cmds, name+" "+strings.Join(args, " "))
			return "", nil
		},
	}
	if err := svc.setWifiPower(true); err != nil {
		t.Fatalf("setWifiPower(true) 返回错误: %v", err)
	}
	joined := strings.Join(cmds, "\n")
	if strings.Contains(joined, "connmanctl disable wifi") {
		t.Fatalf("开启 Wi-Fi 过程中严禁调用 disable wifi 误掐热点，实际执行的命令：\n%s", joined)
	}
	if !strings.Contains(joined, "connmanctl tether wifi on") {
		t.Fatalf("应包含拉起热点命令 tether wifi on，实际执行的命令：\n%s", joined)
	}
	if !strings.Contains(joined, "brctl addif tether wlan0") {
		t.Fatalf("应包含网桥保护命令 brctl addif tether wlan0，实际执行的命令：\n%s", joined)
	}
}
// 说明：DFS 信道（5G 52-64）是**可用**的（用户实测确认），切过去后由 restartTethering
// 等足 CAC（雷达检测，最长约 60 秒）再广播。曾一度把 DFS 判为「不可用」并加了拒绝逻辑
// 与其对应的测试，现已按实测回退 —— 这里不再对 DFS 做任何断言。

func TestResolveFallbackChannelAndTetheringUp(t *testing.T) {
	if got := resolveFallbackChannel("2.4G", 0, 0, 36); got != 6 {
		t.Fatalf("2.4G with channel=0 expected fallback 6, got %d", got)
	}
	if got := resolveFallbackChannel("2.4G", 44, 0, 36); got != 6 {
		t.Fatalf("2.4G must reject stale 5G channel 44 and return 6, got %d", got)
	}
	if got := resolveFallbackChannel("2.4G", 0, 11, 36); got != 11 {
		t.Fatalf("2.4G expected saved channel 11, got %d", got)
	}
	if got := resolveFallbackChannel("5G", 0, 6, 0); got != 44 {
		t.Fatalf("5G with channel=0 expected fallback 44, got %d", got)
	}

	apOut := "bssid=e8:6d:98:73:5a:ce\nssid=SZ-test\nmode=AP\nwpa_state=COMPLETED\n"
	if !tetheringUp(func(string, ...string) (string, error) { return apOut, nil }) {
		t.Fatalf("expected mode=AP + wpa_state=COMPLETED to be considered up")
	}
	staOut := "bssid=11:22:33:44:55:66\nssid=campus\nmode=station\nwpa_state=COMPLETED\n"
	if tetheringUp(func(string, ...string) (string, error) { return staOut, nil }) {
		t.Fatalf("expected mode=station + wpa_state=COMPLETED NOT to be considered AP up")
	}
}


