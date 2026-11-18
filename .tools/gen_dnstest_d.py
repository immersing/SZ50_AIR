#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 D 版 DNS 分流配置：国内解析直连、国外 DoH 经隧道、非 A/AAAA 放行。"""
import json, re, io, copy

src = io.open('admin-auth/proxy_rules.go', encoding='utf-8').read()
cidrs = re.findall(r'"([^"]+)"', re.search(r'var chinaCIDRs = \[\]string\{(.*?)\n\}', src, re.S).group(1))
print('chinaCIDRs =', len(cidrs))

PROXY = {"protocol": "vless",
         "settings": {"vnext": [{"address": "192.69.94.58", "port": 443,
                                 "users": [{"encryption": "none", "flow": "xtls-rprx-vision",
                                            "id": "de04c259-c5ab-48b5-c37b-7ba81cb5b87b"}]}]},
         "streamSettings": {"network": "tcp",
                            "realitySettings": {"publicKey": "HZGPszzvC-uyGbifMlourvNe9Ugt2KSpefTrXjDOASA",
                                                "serverName": "aws.amazon.com", "shortId": "d61eef",
                                                "spiderX": "/NZyUIerYJnJUTZ0"},
                            "security": "reality"},
         "tag": "proxy"}

d = {
    "log": {"loglevel": "debug", "access": "/tmp/dnstest_d.log", "error": "/tmp/dnstest_d.err"},
    "dns": {
        "queryStrategy": "UseIP",
        "servers": [
            {"address": "223.5.5.5", "expectedIPs": cidrs},
            {"address": "https://1.1.1.1/dns-query"}
        ]
    },
    "inbounds": [{"listen": "0.0.0.0", "port": 15353, "protocol": "dokodemo-door",
                  "settings": {"address": "1.1.1.1", "port": 53, "network": "udp", "timeout": 30},
                  "tag": "dns-in"}],
    "outbounds": [
        copy.deepcopy(PROXY),
        {"protocol": "dns", "tag": "dns-out", "settings": {"nonIPQuery": "skip"}},
        {"protocol": "freedom", "settings": {}, "tag": "direct"},
        {"protocol": "blackhole", "settings": {}, "tag": "block"},
    ],
    "routing": {"rules": [
        {"inboundTag": ["dns-in"], "outboundTag": "dns-out", "type": "field"},
        {"ip": ["223.5.5.5/32"], "outboundTag": "direct", "type": "field"},
        {"ip": ["1.1.1.1/32"], "outboundTag": "proxy", "type": "field"},
    ]},
}

with io.open('.tools/dnstest_d.json', 'w', encoding='utf-8') as f:
    json.dump(d, f, ensure_ascii=False, indent=2)
print('written .tools/dnstest_d.json')
