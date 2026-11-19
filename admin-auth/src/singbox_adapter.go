package main

import (
	"encoding/json"
	"fmt"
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
		if q.Get("security") == "tls" || q.Get("security") == "reality" {
			tlsMap := map[string]interface{}{"enabled": true}
			if sni := q.Get("sni"); sni != "" {
				tlsMap["server_name"] = sni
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
				{"tag": "dns-remote", "address": "1.1.1.1", "detour": "proxy"},
				{"tag": "dns-direct", "address": "223.5.5.5", "detour": "direct"},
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
				"type":        "direct",
				"tag":         "dns-in",
				"listen":      "127.0.0.1",
				"listen_port": proxyDNSPort, // 1054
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
				{"inbound": []string{"dns-in"}, "outbound": "dns-out"},
				{"port": []int{53}, "outbound": "dns-out"},
				{"protocol": "dns", "outbound": "dns-out"},
				{"ip_is_private": true, "outbound": "direct"},
			},
		},
	}

	// 绕过大陆分流
	if routingMode == "bypass_cn" {
		rules := config["route"].(map[string]interface{})["rules"].([]map[string]interface{})
		rules = append(rules, map[string]interface{}{
			"geoip":    []string{"cn", "private"},
			"outbound": "direct",
		})
		rules = append(rules, map[string]interface{}{
			"geosite":  []string{"cn"},
			"outbound": "direct",
		})
		config["route"].(map[string]interface{})["rules"] = rules
	}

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
