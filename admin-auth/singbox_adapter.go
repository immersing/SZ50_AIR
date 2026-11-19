package main

import (
	"encoding/json"
	"fmt"
	"net"
	"net/url"
	"os"
	"strconv"
	"strings"
)

// GenerateSingBoxConfig 为 sing-box 1.8+ 生成运行配置
func GenerateSingBoxConfig(node *ProxyNode, routingMode string, bypassList []string) ([]byte, error) {
	if node == nil {
		return nil, fmt.Errorf("节点为空")
	}

	u, err := url.Parse(node.Link)
	if err != nil {
		return nil, fmt.Errorf("解析节点链接失败: %v", err)
	}

	outbound := make(map[string]interface{})
	outbound["tag"] = "proxy"

	scheme := strings.ToLower(u.Scheme)
	switch scheme {
	case "ss":
		// shadowsocks 链接格式: ss://base64(method:password)@host:port
		outbound["type"] = "shadowsocks"
		outbound["server"] = u.Hostname()
		port, _ := strconv.Atoi(u.Port())
		outbound["server_port"] = port

		if u.User != nil {
			method := u.User.Username()
			pass, _ := u.User.Password()
			outbound["method"] = method
			outbound["password"] = pass
		}

	case "vmess":
		// vmess://base64(json)
		outbound["type"] = "vmess"
		raw := strings.TrimPrefix(node.Link, "vmess://")
		var vmessMeta struct {
			Add  string      `json:"add"`
			Port interface{} `json:"port"`
			ID   string      `json:"id"`
			Aid  interface{} `json:"aid"`
			Net  string      `json:"net"`
			Path string      `json:"path"`
			Host string      `json:"host"`
			TLS  string      `json:"tls"`
			SNI  string      `json:"sni"`
		}
		// 尝试解码
		if d, e := decodeBase64Flexible(raw); e == nil {
			_ = json.Unmarshal(d, &vmessMeta)
		}
		outbound["server"] = vmessMeta.Add
		var port int
		switch p := vmessMeta.Port.(type) {
		case float64:
			port = int(p)
		case string:
			port, _ = strconv.Atoi(p)
		}
		outbound["server_port"] = port
		outbound["uuid"] = vmessMeta.ID
		outbound["alter_id"] = 0
		outbound["security"] = "auto"
		if vmessMeta.TLS == "tls" {
			tlsMap := map[string]interface{}{"enabled": true}
			if vmessMeta.SNI != "" {
				tlsMap["server_name"] = vmessMeta.SNI
			} else if vmessMeta.Host != "" {
				tlsMap["server_name"] = vmessMeta.Host
			}
			outbound["tls"] = tlsMap
		}

	case "vless":
		outbound["type"] = "vless"
		outbound["server"] = u.Hostname()
		port, _ := strconv.Atoi(u.Port())
		outbound["server_port"] = port
		if u.User != nil {
			outbound["uuid"] = u.User.Username()
		}
		q := u.Query()
		if flow := q.Get("flow"); flow != "" {
			outbound["flow"] = flow
		}
		sec := strings.ToLower(q.Get("security"))
		if sec == "tls" || sec == "reality" {
			tlsMap := map[string]interface{}{"enabled": true}
			if sni := q.Get("sni"); sni != "" {
				tlsMap["server_name"] = sni
			} else if sname := q.Get("servername"); sname != "" {
				tlsMap["server_name"] = sname
			}
			if sec == "reality" {
				realityMap := map[string]interface{}{"enabled": true}
				if pbk := q.Get("pbk"); pbk != "" {
					realityMap["public_key"] = pbk
				}
				if sid := q.Get("sid"); sid != "" {
					realityMap["short_id"] = sid
				}
				tlsMap["reality"] = realityMap
				fp := q.Get("fp")
				if fp == "" {
					fp = "chrome"
				}
				tlsMap["utls"] = map[string]interface{}{
					"enabled":     true,
					"fingerprint": fp,
				}
			}
			outbound["tls"] = tlsMap
		}

	case "trojan":
		outbound["type"] = "trojan"
		outbound["server"] = u.Hostname()
		port, _ := strconv.Atoi(u.Port())
		outbound["server_port"] = port
		if u.User != nil {
			outbound["password"] = u.User.Username()
		}
		q := u.Query()
		tlsMap := map[string]interface{}{"enabled": true}
		if sni := q.Get("sni"); sni != "" {
			tlsMap["server_name"] = sni
		}
		outbound["tls"] = tlsMap

	default:
		return nil, fmt.Errorf("sing-box 暂不支持该节点协议: %s", scheme)
	}

	// 组装根配置
	config := map[string]interface{}{
		"log": map[string]interface{}{
			"level":     "warn",
			"timestamp": true,
		},
		"dns": map[string]interface{}{
			"servers": []map[string]interface{}{
				{"tag": "dns-direct", "address": "223.5.5.5", "detour": "direct"},
				{"tag": "dns-remote", "address": "1.1.1.1", "detour": "proxy"},
				{"tag": "dns-block", "address": "rcode://success"},
			},
			"strategy": "prefer_ipv4",
		},
		"inbounds": []map[string]interface{}{
			{
				"type":        "redirect",
				"tag":         "redirect-in",
				"listen":      "::",
				"listen_port": proxyTCPPort, // 12345
			},
			{
				"type":        "mixed",
				"tag":         "mixed-in",
				"listen":      "127.0.0.1",
				"listen_port": proxySOCKSPort, // 10808
			},
			{
				"type":             "direct",
				"tag":              "dns-in",
				"listen":           "127.0.0.1",
				"listen_port":      proxyDNSPort, // 1054
				"override_address": "223.5.5.5",
				"override_port":    53,
			},
		},
		"outbounds": []interface{}{
			outbound,
			map[string]interface{}{"type": "direct", "tag": "direct"},
			map[string]interface{}{"type": "block", "tag": "block"},
			map[string]interface{}{"type": "dns", "tag": "dns-out"},
		},
		"route": map[string]interface{}{
			"auto_detect_interface": true,
			"final":                 "proxy",
			"rules": []map[string]interface{}{
				{"port": []int{proxyTCPPort, proxyDNSPort, proxySOCKSPort}, "outbound": "block"},
				{"inbound": []string{"dns-in"}, "outbound": "dns-out"},
				{"port": []int{53}, "outbound": "dns-out"},
				{"protocol": "dns", "outbound": "dns-out"},
				{"ip_is_private": true, "outbound": "direct"},
			},
		},
	}

	rules := config["route"].(map[string]interface{})["rules"].([]map[string]interface{})

	// 1. 用户自定义白名单（强制直连，不受路由模式限制）
	var customDomains []string
	var customIPs []string
	for _, item := range bypassList {
		item = strings.ToLower(strings.TrimSpace(item))
		if item == "" {
			continue
		}
		if strings.Contains(item, "/") || net.ParseIP(item) != nil {
			customIPs = append(customIPs, item)
		} else {
			item = strings.TrimPrefix(item, "domain:")
			customDomains = append(customDomains, item)
		}
	}
	if len(customDomains) > 0 {
		rules = append(rules, map[string]interface{}{
			"domain_suffix": customDomains,
			"outbound":      "direct",
		})
	}
	if len(customIPs) > 0 {
		rules = append(rules, map[string]interface{}{
			"ip_cidr":  customIPs,
			"outbound": "direct",
		})
	}

	// 2. 绕过大陆模式（直接复用内置内存 chinaDomains 和 chinaCIDRs，0 磁盘开销，0 外部 geoip.db 依赖）
	if routingMode == "bypass_cn" {
		var sbChinaDomains []string
		for _, d := range chinaDomains {
			d = strings.TrimPrefix(d, "domain:")
			sbChinaDomains = append(sbChinaDomains, d)
		}
		if len(sbChinaDomains) > 0 {
			rules = append(rules, map[string]interface{}{
				"domain_suffix": sbChinaDomains,
				"outbound":      "direct",
			})
		}
		if len(chinaCIDRs) > 0 {
			rules = append(rules, map[string]interface{}{
				"ip_cidr":  chinaCIDRs,
				"outbound": "direct",
			})
		}
	}

	config["route"].(map[string]interface{})["rules"] = rules

	return json.MarshalIndent(config, "", "  ")
}

// 检查是否存在 sing-box 二进制
func getActiveProxyBinary() (binPath string, isSingBox bool) {
	singBoxCandidate := "/home/root/admin-auth/sing-box"
	if _, err := os.Stat(singBoxCandidate); err == nil {
		return singBoxCandidate, true
	}
	// 兜底使用 xray
	return "/home/root/admin-auth/xray", false
}
