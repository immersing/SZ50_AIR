#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""新增「DNS 经隧道解析」开关：后端 state/helper/配置分支/API + 单测 + 前端开关行与绑定 + 版本号。"""
import io, os, shutil, sys

os.makedirs('.tools/backups', exist_ok=True)


def load(p):
    with io.open(p, 'r', encoding='utf-8', newline='') as f:
        s = f.read()
    nl = '\r\n' if '\r\n' in s[:200000] else '\n'
    return s, nl


def save(p, s, nl):
    with io.open(p, 'w', encoding='utf-8', newline='') as f:
        f.write(s)


def sub(s, nl, old, new, label, required=True):
    o = old.replace('\n', nl)
    n = new.replace('\n', nl)
    c = s.count(o)
    if c != 1:
        if required:
            print('!! ABORT %s: anchor count = %d (expect 1)' % (label, c))
            sys.exit(1)
        print('   --  skip %s (anchor count = %d)' % (label, c))
        return s
    print('   ok  %s' % label)
    return s.replace(o, n, 1)


# ==================== 1) admin-auth/proxy.go ====================
P = 'admin-auth/proxy.go'
shutil.copy(P, '.tools/backups/proxy.go.prednstunnel')
s, nl = load(P)

# 1.1 state 字段
s = sub(s, nl,
    '\tUDPStrict    *bool `json:"udp_strict,omitempty"`     // 超级严格模式：拒止下游全部 UDP（含 WebRTC/游戏/QUIC）',
    '\tUDPStrict    *bool `json:"udp_strict,omitempty"`     // 超级严格模式：拒止下游全部 UDP（含 WebRTC/游戏/QUIC）\n'
    '\tDnsTunnel    *bool `json:"dns_tunnel,omitempty"`     // 境外域名解析是否经隧道（缺省 = 经隧道；国内域名始终本地直连解析）',
    'state 字段')

# 1.2 回显结构字段
s = sub(s, nl,
    '\tUDPStrict     bool        `json:"udp_strict"`',
    '\tUDPStrict     bool        `json:"udp_strict"`\n'
    '\tDnsTunnel     bool        `json:"dns_tunnel"`',
    'status 字段')

# 1.3 helper（插在 ipv6UDPBlocked 注释之前）
s = sub(s, nl,
    '// ipv6UDPBlocked 报告 IPv6 拒止链是否连同 UDP 一起拒止；字段缺省视为开启（保持既有行为）。',
    '// dnsTunnelEnabled 报告境外域名的 DNS 解析是否经代理隧道。\n'
    '// 字段缺省视为开启（保持既有行为）；国内域名始终由本地解析器直连解析。\n'
    'func (m *proxyManager) dnsTunnelEnabled() bool {\n'
    '\tif m.state.DnsTunnel == nil {\n'
    '\t\treturn true\n'
    '\t}\n'
    '\treturn *m.state.DnsTunnel\n'
    '}\n'
    '\n'
    '// ipv6UDPBlocked 报告 IPv6 拒止链是否连同 UDP 一起拒止；字段缺省视为开启（保持既有行为）。',
    'helper')

# 1.4 buildXrayConfig 签名 + DNS 上游走向 + rules 首部
s = sub(s, nl,
    'func buildXrayConfig(outbound *ParsedOutbound, routingMode string, bypassList []string) map[string]interface{} {\n'
    '\tif routingMode == "" {\n'
    '\t\troutingMode = "bypass_cn"\n'
    '\t}\n'
    '\n'
    '\t// Base routing rules\n'
    '\trules := []map[string]interface{}{\n'
    '\t\t// 下游 DNS 查询交给内置 DNS 模块，由它按域名分流上游解析器\n'
    '\t\t{\n'
    '\t\t\t"type":        "field",\n'
    '\t\t\t"inboundTag":  []string{"dns-in"},\n'
    '\t\t\t"outboundTag": "dns-out",\n'
    '\t\t},\n'
    '\t\t// 内置 DNS 模块自身发出的上游查询：国内解析器直连、境外解析器走隧道\n'
    '\t\t{\n'
    '\t\t\t"type":        "field",\n'
    '\t\t\t"ip":          []string{proxyDNSCNUpstream + "/32"},\n'
    '\t\t\t"outboundTag": "direct",\n'
    '\t\t},\n'
    '\t\t{\n'
    '\t\t\t"type":        "field",\n'
    '\t\t\t"ip":          []string{proxyDNSIntlUpstream + "/32"},\n'
    '\t\t\t"outboundTag": "proxy",\n'
    '\t\t},\n'
    '\t\t{\n'
    '\t\t\t"type":        "field",\n'
    '\t\t\t"ip":          privateCIDRs,\n'
    '\t\t\t"outboundTag": "direct",\n'
    '\t\t},\n'
    '\t}',
    'func buildXrayConfig(outbound *ParsedOutbound, routingMode string, bypassList []string, dnsTunnel bool) map[string]interface{} {\n'
    '\tif routingMode == "" {\n'
    '\t\troutingMode = "bypass_cn"\n'
    '\t}\n'
    '\n'
    '\t// DNS 上游走向：开隧道时引入境外解析器（境外域名经隧道解析），关隧道时只留国内解析器。\n'
    '\tdnsInUpstream := proxyDNSCNUpstream\n'
    '\tdnsServers := []map[string]interface{}{}\n'
    '\tif dnsTunnel {\n'
    '\t\tdnsInUpstream = proxyDNSIntlUpstream\n'
    '\t\tdnsServers = append(dnsServers,\n'
    '\t\t\tmap[string]interface{}{\n'
    '\t\t\t\t"address":      proxyDNSCNUpstream,\n'
    '\t\t\t\t"domains":      chinaDomains,\n'
    '\t\t\t\t"skipFallback": true,\n'
    '\t\t\t},\n'
    '\t\t\tmap[string]interface{}{\n'
    '\t\t\t\t"address": proxyDNSIntlUpstream,\n'
    '\t\t\t\t"port":    53,\n'
    '\t\t\t},\n'
    '\t\t)\n'
    '\t} else {\n'
    '\t\tdnsServers = append(dnsServers, map[string]interface{}{\n'
    '\t\t\t"address": proxyDNSCNUpstream,\n'
    '\t\t})\n'
    '\t}\n'
    '\n'
    '\t// Base routing rules：下游 DNS 查询一律交给内置 DNS 模块；国内解析器直接出网。\n'
    '\trules := []map[string]interface{}{\n'
    '\t\t{\n'
    '\t\t\t"type":        "field",\n'
    '\t\t\t"inboundTag":  []string{"dns-in"},\n'
    '\t\t\t"outboundTag": "dns-out",\n'
    '\t\t},\n'
    '\t\t{\n'
    '\t\t\t"type":        "field",\n'
    '\t\t\t"ip":          []string{proxyDNSCNUpstream + "/32"},\n'
    '\t\t\t"outboundTag": "direct",\n'
    '\t\t},\n'
    '\t}\n'
    '\tif dnsTunnel {\n'
    '\t\t// 境外解析器走隧道\n'
    '\t\trules = append(rules, map[string]interface{}{\n'
    '\t\t\t"type":        "field",\n'
    '\t\t\t"ip":          []string{proxyDNSIntlUpstream + "/32"},\n'
    '\t\t\t"outboundTag": "proxy",\n'
    '\t\t})\n'
    '\t}\n'
    '\trules = append(rules, map[string]interface{}{\n'
    '\t\t"type":        "field",\n'
    '\t\t"ip":          privateCIDRs,\n'
    '\t\t"outboundTag": "direct",\n'
    '\t})',
    'buildXrayConfig 签名+rules')

# 1.5 dns-in 入站的固定目标
s = sub(s, nl,
    '\t\t\t// DNS 劫持入口：A/AAAA 查询由内置 DNS 模块按域名分流，\n'
    '\t\t\t// 其余查询类型（nonIPQuery=skip）按下面的固定目标转发到境外解析器。\n'
    '\t\t\t{\n'
    '\t\t\t\t"tag":      "dns-in",\n'
    '\t\t\t\t"port":     proxyDNSPort,\n'
    '\t\t\t\t"protocol": "dokodemo-door",\n'
    '\t\t\t\t"settings": map[string]interface{}{\n'
    '\t\t\t\t\t"network": "tcp,udp",\n'
    '\t\t\t\t\t"address": proxyDNSIntlUpstream,\n'
    '\t\t\t\t\t"port":    53,\n'
    '\t\t\t\t},\n'
    '\t\t\t},',
    '\t\t\t// DNS 劫持入口。开隧道时 A/AAAA 查询由内置 DNS 模块按域名分流，其余查询类型\n'
    '\t\t\t// （nonIPQuery=skip）按下面的固定目标转发到境外解析器；关隧道时这里就是统一上游。\n'
    '\t\t\t{\n'
    '\t\t\t\t"tag":      "dns-in",\n'
    '\t\t\t\t"port":     proxyDNSPort,\n'
    '\t\t\t\t"protocol": "dokodemo-door",\n'
    '\t\t\t\t"settings": map[string]interface{}{\n'
    '\t\t\t\t\t"network": "tcp,udp",\n'
    '\t\t\t\t\t"address": dnsInUpstream,\n'
    '\t\t\t\t\t"port":    53,\n'
    '\t\t\t\t},\n'
    '\t\t\t},',
    'dns-in 目标')

# 1.6 dns 块的 servers 改为变量
s = sub(s, nl,
    '\t\t// 内置 DNS 模块：按域名选择上游解析器。\n'
    '\t\t// 第一台只服务命中 chinaDomains 的域名（skipFallback 使其不进入兜底列表，\n'
    '\t\t// 于是境外域名根本不会发给国内解析器）；其余域名全部走第二台，经隧道解析。\n'
    '\t\t"dns": map[string]interface{}{\n'
    '\t\t\t"queryStrategy": "UseIP",\n'
    '\t\t\t"servers": []map[string]interface{}{\n'
    '\t\t\t\t{\n'
    '\t\t\t\t\t"address":      proxyDNSCNUpstream,\n'
    '\t\t\t\t\t"domains":      chinaDomains,\n'
    '\t\t\t\t\t"skipFallback": true,\n'
    '\t\t\t\t},\n'
    '\t\t\t\t{\n'
    '\t\t\t\t\t"address": proxyDNSIntlUpstream,\n'
    '\t\t\t\t\t"port":    53,\n'
    '\t\t\t\t},\n'
    '\t\t\t},\n'
    '\t\t},',
    '\t\t// 内置 DNS 模块：按域名选择上游解析器。\n'
    '\t\t// 开隧道时第一台只服务命中 chinaDomains 的域名（skipFallback 使其不进入兜底列表，\n'
    '\t\t// 于是境外域名根本不会发给国内解析器），其余域名走第二台经隧道解析；\n'
    '\t\t// 关隧道时只有第一台且不带域名限制 —— 所有域名都由国内解析器本地直连解析。\n'
    '\t\t"dns": map[string]interface{}{\n'
    '\t\t\t"queryStrategy": "UseIP",\n'
    '\t\t\t"servers":       dnsServers,\n'
    '\t\t},',
    'dns 块 servers')

# 1.7 applyLocked 调用
s = sub(s, nl,
    '\tcfg := buildXrayConfig(outbound, m.state.RoutingMode, bypassListForConfig)',
    '\tcfg := buildXrayConfig(outbound, m.state.RoutingMode, bypassListForConfig, m.dnsTunnelEnabled())',
    'applyLocked 调用')

# 1.8 GET 回显赋值
s = sub(s, nl,
    '\t\t\tUDPStrict:     m.udpStrictEnabled(),',
    '\t\t\tUDPStrict:     m.udpStrictEnabled(),\n'
    '\t\t\tDnsTunnel:     m.dnsTunnelEnabled(),',
    'GET 回显赋值')

# 1.9 /udp 请求字段 + 校验 + 写入 + 回显
s = sub(s, nl,
    '\t\tvar req struct {\n'
    '\t\t\tQuicBlock    *bool           `json:"quic_block"`\n'
    '\t\t\tIPv6Reject   json.RawMessage `json:"ipv6_reject"` // 布尔值 = 显式设置；null = 清除显式设置，回到默认（拒止）\n'
    '\t\t\tIPv6UDPBlock *bool           `json:"ipv6_udp_block"`\n'
    '\t\t\tUDPStrict    *bool           `json:"udp_strict"`\n'
    '\t\t}',
    '\t\tvar req struct {\n'
    '\t\t\tQuicBlock    *bool           `json:"quic_block"`\n'
    '\t\t\tIPv6Reject   json.RawMessage `json:"ipv6_reject"` // 布尔值 = 显式设置；null = 清除显式设置，回到默认（拒止）\n'
    '\t\t\tIPv6UDPBlock *bool           `json:"ipv6_udp_block"`\n'
    '\t\t\tUDPStrict    *bool           `json:"udp_strict"`\n'
    '\t\t\tDnsTunnel    *bool           `json:"dns_tunnel"`\n'
    '\t\t}',
    '/udp 请求字段')

s = sub(s, nl,
    '\t\tif req.QuicBlock == nil && len(req.IPv6Reject) == 0 && req.IPv6UDPBlock == nil && req.UDPStrict == nil {',
    '\t\tif req.QuicBlock == nil && len(req.IPv6Reject) == 0 && req.IPv6UDPBlock == nil && req.UDPStrict == nil && req.DnsTunnel == nil {',
    '/udp 参数校验')

s = sub(s, nl,
    '\t\tif req.UDPStrict != nil {\n'
    '\t\t\tv := *req.UDPStrict\n'
    '\t\t\tm.state.UDPStrict = &v\n'
    '\t\t}',
    '\t\tif req.UDPStrict != nil {\n'
    '\t\t\tv := *req.UDPStrict\n'
    '\t\t\tm.state.UDPStrict = &v\n'
    '\t\t}\n'
    '\t\tif req.DnsTunnel != nil {\n'
    '\t\t\tv := *req.DnsTunnel\n'
    '\t\t\tm.state.DnsTunnel = &v\n'
    '\t\t}',
    '/udp 写入')

s = sub(s, nl,
    '\t\t\t"udp_strict":     m.udpStrictEnabled(),\n'
    '\t\t})',
    '\t\t\t"udp_strict":     m.udpStrictEnabled(),\n'
    '\t\t\t"dns_tunnel":     m.dnsTunnelEnabled(),\n'
    '\t\t})',
    '/udp 回显')

save(P, s, nl)
print('proxy.go done\n')

# ==================== 2) admin-auth/proxy_test.go ====================
P = 'admin-auth/proxy_test.go'
shutil.copy(P, '.tools/backups/proxy_test.go.prednstunnel')
s, nl = load(P)

s = sub(s, nl, '\tcfg := buildXrayConfig(out, "bypass_cn", nil)', '\tcfg := buildXrayConfig(out, "bypass_cn", nil, true)', 'test 调用1')
s = sub(s, nl, '\tcfgGlobal := buildXrayConfig(out, "global", nil)', '\tcfgGlobal := buildXrayConfig(out, "global", nil, true)', 'test 调用2')
s = sub(s, nl, '\tcfgBypassGlobal := buildXrayConfig(out, "global", customList)', '\tcfgBypassGlobal := buildXrayConfig(out, "global", customList, true)', 'test 调用3')

s = sub(s, nl,
    '\tif !dnsOutbound {\n'
    '\t\tt.Errorf("expected a dns-out outbound with protocol dns")\n'
    '\t}',
    '\tif !dnsOutbound {\n'
    '\t\tt.Errorf("expected a dns-out outbound with protocol dns")\n'
    '\t}\n'
    '\n'
    '\t// 关闭 DNS 隧道：只保留国内解析器，且不再下发境外解析器的出站规则\n'
    '\tcfgNoTunnel := buildXrayConfig(out, "bypass_cn", nil, false)\n'
    '\tsrvNoTunnel, ok := cfgNoTunnel["dns"].(map[string]interface{})["servers"].([]map[string]interface{})\n'
    '\tif !ok || len(srvNoTunnel) != 1 || srvNoTunnel[0]["address"] != proxyDNSCNUpstream {\n'
    '\t\tt.Errorf("expected single cn dns server when dns tunnel off, got %v", cfgNoTunnel["dns"])\n'
    '\t}\n'
    '\tif _, hasDomains := srvNoTunnel[0]["domains"]; hasDomains {\n'
    '\t\tt.Errorf("expected no domain restriction when dns tunnel off")\n'
    '\t}\n'
    '\tfor _, r := range cfgNoTunnel["routing"].(map[string]interface{})["rules"].([]map[string]interface{}) {\n'
    '\t\tif ips, ok := r["ip"].([]string); ok && len(ips) == 1 && ips[0] == proxyDNSIntlUpstream+"/32" {\n'
    '\t\t\tt.Errorf("expected no intl dns upstream route when dns tunnel off")\n'
    '\t\t}\n'
    '\t}',
    'test 关闭隧道断言')

save(P, s, nl)
print('proxy_test.go done\n')

# ==================== 3) ui/index.html ====================
P = 'ui/index.html'
shutil.copy(P, '.tools/backups/index.html.prednstunnel')
s, nl = load(P)

row = ('        <div class="udp-policy-row" id="udp-row-dns-tunnel">\n'
       '          <div class="udp-policy-info">\n'
       '            <span class="udp-policy-name">DNS 经隧道解析</span>\n'
       '            <span class="udp-policy-desc">境外域名的解析经代理隧道发出（解析器出口与网站出口一致）；国内域名仍走本地直连解析。关闭后所有域名都由本地直连解析</span>\n'
       '          </div>\n'
       '          <label class="toggle-switch">\n'
       '            <input type="checkbox" id="proxy-dns-tunnel">\n'
       '            <span class="slider"></span>\n'
       '          </label>\n'
       '        </div>\n')

s = sub(s, nl,
    '        <div class="udp-policy-row" id="udp-row-ipv6-reject">',
    row + '        <div class="udp-policy-row" id="udp-row-ipv6-reject">',
    'index 开关行')

s = sub(s, nl,
    '开 <strong>IPv6 拒止</strong> 与 <strong>IPv6 UDP 拒止</strong>，其余关闭',
    '开 <strong>DNS 经隧道解析</strong>、<strong>IPv6 拒止</strong> 与 <strong>IPv6 UDP 拒止</strong>，其余关闭',
    'index tip1')

s = sub(s, nl,
    '<strong>只求国内最快</strong>：四个开关全关；',
    '<strong>只求国内最快</strong>：开关全关（含 DNS 经隧道解析）；',
    'index tip2')

s = sub(s, nl,
    '<strong>最严隐私（防追踪）</strong>：四个开关全开；',
    '<strong>最严隐私（防追踪）</strong>：开关全开；',
    'index tip3')

s = sub(s, nl, '<script src="/air-ui.js?v=2.30"></script>', '<script src="/air-ui.js?v=2.31"></script>', 'index air-ui 版本')

save(P, s, nl)
print('index.html done\n')

# ==================== 4) ui/templates/settings/proxy.html ====================
P = 'ui/templates/settings/proxy.html'
if os.path.exists(P):
    shutil.copy(P, '.tools/backups/proxy.html.prednstunnel')
    s, nl = load(P)
    s = sub(s, nl,
        '        <div class="udp-policy-row" id="udp-row-ipv6-reject">',
        row + '        <div class="udp-policy-row" id="udp-row-ipv6-reject">',
        'template 开关行', required=False)
    s = sub(s, nl,
        '开 <strong>IPv6 拒止</strong> 与 <strong>IPv6 UDP 拒止</strong>，其余关闭',
        '开 <strong>DNS 经隧道解析</strong>、<strong>IPv6 拒止</strong> 与 <strong>IPv6 UDP 拒止</strong>，其余关闭',
        'template tip1', required=False)
    s = sub(s, nl, '<strong>只求国内最快</strong>：四个开关全关；', '<strong>只求国内最快</strong>：开关全关（含 DNS 经隧道解析）；', 'template tip2', required=False)
    s = sub(s, nl, '<strong>最严隐私（防追踪）</strong>：四个开关全开；', '<strong>最严隐私（防追踪）</strong>：开关全开；', 'template tip3', required=False)
    save(P, s, nl)
    print('proxy.html template done\n')

# ==================== 5) ui/air-ui.js 版本号 ====================
P = 'ui/air-ui.js'
shutil.copy(P, '.tools/backups/air-ui.js.prednstunnel')
s, nl = load(P)
s = sub(s, nl, 'proxyweb:"air-proxy.js?v=1.10"', 'proxyweb:"air-proxy.js?v=1.11"', 'air-ui airPageJs 版本')
save(P, s, nl)
print('air-ui.js done\n')

# ==================== 6) ui/air-proxy.js ====================
P = 'ui/air-proxy.js'
shutil.copy(P, '.tools/backups/air-proxy.js.prednstunnel')
s, nl = load(P)

s = sub(s, nl,
    "  const udpStrictEl = document.getElementById('proxy-udp-strict');\n"
    "  const udpStrictRow = document.getElementById('udp-row-udp-strict');",
    "  const udpStrictEl = document.getElementById('proxy-udp-strict');\n"
    "  const udpStrictRow = document.getElementById('udp-row-udp-strict');\n"
    "  const dnsTunnelEl = document.getElementById('proxy-dns-tunnel');",
    'proxy.js 元素')

s = sub(s, nl,
    '    if (udpStrictEl) udpStrictEl.checked = strictLocked;',
    '    if (udpStrictEl) udpStrictEl.checked = strictLocked;\n'
    '    if (dnsTunnelEl) dnsTunnelEl.checked = data.dns_tunnel !== false;',
    'proxy.js 渲染')

s = sub(s, nl,
    '  // 超级严格模式：拒止下游全部 UDP\n'
    '  if (udpStrictEl) {',
    '  // DNS 经隧道解析：境外域名解析是否经代理隧道（与超级严格模式无关，独立开关）\n'
    '  if (dnsTunnelEl) {\n'
    '    dnsTunnelEl.addEventListener(\'change\', function() {\n'
    '      const target = dnsTunnelEl.checked;\n'
    '      updateUDPPolicy({ dns_tunnel: target }, function() { dnsTunnelEl.checked = !target; });\n'
    '    });\n'
    '  }\n'
    '\n'
    '  // 超级严格模式：拒止下游全部 UDP\n'
    '  if (udpStrictEl) {',
    'proxy.js 绑定')

save(P, s, nl)
print('air-proxy.js done')
