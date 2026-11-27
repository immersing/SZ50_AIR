//go:build linux

package main

import (
	"log"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

// listenNetlinkEvents 在 Linux 下通过原生 AF_NETLINK 监听网卡插拔与状态改变
func (m *BridgeManager) listenNetlinkEvents() {
	// 创建 Netlink 套接字
	fd, err := syscall.Socket(syscall.AF_NETLINK, syscall.SOCK_RAW, syscall.NETLINK_ROUTE)
	if err != nil {
		log.Printf("[NetlinkBridge] Failed to create netlink socket: %v", err)
		return
	}
	defer syscall.Close(fd)

	// 绑定 RTMGRP_LINK (0x1) 链路事件组
	sa := &syscall.SockaddrNetlink{
		Family: syscall.AF_NETLINK,
		Groups: 0x1, // RTMGRP_LINK
	}
	if err := syscall.Bind(fd, sa); err != nil {
		log.Printf("[NetlinkBridge] Failed to bind netlink socket: %v", err)
		return
	}

	log.Printf("[NetlinkBridge] Netlink link event listener active (zero-overhead kernel push)")

	buf := make([]byte, 4096)
	for {
		nr, _, err := syscall.Recvfrom(fd, buf, 0)
		if err != nil {
			if err == syscall.EINTR {
				continue
			}
			log.Printf("[NetlinkBridge] Netlink recv error: %v", err)
			time.Sleep(1 * time.Second)
			continue
		}
		if nr < syscall.NLMSG_HDRLEN {
			continue
		}

		msgs, err := syscall.ParseNetlinkMessage(buf[:nr])
		if err != nil {
			continue
		}

		shouldReconcile := false
		for _, msg := range msgs {
			// RTM_NEWLINK (16) 或 RTM_DELLINK (17)
			if msg.Header.Type == syscall.RTM_NEWLINK || msg.Header.Type == syscall.RTM_DELLINK {
				if len(msg.Data) >= int(unsafe.Sizeof(syscall.IfInfomsg{})) {
					// 解析属性以提取网卡名字
					attrs, err := syscall.ParseNetlinkRouteAttr(&msg)
					if err == nil {
						for _, attr := range attrs {
							if attr.Attr.Type == syscall.IFLA_IFNAME {
								ifName := strings.TrimRight(string(attr.Value), "\x00")
								for _, monitored := range m.monitoredIfs {
									if ifName == monitored {
										shouldReconcile = true
										break
									}
								}
							}
						}
					}
				}
			}
		}

		if shouldReconcile {
			// 内核事件触发，纳秒级自愈挂回网桥并联动校验 NAT 与透明代理规则
			time.Sleep(100 * time.Millisecond) // 短暂平息网络接口状态
			m.reconcileOnEvent()
		}
	}
}
