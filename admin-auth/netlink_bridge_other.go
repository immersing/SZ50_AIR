//go:build !linux

package main

func (m *BridgeManager) listenNetlinkEvents() {
	// 非 Linux 平台桩函数
}
