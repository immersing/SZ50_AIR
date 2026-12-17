package main

import (
	"fmt"
	"log"
	"os"
	"strings"
	"sync"
	"time"
)

// BridgeManager 负责通过 Linux 原生 Netlink 事件驱动与网桥自愈，彻底替代每 3 秒死循环轮询脚本
type BridgeManager struct {
	mu               sync.Mutex
	monitoredIfs     []string
	bridgeName       string
	stopCh           chan struct{}
	unsupportedUntil map[string]time.Time
}

var bridgeManager = &BridgeManager{
	monitoredIfs:     []string{"wlan0", "usb0", "sipa_usb0"},
	bridgeName:       "tether",
	stopCh:           make(chan struct{}),
	unsupportedUntil: make(map[string]time.Time),
}

// isInterfaceInBridge 检查接口是否已加入 tether 网桥
// 通过读取 /sys/class/net/<bridge>/brif/<iface> 是否存在，零进程 fork 纳秒级检查
func (m *BridgeManager) isInterfaceInBridge(ifname string) bool {
	path := fmt.Sprintf("/sys/class/net/%s/brif/%s", m.bridgeName, ifname)
	_, err := os.Stat(path)
	return err == nil
}

// isInterfaceUp 检查接口是否存在且处于 UP 状态
func (m *BridgeManager) isInterfaceUp(ifname string) bool {
	path := fmt.Sprintf("/sys/class/net/%s/operstate", ifname)
	content, err := os.ReadFile(path)
	if err != nil {
		return false
	}
	state := strings.TrimSpace(string(content))
	return state == "up" || state == "unknown"
}

// addInterfaceToBridge 将接口挂载到 tether 网桥
func (m *BridgeManager) addInterfaceToBridge(ifname string) error {
	m.mu.Lock()
	defer m.mu.Unlock()

	// 再次检查避免重复添加或网桥尚未创建
	if m.isInterfaceInBridge(ifname) {
		return nil
	}
	if _, err := os.Stat("/sys/class/net/" + m.bridgeName + "/bridge"); err != nil {
		return nil
	}
	if until, ok := m.unsupportedUntil[ifname]; ok && time.Now().Before(until) {
		return nil
	}

	log.Printf("[NetlinkBridge] Adding interface %s to bridge %s", ifname, m.bridgeName)
	out, err := runCmdTimeout(5*time.Second, "brctl", "addif", m.bridgeName, ifname)
	if err != nil {
		outStr := string(out)
		if strings.Contains(outStr, "Operation not supported") || strings.Contains(outStr, "does not exist") {
			m.unsupportedUntil[ifname] = time.Now().Add(60 * time.Second)
		}
		return fmt.Errorf("brctl addif error: %v, out: %s", err, outStr)
	}
	delete(m.unsupportedUntil, ifname)
	return nil
}

// reconcileAll 检查并自愈所有监控接口，返回是否实际执行过网桥修复
func (m *BridgeManager) reconcileAll() bool {
	if _, err := os.Stat("/sys/class/net/" + m.bridgeName + "/bridge"); err != nil {
		return false
	}
	healed := false
	now := time.Now()
	for _, ifname := range m.monitoredIfs {
		if ifname == "wlan0" {
			if !tetherReloadMu.TryLock() {
				continue
			}
			tetherReloadMu.Unlock()
		}
		// 检查接口是否存在
		if _, err := os.Stat("/sys/class/net/" + ifname); err == nil {
			if !m.isInterfaceInBridge(ifname) {
				m.mu.Lock()
				backoff := now.Before(m.unsupportedUntil[ifname])
				m.mu.Unlock()
				if backoff {
					continue
				}
				log.Printf("[NetlinkBridge] Interface %s is missing from %s, auto-healing...", ifname, m.bridgeName)
				if err := m.addInterfaceToBridge(ifname); err != nil {
					log.Printf("[NetlinkBridge] Failed to add %s to %s: %v", ifname, m.bridgeName, err)
				} else if m.isInterfaceInBridge(ifname) {
					healed = true
				}
			}
		}
	}
	return healed
}

// reconcileOnEvent 在内核网卡事件（或实际网桥修复）后联动校验 NAT 与透明代理防火墙规则
func (m *BridgeManager) reconcileOnEvent() {
	m.reconcileAll()
	netHub.ensureRoutingAndNAT()
	proxyService.ensureIptablesLinked()
}

// start 启动 Netlink 事件监听器与低频兜底自愈协程 (彻底消灭 3 秒一次高频唤醒)
func (m *BridgeManager) start() {
	go m.listenNetlinkEvents()

	// 兜底低频健康心跳（30 秒一次，相比原先 3 秒轮询降低 90% 唤醒频率）
	go func() {
		ticker := time.NewTicker(30 * time.Second)
		defer ticker.Stop()
		for {
			select {
			case <-m.stopCh:
				return
			case <-ticker.C:
				if m.reconcileAll() {
					netHub.ensureRoutingAndNAT()
					proxyService.ensureIptablesLinked()
				}
			}
		}
	}()
}
