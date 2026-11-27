//go:build linux

package main

import (
	"encoding/hex"
	"fmt"
	"net"
	"strings"
	"syscall"
	"time"
)

func (s *snifferService) startPacketCapture() {
	const ETH_P_ALL = 0x0003
	fd, err := syscall.Socket(syscall.AF_PACKET, syscall.SOCK_RAW, int(htons(ETH_P_ALL)))
	if err != nil {
		return
	}
	defer syscall.Close(fd)

	iface, err := net.InterfaceByName("tether")
	if err == nil {
		ll := syscall.SockaddrLinklayer{
			Protocol: htons(ETH_P_ALL),
			Ifindex:  iface.Index,
		}
		_ = syscall.Bind(fd, &ll)
	}

	// 设置 1 秒接收超时，防止关闭抓包或停机时阻塞在 Recvfrom
	tv := syscall.Timeval{Sec: 1, Usec: 0}
	_ = syscall.SetsockoptTimeval(fd, syscall.SOL_SOCKET, syscall.SO_RCVTIMEO, &tv)

	buf := make([]byte, 2048)
	for {
		select {
		case <-s.stopCh:
			return
		default:
		}

		s.mu.RLock()
		running := s.running
		s.mu.RUnlock()
		if !running {
			time.Sleep(300 * time.Millisecond)
			continue
		}

		n, _, err := syscall.Recvfrom(fd, buf, 0)
		if err != nil || n < 14 {
			time.Sleep(10 * time.Millisecond)
			continue
		}

		data := buf[:n]
		srcMAC := net.HardwareAddr(data[6:12]).String()
		etherType := uint16(data[12])<<8 | uint16(data[13])

		// 截取前 96 字节用于十六进制原始包 Dump 查看 (Wireshark 规范，轻量不占内存)
		capLen := n
		if capLen > 96 {
			capLen = 96
		}
		rawHex := hex.EncodeToString(data[:capLen])

		// 1. IPv4 (EtherType 0x0800)
		if etherType == 0x0800 && n >= 34 {
			ipData := data[14:]
			ihl := int(ipData[0]&0x0F) * 4
			if len(ipData) < ihl+8 {
				continue
			}
			ipProto := ipData[9]
			srcIP := canonicalIP(net.IP(ipData[12:16]).String())
			dstIP := canonicalIP(net.IP(ipData[16:20]).String())
			transData := ipData[ihl:]

			// 优先学习 DNS 应答 (无论源还是目的，只要涉及端口 53 且是 Response 均提取反查映射)
			if ipProto == 17 && len(transData) >= 8 {
				srcPort := int(transData[0])<<8 | int(transData[1])
				dstPort := int(transData[2])<<8 | int(transData[3])
				if (srcPort == 53 || dstPort == 53) && len(transData) > 20 {
					learnDNSResponse(s, transData[8:])
				}
			}

			// 严格仅抓取局域网终端发出的出站请求作为流水记录，过滤路由器自身与外部公网回包
			if !strings.HasPrefix(srcIP, "192.168.0.") || srcIP == "192.168.0.1" {
				continue
			}
			// 彻底排除局域网设备与路由器后台自身 (192.168.0.1) 的内部管理连接
			if dstIP == "192.168.0.1" || isRouterSelfIP(dstIP) {
				continue
			}

			parseTransport(s, srcMAC, srcIP, dstIP, ipProto, transData, rawHex, int64(n))

		// 2. IPv6 (EtherType 0x86DD)
		} else if etherType == 0x86DD && n >= 54 {
			nextHeader := data[20]
			srcIP := canonicalIP(net.IP(data[22:38]).String())
			dstIP := canonicalIP(net.IP(data[38:54]).String())
			transData := data[54:]

			// 优先学习 IPv6 DNS 应答
			if nextHeader == 17 && len(transData) >= 8 {
				srcPort := int(transData[0])<<8 | int(transData[1])
				dstPort := int(transData[2])<<8 | int(transData[3])
				if (srcPort == 53 || dstPort == 53) && len(transData) > 20 {
					learnDNSResponse(s, transData[8:])
				}
			}

			// 排除多播 (ff00::/8)
			if strings.HasPrefix(dstIP, "ff") || strings.HasPrefix(srcIP, "ff") {
				continue
			}
			// 排除路由器自身与无效地址
			if isRouterSelfIP(srcIP) || isRouterSelfIP(dstIP) {
				continue
			}
			// 严格限制：源 IP 必须属于局域网内网终端
			if !isLANClientIP(srcIP) {
				continue
			}

			parseTransport(s, srcMAC, srcIP, dstIP, nextHeader, transData, rawHex, int64(n))
		}
	}
}

// learnDNSResponse 自动提取 DNS 响应中的 A/AAAA 记录并反向建立 IP->域名 映射
func learnDNSResponse(s *snifferService, udpPayload []byte) {
	if len(udpPayload) < 12 {
		return
	}
	// 第 2 字节最高位 (QR): 1 为响应
	if (udpPayload[2] & 0x80) == 0 {
		return
	}
	dom, ips := parseDNSAnswers(udpPayload)
	if dom != "" && len(ips) > 0 {
		s.mu.Lock()
		// 限制映射表上限（2048 条），防止长期抓包在 209MB 内存设备上持续膨胀
		if len(s.ipToDomain) >= 2048 {
			s.ipToDomain = make(map[string]string, 512)
		}
		for _, ip := range ips {
			c := canonicalIP(ip)
			if c != "" {
				s.ipToDomain[c] = dom
			}
		}
		s.mu.Unlock()
	}
}

func parseTransport(s *snifferService, srcMAC, srcIP, dstIP string, ipProto byte, transData []byte, rawHex string, pktSize int64) {
	if ipProto == 17 && len(transData) >= 8 { // UDP
		dstPort := int(transData[2])<<8 | int(transData[3])
		udpPayload := transData[8:]

		if dstPort == 53 && len(udpPayload) > 12 { // DNS Query
			domain, _ := parseDNSQuestion(udpPayload)
			if domain != "" && !strings.HasSuffix(domain, ".local") && !strings.HasSuffix(domain, ".arpa") {
				summary := fmt.Sprintf("DNS Query %s", domain)
				s.addRecordWithDetails(srcMAC, srcIP, dstIP, 53, "DNS", domain, "", "QUERY", rawHex, summary, pktSize)
			}
		} else if dstPort == 443 { // QUIC / HTTP3
			protoName := "QUIC"
			summary := fmt.Sprintf("QUIC/H3 (Payload=%d 字节)", len(udpPayload))
			s.addRecordWithDetails(srcMAC, srcIP, dstIP, 443, protoName, "", "", "ESTABLISHED", rawHex, summary, pktSize)
		} else {
			summary := fmt.Sprintf("UDP -> 目标端口 %d (Payload=%d 字节)", dstPort, len(udpPayload))
			s.addRecordWithDetails(srcMAC, srcIP, dstIP, dstPort, "UDP", "", "", "ACTIVE", rawHex, summary, pktSize)
		}
	} else if ipProto == 6 && len(transData) >= 20 { // TCP
		dstPort := int(transData[2])<<8 | int(transData[3])
		tcpDataOffset := int((transData[12] >> 4) * 4)
		if len(transData) >= tcpDataOffset && tcpDataOffset >= 20 {
			tcpPayload := transData[tcpDataOffset:]
			flags := transData[13]

			// 生成 TCP 标志位摘要
			var flagStrs []string
			if flags&0x02 != 0 {
				flagStrs = append(flagStrs, "SYN")
			}
			if flags&0x10 != 0 {
				flagStrs = append(flagStrs, "ACK")
			}
			if flags&0x08 != 0 {
				flagStrs = append(flagStrs, "PSH")
			}
			if flags&0x01 != 0 {
				flagStrs = append(flagStrs, "FIN")
			}
			if flags&0x04 != 0 {
				flagStrs = append(flagStrs, "RST")
			}
			flagTag := "TCP"
			if len(flagStrs) > 0 {
				flagTag = fmt.Sprintf("TCP [%s]", strings.Join(flagStrs, ","))
			}

			if dstPort == 443 && len(tcpPayload) > 40 {
				sni := parseTLSSNI(tcpPayload)
				if sni != "" {
					summary := fmt.Sprintf("TLS Client Hello (SNI: %s)", sni)
					s.addRecordWithDetails(srcMAC, srcIP, dstIP, 443, "HTTPS", sni, "", "ESTABLISHED", rawHex, summary, pktSize)
					return
				}
			} else if dstPort == 80 && len(tcpPayload) > 10 {
				host, path := parseHTTPHost(tcpPayload)
				if host != "" {
					summary := fmt.Sprintf("HTTP %s %s", host, path)
					s.addRecordWithDetails(srcMAC, srcIP, dstIP, 80, "HTTP", host, path, "ESTABLISHED", rawHex, summary, pktSize)
					return
				}
			}

			// 普通 TCP 数据段 / 握手段 / 长连接数据包
			summary := fmt.Sprintf("%s -> 端口 %d (Payload=%d 字节)", flagTag, dstPort, len(tcpPayload))
			proto := "TCP"
			if dstPort == 443 {
				proto = "HTTPS"
			} else if dstPort == 80 {
				proto = "HTTP"
			}
			state := "ESTABLISHED"
			if flags&0x02 != 0 {
				state = "SYN_SENT"
			}
			s.addRecordWithDetails(srcMAC, srcIP, dstIP, dstPort, proto, "", "", state, rawHex, summary, pktSize)
		}
	}
}

func htons(n uint16) uint16 {
	return (n << 8) | (n >> 8)
}
