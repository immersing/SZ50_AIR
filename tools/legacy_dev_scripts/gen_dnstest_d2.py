#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""D2 版：给 DoH server 显式 expectedIPs 0.0.0.0/0 ::/0，验证海外域名是否被 CN 过滤连带丢弃。"""
import json, re, io

cfg = json.load(io.open('.tools/dnstest_d.json', encoding='utf-8'))
servers = cfg['dns']['servers']
assert servers[1]['address'] == 'https://1.1.1.1/dns-query'
servers[1]['expectedIPs'] = ['0.0.0.0/0', '::/0']
cfg['log'] = {"loglevel": "debug", "access": "/tmp/dnstest_d2.log", "error": "/tmp/dnstest_d2.err"}
with io.open('.tools/dnstest_d2.json', 'w', encoding='utf-8') as f:
    json.dump(cfg, f, ensure_ascii=False, indent=2)
print('written .tools/dnstest_d2.json')
print('servers =', json.dumps(servers, ensure_ascii=False)[:400])
