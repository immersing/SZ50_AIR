//go:build !linux

package main

func (s *snifferService) startPacketCapture() {
	// 非 Linux 平台桩函数
}
