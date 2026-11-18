#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 C1/C2 两个 DNS 分流对照配置（临时验证用，端口隔离）。"""
import json, re, io, copy

src = io.open('admin-auth/proxy_rules.go', encoding='utf-8').read()
m = re.search(r'var chinaCIDRs = \[\]string\{(.*?)\n\}', src, re.S)
cidrs = re.findall(r'"([^"]+)"', m.group(1))
m2 = re.search(r'var chinaDomains = \[\]string\{(.*?)\n\}', src, re.S)
domains = re.findall(r'"([^"]+)"', m2.group(1))
print('chinaCIDRs =', len(cidrs), ' chinaDomains =', len(domains))

PROXY = {
    "protocol": "vless",
    "settings": {"vnext": [{"address": "192.69.94.58", "port": 443,
                            "users": [{"encryption": "none", "flow": "xtls-rprx-vision",
                                       "id": "de04c259-c5ab-48b5-c37b-7ba81cb5b87b"}]}]},
    "streamSettings": {"network": "tcp",
                       "realitySettings": {"publicKey": "HZGPszzvC-uyGbifMlourvNe9Ugt2KSpefTrXjDOASA",
                                           "serverName": "aws.amazon.com", "shortId": "d61eef",
                                           "spiderX": "/NZyUIerYJnJUTZ0"},
                       "security": "reality"},
    "tag": "proxy",
}
DIRECT = {"protocol": "freedom", "settings": {}, "tag": "direct"}
BLOCK = {"protocol": "blackhole", "settings": {}, "tag": "block"}
DNSOUT = {"protocol": "dns", "tag": "dns-out"}

# C1: 223.5.5.5 在前 + expectIPs(CN)，DoH 兜底；用 routing 把 DNS 上游出站钉到 direct/proxy
c1 = {
    "log": {"loglevel": "debug", "access": "/tmp/dnstest_c1.log", "error": "/tmp/dnstest_c1.err"},
    "dns": {"queryStrategy": "UseIP",
            "servers": [{"address": "223.5.5.5", "expectIPs": cidrs},
                        {"address": "https://1.1.1.1/dns-query"}]},
    "inbounds": [{"listen": "0.0.0.0", "port": 15353, "protocol": "dokodemo-door",
                  "settings": {"address": "1.1.1.1", "port": 53, "network": "udp", "timeout": 30},
                  "tag": "dns-test1"}],
    "outbounds": [copy.deepcopy(PROXY), copy.deepcopy(DNSOUT), copy.deepcopy(DIRECT), copy.deepcopy(BLOCK)],
    "routing": {"rules": [
        {"inboundTag": ["dns-test1"], "outboundTag": "dns-out", "type": "field"},
        {"inboundTag": ["DNS"], "ip": ["223.5.5.5/32"], "outboundTag": "direct", "type": "field"},
        {"inboundTag": ["DNS"], "outboundTag": "proxy", "type": "field"},
    ]},
}

# C2: DoH 排第一（兜底=所有域名），国内域名用 domains 提升 223.5.5.5 的优先级
c2 = {
    "log": {"loglevel": "debug", "access": "/tmp/dnstest_c2.log", "error": "/tmp/dnstest_c2.err"},
    "dns": {"queryStrategy": "UseIP",
            "servers": [{"address": "https://1.1.1.1/dns-query"},
                        {"address": "223.5.5.5", "domains": domains}]},
    "inbounds": [{"listen": "0.0.0.0", "port": 15354, "protocol": "dokodemo-door",
                  "settings": {"address": "1.1.1.1", "port": 53, "network": "udp", "timeout": 30},
                  "tag": "dns-test2"}],
    "outbounds": [copy.deepcopy(PROXY), copy.deepcopy(DNSOUT), copy.deepcopy(DIRECT), copy.deepcopy(BLOCK)],
    "routing": {"rules": [
        {"inboundTag": ["dns-test2"], "outboundTag": "dns-out", "type": "field"},
        {"inboundTag": ["DNS"], "ip": ["223.5.5.5/32"], "outboundTag": "direct", "type": "field"},
        {"inboundTag": ["DNS"], "outboundTag": "proxy", "type": "field"},
    ]},
}

for name, cfg in (('dnstest_c1.json', c1), ('dnstest_c2.json', c2)):
    with io.open('.tools/' + name, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    print('written .tools/' + name)
