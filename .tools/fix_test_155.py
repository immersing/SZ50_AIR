#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""1.55 段：UDP 全量拒止现在依赖 QUIC 收口，补齐前提与依赖断言。"""
import io, sys

P = 'admin-auth/proxy_test.go'
with io.open(P, 'r', encoding='utf-8', newline='') as f:
    s = f.read()
NL = '\r\n' if '\r\n' in s[:200000] else '\n'

old = (
    '\t// 1.55 UDP 全量拒止缺省关闭，可显式开启\n'
    '\tif mgr.udpStrictEnabled() {\n'
    '\t\tt.Errorf("expected udp_strict default false")\n'
    '\t}\n'
    '\treq = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader([]byte(`{"udp_strict":true}`)))\n'
    '\tw = httptest.NewRecorder()\n'
    '\tmgr.ServeHTTP(w, req)\n'
    '\tif w.Code != 200 {\n'
    '\t\tt.Fatalf("expected 200 on udp_strict update, got %d: %s", w.Code, w.Body.String())\n'
    '\t}\n'
    '\tif !mgr.udpStrictEnabled() {\n'
    '\t\tt.Errorf("expected udp_strict=true after update")\n'
    '\t}\n'
    '\t// 清理联动副作用（strict 会强制打开 quic/v6 并禁用名单）\n'
).replace('\n', NL)

new = (
    '\t// 1.55 UDP 全量拒止缺省关闭，可显式开启；它依赖 QUIC 收口（后者关闭时开不起来）\n'
    '\tif mgr.udpStrictEnabled() {\n'
    '\t\tt.Errorf("expected udp_strict default false")\n'
    '\t}\n'
    '\t// QUIC 收口关闭 → 失去前提，写入后被自动跟随关闭\n'
    '\treq = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader([]byte(`{"udp_strict":true}`)))\n'
    '\tw = httptest.NewRecorder()\n'
    '\tmgr.ServeHTTP(w, req)\n'
    '\tif mgr.udpStrictEnabled() {\n'
    '\t\tt.Errorf("udp_strict must be auto-disabled while quic_block is off")\n'
    '\t}\n'
    '\t// 先开 QUIC 收口再开它 → 生效\n'
    '\tmgr.state.QuicBlock = true\n'
    '\treq = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader([]byte(`{"udp_strict":true}`)))\n'
    '\tw = httptest.NewRecorder()\n'
    '\tmgr.ServeHTTP(w, req)\n'
    '\tif w.Code != 200 {\n'
    '\t\tt.Fatalf("expected 200 on udp_strict update, got %d: %s", w.Code, w.Body.String())\n'
    '\t}\n'
    '\tif !mgr.udpStrictEnabled() {\n'
    '\t\tt.Errorf("expected udp_strict=true after update")\n'
    '\t}\n'
    '\t// 清理副作用\n'
).replace('\n', NL)

c = s.count(old)
if c != 1:
    print('!! ABORT: count=%d' % c)
    sys.exit(1)
s = s.replace(old, new, 1)
with io.open(P, 'w', encoding='utf-8', newline='') as f:
    f.write(s)
print('proxy_test.go 1.55 段已更新')
