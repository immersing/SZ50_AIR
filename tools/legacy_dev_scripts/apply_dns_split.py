#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 DNS 分流方案落到 proxy.go / proxy_test.go。所有锚点断言唯一命中，失败即中止。"""
import io, os, shutil, sys

ROOT = '.'
BACKUP = '.tools/backups'
os.makedirs(BACKUP, exist_ok=True)


def read(p):
    with io.open(p, 'r', encoding='utf-8', newline='') as f:
        return f.read()


def write(p, s):
    with io.open(p, 'w', encoding='utf-8', newline='') as f:
        f.write(s)


def sub(s, old, new, label):
    n = s.count(old)
    if n != 1:
        print('!! ABORT %s: anchor count = %d (expect 1)' % (label, n))
        sys.exit(1)
    print('   ok  %s' % label)
    return s.replace(old, new, 1)


go = ROOT + '/admin-auth/proxy.go'
test = ROOT + '/admin-auth/proxy_test.go'
for f in (go, test):
    shutil.copy(f, os.path.join(BACKUP, os.path.basename(f) + '.predns'))

src = read(go)

# --- 1) 常量：新增两个 DNS 上游 ---
src = sub(src,
    '\tproxyDNSPort   = 1054  // DNS 劫持目标：国内中立 DNS 223.5.5.5 直连解析\n'
    '\tproxySOCKSPort = 10808 // 仅设备本机可用的 SOCKS 入口\n)',
    '\tproxyDNSPort   = 1054  // DNS 劫持目标：内置 DNS 模块入口\n'
    '\tproxySOCKSPort = 10808 // 仅设备本机可用的 SOCKS 入口\n'
    '\t// DNS 上游：命中 chinaDomains 的域名走直连的中立解析器，其余走隧道内的境外解析器。\n'
    '\t// skipFallback 保证境外域名不会被送给国内解析器（不泄露查询域名）。\n'
    '\tproxyDNSCNUpstream   = "223.5.5.5"\n'
    '\tproxyDNSIntlUpstream = "1.1.1.1"\n)',
    'const block')

# --- 2) routing：dns-in 交给 dns-out，并指定两台上游解析器的出站 ---
src = sub(src,
    '\trules := []map[string]interface{}{\n'
    '\t\t{\n'
    '\t\t\t"type":        "field",\n'
    '\t\t\t"inboundTag":  []string{"dns-in"},\n'
    '\t\t\t"outboundTag": "direct",\n'
    '\t\t},\n'
    '\t\t{\n'
    '\t\t\t"type":        "field",\n'
    '\t\t\t"ip":          privateCIDRs,\n'
    '\t\t\t"outboundTag": "direct",\n'
    '\t\t},\n'
    '\t}',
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
    'routing rules head')

# --- 3) dns-in 入站：注释更新 + 兜底目标改为境外解析器（非 A/AAAA 查询按此转发） ---
src = sub(src,
    '\t\t\t// DNS 统一上游：国内中立 DNS，由设备本地直连解析（两种分流模式共用）。\n'
    '\t\t\t// 不经代理隧道的原因（实测）：本节点的 VLESS + xtls-rprx-vision 不承载 UDP 转发，\n'
    '\t\t\t// 经隧道的 DNS 解析 100% 超时；且国内域名交给远端解析会被指到海外 CDN 节点。\n'
    '\t\t\t{\n'
    '\t\t\t\t"tag":      "dns-in",\n'
    '\t\t\t\t"port":     proxyDNSPort,\n'
    '\t\t\t\t"protocol": "dokodemo-door",\n'
    '\t\t\t\t"settings": map[string]interface{}{\n'
    '\t\t\t\t\t"network": "tcp,udp",\n'
    '\t\t\t\t\t"address": "223.5.5.5",\n'
    '\t\t\t\t\t"port":    53,\n'
    '\t\t\t\t},\n'
    '\t\t\t},',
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
    'dns-in inbound')

# --- 4) 新增 dns 配置块 ---
src = sub(src,
    '\treturn map[string]interface{}{\n'
    '\t\t"log": map[string]interface{}{\n'
    '\t\t\t"loglevel": "warning",\n'
    '\t\t},\n'
    '\t\t"inbounds": []map[string]interface{}{',
    '\treturn map[string]interface{}{\n'
    '\t\t"log": map[string]interface{}{\n'
    '\t\t\t"loglevel": "warning",\n'
    '\t\t},\n'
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
    '\t\t},\n'
    '\t\t"inbounds": []map[string]interface{}{',
    'dns config block')

# --- 5) 新增 dns 出站 ---
src = sub(src,
    '\t\t"outbounds": []map[string]interface{}{\n'
    '\t\t\toutbound.Config,\n'
    '\t\t\t{\n'
    '\t\t\t\t"tag":      "direct",\n'
    '\t\t\t\t"protocol": "freedom",',
    '\t\t"outbounds": []map[string]interface{}{\n'
    '\t\t\toutbound.Config,\n'
    '\t\t\t{\n'
    '\t\t\t\t"tag":      "dns-out",\n'
    '\t\t\t\t"protocol": "dns",\n'
    '\t\t\t\t"settings": map[string]interface{}{\n'
    '\t\t\t\t\t"nonIPQuery": "skip",\n'
    '\t\t\t\t},\n'
    '\t\t\t},\n'
    '\t\t\t{\n'
    '\t\t\t\t"tag":      "direct",\n'
    '\t\t\t\t"protocol": "freedom",',
    'dns-out outbound')

write(go, src)
print('proxy.go written')

# ================= proxy_test.go =================
t = read(test)

t = sub(t,
    '\t// DNS 上游必须是本地直连的中立解析器（经隧道的 UDP 转发在本节点不可用）',
    '\t// DNS 走内置 DNS 模块：国内域名本地直连解析，其余经隧道到境外解析器',
    'test comment')

t = sub(t,
    '\t// bypass_cn: dns-in→direct, private CIDR, china domains, china CIDRs, catch-all\n'
    '\tif len(rules) < 5 {\n'
    '\t\tt.Errorf("expected at least 5 routing rules in bypass_cn mode, got %d", len(rules))\n'
    '\t}\n'
    '\t// DNS 入口必须走 direct（本地直连上游）\n'
    '\tdnsDirect := false\n'
    '\tfor _, r := range rules {\n'
    '\t\tif tags, ok := r["inboundTag"].([]string); ok && len(tags) == 1 && tags[0] == "dns-in" {\n'
    '\t\t\tif r["outboundTag"] == "direct" {\n'
    '\t\t\t\tdnsDirect = true\n'
    '\t\t\t}\n'
    '\t\t}\n'
    '\t}\n'
    '\tif !dnsDirect {\n'
    '\t\tt.Errorf("expected dns-in inbound to route to direct outbound")\n'
    '\t}',
    '\t// bypass_cn: dns-in→dns-out, cn/intl upstream, private CIDR, china domains, china CIDRs, catch-all\n'
    '\tif len(rules) < 7 {\n'
    '\t\tt.Errorf("expected at least 7 routing rules in bypass_cn mode, got %d", len(rules))\n'
    '\t}\n'
    '\t// DNS 入口必须交给内置 DNS 模块\n'
    '\tdnsToModule := false\n'
    '\tfor _, r := range rules {\n'
    '\t\tif tags, ok := r["inboundTag"].([]string); ok && len(tags) == 1 && tags[0] == "dns-in" {\n'
    '\t\t\tif r["outboundTag"] == "dns-out" {\n'
    '\t\t\t\tdnsToModule = true\n'
    '\t\t\t}\n'
    '\t\t}\n'
    '\t}\n'
    '\tif !dnsToModule {\n'
    '\t\tt.Errorf("expected dns-in inbound to route to dns-out")\n'
    '\t}\n'
    '\t// 内置 DNS 模块的上游查询：国内解析器直连、境外解析器走隧道\n'
    '\tcnDirect, intlProxy := false, false\n'
    '\tfor _, r := range rules {\n'
    '\t\tif ips, ok := r["ip"].([]string); ok && len(ips) == 1 {\n'
    '\t\t\tif ips[0] == proxyDNSCNUpstream+"/32" && r["outboundTag"] == "direct" {\n'
    '\t\t\t\tcnDirect = true\n'
    '\t\t\t}\n'
    '\t\t\tif ips[0] == proxyDNSIntlUpstream+"/32" && r["outboundTag"] == "proxy" {\n'
    '\t\t\t\tintlProxy = true\n'
    '\t\t\t}\n'
    '\t\t}\n'
    '\t}\n'
    '\tif !cnDirect || !intlProxy {\n'
    '\t\tt.Errorf("expected DNS upstream routing (cn→direct, intl→proxy), got cn=%v intl=%v", cnDirect, intlProxy)\n'
    '\t}\n'
    '\t// dns 配置块与 dns 出站必须存在\n'
    '\tdnsCfg, ok := cfg["dns"].(map[string]interface{})\n'
    '\tif !ok {\n'
    '\t\tt.Fatalf("expected dns config block")\n'
    '\t}\n'
    '\tsrvList, ok := dnsCfg["servers"].([]map[string]interface{})\n'
    '\tif !ok || len(srvList) != 2 {\n'
    '\t\tt.Fatalf("expected 2 dns servers, got %v", dnsCfg["servers"])\n'
    '\t}\n'
    '\tif srvList[0]["address"] != proxyDNSCNUpstream || srvList[0]["skipFallback"] != true {\n'
    '\t\tt.Errorf("expected first dns server %s with skipFallback, got %v", proxyDNSCNUpstream, srvList[0])\n'
    '\t}\n'
    '\tif srvList[1]["address"] != proxyDNSIntlUpstream {\n'
    '\t\tt.Errorf("expected second dns server %s, got %v", proxyDNSIntlUpstream, srvList[1])\n'
    '\t}\n'
    '\tdnsOutbound := false\n'
    '\tfor _, ob := range cfg["outbounds"].([]map[string]interface{}) {\n'
    '\t\tif ob["tag"] == "dns-out" && ob["protocol"] == "dns" {\n'
    '\t\t\tdnsOutbound = true\n'
    '\t\t}\n'
    '\t}\n'
    '\tif !dnsOutbound {\n'
    '\t\tt.Errorf("expected a dns-out outbound with protocol dns")\n'
    '\t}',
    'test assertions')

write(test, t)
print('proxy_test.go written')
