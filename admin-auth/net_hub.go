package main

import (
	"io/ioutil"
	"log"
	"os/exec"
)

// NetHub 负责维护内核 IP 转发与基础 NAT MASQUERADE 规则
type NetHub struct{}

var netHub = &NetHub{}

// ensureRoutingAndNAT 确保内核 IP 转发与 iptables MASQUERADE 规则就绪
func (h *NetHub) ensureRoutingAndNAT() {
	_ = ioutil.WriteFile("/proc/sys/net/ipv4/ip_forward", []byte("1\n"), 0644)

	// 检查并添加 MASQUERADE 规则
	checkCmd := exec.Command("iptables", "-t", "nat", "-C", "POSTROUTING", "-s", "192.168.0.0/24", "-o", "sipa_eth0", "-j", "MASQUERADE")
	if err := checkCmd.Run(); err != nil {
		addCmd := exec.Command("iptables", "-t", "nat", "-A", "POSTROUTING", "-s", "192.168.0.0/24", "-o", "sipa_eth0", "-j", "MASQUERADE")
		_ = addCmd.Run()
		log.Printf("[NetHub] Added NAT MASQUERADE rule for 192.168.0.0/24 -> sipa_eth0")
	}
}

// start 启动 NetHub 网络基础服务
func (h *NetHub) start() {
	h.ensureRoutingAndNAT()
}
