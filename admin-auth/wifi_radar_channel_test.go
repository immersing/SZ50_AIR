package main

import (
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"
)

// writeSoftapIni 必须原子落地：不留 .tmp 残留，且内容可被 readSoftapChannel 读回。
func TestWriteAndReadSoftapChannel(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "wifi", "hostapd", "softap.ini")

	if err := writeSoftapIni(path, 44); err != nil {
		t.Fatalf("writeSoftapIni(44) 失败: %v", err)
	}
	s := &wifiRadarService{softapIniPath: path}
	if got := s.readSoftapChannel(); got != 44 {
		t.Fatalf("readSoftapChannel() = %d, want 44", got)
	}
	if _, err := os.Stat(path + ".tmp"); !os.IsNotExist(err) {
		t.Errorf("原子写不应残留临时文件 %s.tmp", path)
	}

	// 覆盖写：rename 之后内容应整体替换，而不是被截断成空文件
	if err := writeSoftapIni(path, 157); err != nil {
		t.Fatalf("writeSoftapIni(157) 失败: %v", err)
	}
	if got := s.readSoftapChannel(); got != 157 {
		t.Fatalf("覆盖写后 readSoftapChannel() = %d, want 157", got)
	}

	// 设备上该文件会被掉电清空成 0 字节，此时必须报 0（交由看门狗/自愈逻辑重建），
	// 而不是把空值当成合法信道。
	if err := os.WriteFile(path, []byte(""), 0666); err != nil {
		t.Fatal(err)
	}
	if got := s.readSoftapChannel(); got != 0 {
		t.Fatalf("空文件时 readSoftapChannel() = %d, want 0", got)
	}

	// 非法值同样不算有效信道
	if err := os.WriteFile(path, []byte("channel=abc\n"), 0666); err != nil {
		t.Fatal(err)
	}
	if got := s.readSoftapChannel(); got != 0 {
		t.Fatalf("非法内容时 readSoftapChannel() = %d, want 0", got)
	}

	// 空路径应安全返回，不 panic
	empty := &wifiRadarService{}
	if got := empty.readSoftapChannel(); got != 0 {
		t.Fatalf("空 softapIniPath 时 readSoftapChannel() = %d, want 0", got)
	}
}

// 回归测试：关闭 Wi-Fi 后 wifi 段全为 False 时，不能因为 settings 里 [Gadget] 段有
// Tethering=true 就把状态判成"已启用"（原实现用全文 strings.Contains 会命中 gadget 段）。
func TestGetWifiPowerIgnoresOtherTechnologies(t *testing.T) {
	technologies := `/net/connman/technology/gadget
  Name = Gadget
  Type = gadget
  Powered = True
  Connected = False
  Tethering = True
/net/connman/technology/wifi
  Name = WiFi
  Type = wifi
  Powered = False
  Connected = False
  Tethering = False
  TetheringIdentifier = SZ-immersing-5G
`
	svc := &wifiRadarService{
		sleep: func(time.Duration) {},
		runCmd: func(name string, args ...string) (string, error) {
			return technologies, nil
		},
	}
	enabled, tethering, err := svc.getWifiPower()
	if err != nil {
		t.Fatalf("getWifiPower() 返回错误: %v", err)
	}
	if enabled || tethering {
		t.Fatalf("Wi-Fi 段 Powered/Tethering 均为 False 时不应报告已启用，得到 enabled=%v tethering=%v", enabled, tethering)
	}
}

// Wi-Fi 段正常开启时（Powered/Tethering 为 True）应报告已启用。
func TestGetWifiPowerReportsEnabled(t *testing.T) {
	technologies := `/net/connman/technology/wifi
  Name = WiFi
  Type = wifi
  Powered = True
  Connected = False
  Tethering = True
`
	svc := &wifiRadarService{
		sleep: func(time.Duration) {},
		runCmd: func(name string, args ...string) (string, error) {
			return technologies, nil
		},
	}
	enabled, tethering, err := svc.getWifiPower()
	if err != nil {
		t.Fatalf("getWifiPower() 返回错误: %v", err)
	}
	if !enabled || !tethering {
		t.Fatalf("Wi-Fi 段开启时应报告已启用，得到 enabled=%v tethering=%v", enabled, tethering)
	}
}

// 驱动钩子日志是真实信道的首选来源：hook 的 Y 值应压过 wpa_cli 的滞后 freq。
func TestGetCurrentWifiPrefersDriverHook(t *testing.T) {
	svc := &wifiRadarService{
		sleep:         func(time.Duration) {},
		softapIniPath: filepath.Join(t.TempDir(), "softap.ini"),
		settingsPath:  filepath.Join(t.TempDir(), "missing_settings"),
		runCmd: func(name string, args ...string) (string, error) {
			switch name {
			case "/usr/sbin/wpa_cli":
				return "bssid=e8:6d:98:73:5a:ce\nfreq=5180\nssid=SZ-immersing-5G\nwpa_state=COMPLETED\n", nil
			case "/bin/dmesg":
				return "[  687.600369] c0 sc2355 sprd-wlan:sprdwl_hook_reset_channel done, reset channel 36 -> 157\n", nil
			}
			return "", nil
		},
	}

	ch, freq, mode, ssid, bssid := svc.getCurrentWifi()
	if ch != 157 || freq != 5785 || mode != "5G" {
		t.Fatalf("应以驱动钩子 Y 为准，得到 ch=%d freq=%d mode=%s", ch, freq, mode)
	}
	if ssid != "SZ-immersing-5G" || bssid != "e8:6d:98:73:5a:ce" {
		t.Fatalf("SSID/BSSID 应取自 wpa_cli，得到 ssid=%q bssid=%q", ssid, bssid)
	}
}

// 取最后一条钩子记录（设备会多次重启热点）。
func TestGetCurrentWifiUsesLatestHookLine(t *testing.T) {
	svc := &wifiRadarService{
		sleep:         func(time.Duration) {},
		softapIniPath: filepath.Join(t.TempDir(), "softap.ini"),
		settingsPath:  filepath.Join(t.TempDir(), "missing_settings"),
		runCmd: func(name string, args ...string) (string, error) {
			switch name {
			case "/bin/dmesg":
				return "[10] c0 sc2355 sprd-wlan:sprdwl_hook_reset_channel done, reset channel 36 -> 44\n" +
					"[20] c1 sc2355 sprd-wlan:sprdwl_hook_reset_channel done, reset channel 44 -> 56\n", nil
			}
			return "", nil
		},
	}
	ch, _, mode, _, _ := svc.getCurrentWifi()
	if ch != 56 || mode != "5G" {
		t.Fatalf("应取最新钩子记录 56，得到 ch=%d mode=%s", ch, mode)
	}
}

// 钩子日志不可用时（dmesg 被清空）回落到驱动输入文件 softap.ini。
func TestGetCurrentWifiFallsBackToSoftapIni(t *testing.T) {
	dir := t.TempDir()
	path := filepath.Join(dir, "softap.ini")
	if err := writeSoftapIni(path, 40); err != nil {
		t.Fatal(err)
	}
	svc := &wifiRadarService{
		sleep:         func(time.Duration) {},
		softapIniPath: path,
		settingsPath:  filepath.Join(dir, "missing_settings"),
		runCmd: func(name string, args ...string) (string, error) {
			if name == "/bin/dmesg" {
				return "", nil // 无钩子记录
			}
			return "freq=5180\nssid=SZ-immersing-5G\n", nil
		},
	}
	ch, freq, mode, _, _ := svc.getCurrentWifi()
	if ch != 40 || freq != 5200 || mode != "5G" {
		t.Fatalf("应回落到 softap.ini 的 40，得到 ch=%d freq=%d mode=%s", ch, freq, mode)
	}
}

// 切换信道后 wpa_cli 仍报旧值；无钩子、无 ini 时才允许使用 wpa_cli 的 freq（最后兜底）。
func TestGetCurrentWifiLastResortWpaCli(t *testing.T) {
	svc := &wifiRadarService{
		sleep:         func(time.Duration) {},
		softapIniPath: filepath.Join(t.TempDir(), "softap.ini"),
		settingsPath:  filepath.Join(t.TempDir(), "missing_settings"),
		runCmd: func(name string, args ...string) (string, error) {
			if name == "/bin/dmesg" {
				return "", nil
			}
			return "freq=2437\nssid=SZ-immersing-5G\n", nil
		},
	}
	ch, freq, mode, _, _ := svc.getCurrentWifi()
	if ch != 6 || freq != 2437 || mode != "2.4G" {
		t.Fatalf("兜底应使用 wpa_cli freq，得到 ch=%d freq=%d mode=%s", ch, freq, mode)
	}
}

// 回归测试：switchChannel 跨频段切换必须先调用 connmanctl tethering_mode <5|2.4>，
// 再设定对应频段信道，确保运行中的 connmand 内存与持久化状态同步切换。
func TestSwitchChannelInvokesTetheringMode(t *testing.T) {
	var mu sync.Mutex
	var cmds []string
	svc := &wifiRadarService{
		sleep:         func(time.Duration) {},
		softapIniPath: filepath.Join(t.TempDir(), "softap.ini"),
		settingsPath:  filepath.Join(t.TempDir(), "missing_settings"),
		runCmd: func(name string, args ...string) (string, error) {
			mu.Lock()
			cmds = append(cmds, fmt.Sprintf("%s %s", name, strings.Join(args, " ")))
			mu.Unlock()
			if name == "/usr/sbin/wpa_cli" {
				return "mode=AP\nwpa_state=COMPLETED\n", nil
			}
			return "", nil
		},
	}

	if err := svc.switchChannel(44, "5G"); err != nil {
		t.Fatalf("switchChannel(44, 5G) 失败: %v", err)
	}

	mu.Lock()
	got5G := append([]string(nil), cmds...)
	cmds = nil
	mu.Unlock()

	if len(got5G) < 2 ||
		got5G[0] != "/usr/bin/connmanctl tethering_mode 5" ||
		got5G[1] != "/usr/bin/connmanctl tethering_5g_channel 44" {
		t.Fatalf("5G 切换命令顺序错误，得到: %v", got5G)
	}

	if err := svc.switchChannel(13, "2.4G"); err != nil {
		t.Fatalf("switchChannel(13, 2.4G) 失败: %v", err)
	}

	mu.Lock()
	got24G := append([]string(nil), cmds...)
	mu.Unlock()

	if len(got24G) < 2 ||
		got24G[0] != "/usr/bin/connmanctl tethering_mode 2.4" ||
		got24G[1] != "/usr/bin/connmanctl tethering_channel 13" {
		t.Fatalf("2.4G 切换命令顺序错误，得到: %v", got24G)
	}
}

// 真机集成验证：仅在设置 SZ50_LIVE_WIFI_TEST=1 时由设备端调用真实 switchChannel 完成 2.4G->5G->2.4G 往返。
func TestLiveSwitchChannelRoundTrip(t *testing.T) {
	if os.Getenv("SZ50_LIVE_WIFI_TEST") != "1" {
		t.Skip("仅在真机设置 SZ50_LIVE_WIFI_TEST=1 时运行实机频段切换往返测试")
	}
	svc := newWifiRadarService()

	waitBand := func(want5G bool) (int, int, string) {
		deadline := time.Now().Add(20 * time.Second)
		for time.Now().Before(deadline) {
			out, err := svc.runCmd("/usr/sbin/wpa_cli", "-i", "wlan0", "status")
			if err == nil && strings.Contains(out, "wpa_state=COMPLETED") && strings.Contains(out, "mode=AP") {
				var freq int
				for _, l := range strings.Split(out, "\n") {
					if strings.HasPrefix(l, "freq=") {
						fmt.Sscanf(strings.TrimPrefix(l, "freq="), "%d", &freq)
					}
				}
				if want5G && freq >= 5000 {
					return freq / 5, freq, "5G"
				}
				if !want5G && freq == 2472 {
					return 13, freq, "2.4G"
				}
			}
			time.Sleep(1 * time.Second)
		}
		return 0, 0, ""
	}

	if err := svc.switchChannel(44, "5G"); err != nil {
		t.Fatalf("实机 switchChannel(44, 5G) 失败: %v", err)
	}
	time.Sleep(50 * time.Millisecond)
	tetherReloadMu.Lock()
	tetherReloadMu.Unlock()
	_, freq5, mode5 := waitBand(true)
	if mode5 != "5G" || freq5 < 5000 {
		t.Fatalf("切到 5G 后未达到 5G 频段: freq=%d mode=%s", freq5, mode5)
	}
	gotCh5, _, gotMode5, _, _ := svc.getCurrentWifi()
	if gotMode5 != "5G" || gotCh5 <= 14 {
		t.Fatalf("5G 模式下 getCurrentWifi() 应回报 5G 信道，实际 ch=%d mode=%s", gotCh5, gotMode5)
	}
	t.Logf("实机 5G 生效: freq=%d mode=%s getCurrentWifi=(ch=%d, mode=%s)", freq5, mode5, gotCh5, gotMode5)

	if err := svc.switchChannel(13, "2.4G"); err != nil {
		t.Fatalf("实机 switchChannel(13, 2.4G) 失败: %v", err)
	}
	time.Sleep(50 * time.Millisecond)
	tetherReloadMu.Lock()
	tetherReloadMu.Unlock()
	_, freq24, mode24 := waitBand(false)
	if mode24 != "2.4G" || freq24 != 2472 {
		t.Fatalf("切回 2.4G 后未恢复 2472MHz: freq=%d mode=%s", freq24, mode24)
	}
	gotCh24, _, gotMode24, _, _ := svc.getCurrentWifi()
	softapCh := svc.readSoftapChannel()
	if gotMode24 != "2.4G" || (gotCh24 != 13 && !(softapCh >= 1 && softapCh <= 14 && gotCh24 == softapCh)) {
		t.Fatalf("2.4G ch13 模式下 getCurrentWifi() 应回报 ch=13 或驱动 hook softap.ini ch=%d (mode=2.4G)，实际 ch=%d mode=%s", softapCh, gotCh24, gotMode24)
	}
	t.Logf("实机 2.4G 恢复: freq=%d mode=%s softapCh=%d getCurrentWifi=(ch=%d, mode=%s)", freq24, mode24, softapCh, gotCh24, gotMode24)
}

// 回归测试：当根分区只读导致 softap.ini 滞留旧值 channel=6 且 dmesg 无钩子时，
// getCurrentWifi 不得把 2.4G ch13 或 5G ch36 错报为 channel=6 / 2.4G。
func TestGetCurrentWifiIgnoresStaleReadonlySoftapIni(t *testing.T) {
	dir := t.TempDir()
	softapPath := filepath.Join(dir, "softap.ini")
	if err := writeSoftapIni(softapPath, 6); err != nil {
		t.Fatal(err)
	}
	settingsPath := filepath.Join(dir, "settings")
	if err := os.WriteFile(settingsPath, []byte("[WiFi]\nEnable=true\nTethering=true\nTethering.Mode=2.4G\nTethering.Channel=13\nTethering.5gChannel=0\n"), 0600); err != nil {
		t.Fatal(err)
	}

	curFreq := "2472"
	svc := &wifiRadarService{
		sleep:         func(time.Duration) {},
		softapIniPath: softapPath,
		settingsPath:  settingsPath,
		runCmd: func(name string, args ...string) (string, error) {
			if name == "/bin/dmesg" {
				return "", nil
			}
			return "freq=" + curFreq + "\nssid=SZ-Test\nmode=AP\nwpa_state=COMPLETED\n", nil
		},
	}

	ch, freq, mode, _, _ := svc.getCurrentWifi()
	if ch != 13 || freq != 2472 || mode != "2.4G" {
		t.Fatalf("2.4G ch13 时应忽略过期的 softap.ini=6，得到 ch=%d freq=%d mode=%s", ch, freq, mode)
	}

	// 模拟已切到 5G (5180)，settings 尚未同步或刚设为 5gChannel=36，而 softap.ini 仍滞留 6
	curFreq = "5180"
	ch, freq, mode, _, _ = svc.getCurrentWifi()
	if ch != 36 || freq != 5180 || mode != "5G" {
		t.Fatalf("5G freq=5180 时绝不可被 softap.ini=6 拉回 2.4G，得到 ch=%d freq=%d mode=%s", ch, freq, mode)
	}
}
