package main

import (
	"log"
	"os"
	"strings"
	"time"
)

// NetHub 负责维护内核 IP 转发与基础 NAT MASQUERADE 规则
type NetHub struct{}

var netHub = &NetHub{}

// ensureRoutingAndNAT 确保内核 IP 转发与 iptables MASQUERADE 规则就绪（避免与 connman-POSTROUTING 重复叠加）
func (h *NetHub) ensureRoutingAndNAT() {
	_ = os.WriteFile("/proc/sys/net/ipv4/ip_forward", []byte("1\n"), 0644)

	hasMain := false
	hasConnman := false
	if out, err := runCmdTimeout(6*time.Second, "iptables", "-w", "5", "-t", "nat", "-S"); err == nil {
		for _, line := range strings.Split(string(out), "\n") {
			t := strings.TrimSpace(line)
			if t == "-A POSTROUTING -s 192.168.0.0/24 -o sipa_eth0 -j MASQUERADE" {
				hasMain = true
			} else if t == "-A connman-POSTROUTING -s 192.168.0.0/24 -o sipa_eth0 -j MASQUERADE" {
				hasConnman = true
			}
		}
	}
	if hasConnman {
		if hasMain {
			_, _ = runCmdTimeout(6*time.Second, "iptables", "-w", "5", "-t", "nat", "-D", "POSTROUTING", "-s", "192.168.0.0/24", "-o", "sipa_eth0", "-j", "MASQUERADE")
			log.Printf("[NetHub] Removed duplicate main POSTROUTING MASQUERADE (connman-POSTROUTING already active)")
		}
		return
	}
	if hasMain {
		return
	}
	if _, err := runCmdTimeout(6*time.Second, "iptables", "-w", "5", "-t", "nat", "-A", "POSTROUTING", "-s", "192.168.0.0/24", "-o", "sipa_eth0", "-j", "MASQUERADE"); err == nil {
		log.Printf("[NetHub] Added NAT MASQUERADE rule for 192.168.0.0/24 -> sipa_eth0")
	}
}

// start 启动 NetHub 网络基础服务
func (h *NetHub) start() {
	h.ensureRoutingAndNAT()
}
