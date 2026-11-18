#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 admin-auth/proxy_rules.go 提取 chinaCIDRs，生成 DNS 分流测试配置。"""
import json, re, io

src = io.open('admin-auth/proxy_rules.go', encoding='utf-8').read()
m = re.search(r'var chinaCIDRs = \[\]string\{(.*?)\n\}', src, re.S)
assert m, 'chinaCIDRs not found'
cidrs = re.findall(r'"([^"]+)"', m.group(1))
print('chinaCIDRs count =', len(cidrs))

cfg = {
    "log": {"loglevel": "debug", "access": "/tmp/dnstest.log", "error": "/tmp/dnstest.err"},
    "dns": {
        "nonIPQuery": "skip",
        "queryStrategy": "UseIP",
        "servers": [
            {"address": "223.5.5.5", "expectIPs": cidrs, "proxyTag": "direct"},
            {"address": "https://1.1.1.1/dns-query", "proxyTag": "proxy"}
        ]
    },
    "inbounds": [
        {"listen": "0.0.0.0", "port": 15353, "protocol": "dokodemo-door",
         "settings": {"address": "1.1.1.1", "port": 53, "network": "udp", "timeout": 30},
         "tag": "dns-test"}
    ],
    "outbounds": [
        {"protocol": "vless",
         "settings": {"vnext": [{"address": "192.69.94.58", "port": 443,
                                  "users": [{"encryption": "none", "flow": "xtls-rprx-vision",
                                             "id": "de04c259-c5ab-48b5-c37b-7ba81cb5b87b"}]}]},
         "streamSettings": {"network": "tcp",
                            "realitySettings": {"publicKey": "HZGPszzvC-uyGbifMlourvNe9Ugt2KSpefTrXjDOASA",
                                                "serverName": "aws.amazon.com", "shortId": "d61eef",
                                                "spiderX": "/NZyUIerYJnJUTZ0"},
                            "security": "reality"},
         "tag": "proxy"},
        {"protocol": "dns", "tag": "dns-out"},
        {"protocol": "freedom", "settings": {}, "tag": "direct"},
        {"protocol": "blackhole", "settings": {}, "tag": "block"}
    ],
    "routing": {"rules": [
        {"inboundTag": ["dns-test"], "outboundTag": "dns-out", "type": "field"}
    ]}
}

with io.open('.tools/dnstest_v2.json', 'w', encoding='utf-8') as f:
    json.dump(cfg, f, ensure_ascii=False, indent=2)
print('written .tools/dnstest_v2.json')
