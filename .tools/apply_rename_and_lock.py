#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""改名（DNS 经隧道解析 → DNS 隧道解析；超级严格模式 → UDP 全量拒止）+ 严格模式强制打开并锁定 DNS 隧道。"""
import io, os, shutil, sys

os.makedirs('.tools/backups', exist_ok=True)


def load(p):
    with io.open(p, 'r', encoding='utf-8', newline='') as f:
        s = f.read()
    return s, ('\r\n' if '\r\n' in s[:200000] else '\n')


def save(p, s):
    with io.open(p, 'w', encoding='utf-8', newline='') as f:
        f.write(s)


def sub(s, nl, old, new, label, required=True):
    o, n = old.replace('\n', nl), new.replace('\n', nl)
    c = s.count(o)
    if c != 1:
        if required:
            print('!! ABORT %s: count=%d' % (label, c))
            sys.exit(1)
        print('   --  skip %s (count=%d)' % (label, c))
        return s
    print('   ok  %s' % label)
    return s.replace(o, n, 1)


def repl(s, old, new, label):
    c = s.count(old)
    if c == 0:
        print('!! ABORT %s: 未找到' % label)
        sys.exit(1)
    print('   ok  %s（%d 处）' % (label, c))
    return s.replace(old, new)


# ==================== 1) proxy.go ====================
P = 'admin-auth/proxy.go'
shutil.copy(P, '.tools/backups/proxy.go.prerename')
s, nl = load(P)

# 1.1 拉齐时把 DNS 隧道一并打开
s = sub(s, nl,
    '\t\t\ton := true\n'
    '\t\t\toff := false\n'
    '\t\t\tm.state.QuicBlock = true\n'
    '\t\t\tm.state.IPv6Reject = &on\n'
    '\t\t\tm.state.IPv6UDPBlock = &on\n'
    '\t\t\tm.state.BypassEnabled = &off',
    '\t\t\ton := true\n'
    '\t\t\toff := false\n'
    '\t\t\tm.state.QuicBlock = true\n'
    '\t\t\tm.state.IPv6Reject = &on\n'
    '\t\t\tm.state.IPv6UDPBlock = &on\n'
    '\t\t\tm.state.DnsTunnel = &on\n'
    '\t\t\tm.state.BypassEnabled = &off',
    'proxy.go 拉齐 dns_tunnel')

# 1.2 锁定期内拒绝关闭 DNS 隧道
s = sub(s, nl,
    '\t\t\tif len(req.IPv6Reject) > 0 {\n'
    '\t\t\t\tvar locked bool\n'
    '\t\t\t\tif string(req.IPv6Reject) == "null" || json.Unmarshal(req.IPv6Reject, &locked) != nil || !locked {\n'
    '\t\t\t\t\tm.mu.Unlock()\n'
    '\t\t\t\t\thttp.Error(w, `{"error":"超级严格模式已开启，IPv6 拒止被锁定，不可更改"}`, 400)\n'
    '\t\t\t\t\treturn\n'
    '\t\t\t\t}\n'
    '\t\t\t}',
    '\t\t\tif len(req.IPv6Reject) > 0 {\n'
    '\t\t\t\tvar locked bool\n'
    '\t\t\t\tif string(req.IPv6Reject) == "null" || json.Unmarshal(req.IPv6Reject, &locked) != nil || !locked {\n'
    '\t\t\t\t\tm.mu.Unlock()\n'
    '\t\t\t\t\thttp.Error(w, `{"error":"UDP 全量拒止已开启，IPv6 拒止被锁定，不可更改"}`, 400)\n'
    '\t\t\t\t\treturn\n'
    '\t\t\t\t}\n'
    '\t\t\t}\n'
    '\t\t\tif req.DnsTunnel != nil && !*req.DnsTunnel {\n'
    '\t\t\t\tm.mu.Unlock()\n'
    '\t\t\t\thttp.Error(w, `{"error":"UDP 全量拒止已开启，DNS 隧道解析被锁定，不可更改"}`, 400)\n'
    '\t\t\t\treturn\n'
    '\t\t\t}',
    'proxy.go 锁定 dns_tunnel')

# 1.3 全量改名（注释与接口报错文案）
s = repl(s, '超级严格模式', 'UDP 全量拒止', 'proxy.go 改名')
s = repl(s, '超级严格', 'UDP 全量拒止', 'proxy.go 简称改名') if '超级严格' in s else s
save(P, s)
print('proxy.go done\n')

# ==================== 2) proxy_test.go ====================
P = 'admin-auth/proxy_test.go'
shutil.copy(P, '.tools/backups/proxy_test.go.prerename')
s, nl = load(P)

# 2.1 先把 DNS 隧道关掉，用来验证严格模式会把它拉回来
s = sub(s, nl,
    '\tmgr.state.QuicBlock = false\n'
    '\tmgr.state.IPv6Reject = nil\n'
    '\tmgr.state.IPv6UDPBlock = nil\n'
    '\tmgr.state.BypassEnabled = nil\n'
    '\tmgr.state.BypassList = []string{"www.bing.com"}',
    '\tmgr.state.QuicBlock = false\n'
    '\tmgr.state.IPv6Reject = nil\n'
    '\tmgr.state.IPv6UDPBlock = nil\n'
    '\tmgr.state.BypassEnabled = nil\n'
    '\tmgr.state.BypassList = []string{"www.bing.com"}\n'
    '\t_off := false\n'
    '\tmgr.state.DnsTunnel = &_off',
    'test 预置 dns_tunnel=false')

# 2.2 断言被拉齐
s = sub(s, nl,
    '\tif mgr.bypassEnabled() {\n'
    '\t\tt.Errorf("strict must disable bypass list")\n'
    '\t}',
    '\tif !mgr.dnsTunnelEnabled() {\n'
    '\t\tt.Errorf("strict must force dns_tunnel on")\n'
    '\t}\n'
    '\tif mgr.bypassEnabled() {\n'
    '\t\tt.Errorf("strict must disable bypass list")\n'
    '\t}',
    'test 断言拉齐')

# 2.3 锁定期内拒绝关闭 + 状态不变断言
s = sub(s, nl,
    '\t\t`{"ipv6_reject":null}`,\n'
    '\t} {',
    '\t\t`{"ipv6_reject":null}`,\n'
    '\t\t`{"dns_tunnel":false}`,\n'
    '\t} {',
    'test 锁定拒绝列表')

s = sub(s, nl,
    '\t\tif !mgr.udpStrictEnabled() || !mgr.state.QuicBlock || !mgr.ipv6RejectEnabled() || !mgr.ipv6UDPBlocked() {',
    '\t\tif !mgr.udpStrictEnabled() || !mgr.state.QuicBlock || !mgr.ipv6RejectEnabled() || !mgr.ipv6UDPBlocked() || !mgr.dnsTunnelEnabled() {',
    'test 锁定状态断言')

# 2.4 幂等写入
s = sub(s, nl,
    '[]byte(`{"quic_block":true,"ipv6_reject":true}`)',
    '[]byte(`{"quic_block":true,"ipv6_reject":true,"dns_tunnel":true}`)',
    'test 幂等写入')

# 2.5 收尾清理
s = sub(s, nl,
    '\tmgr.state.UDPStrict = nil\n'
    '\tmgr.state.QuicBlock = false\n'
    '\tmgr.state.BypassEnabled = nil\n'
    '\tmgr.state.BypassList = []string{}',
    '\tmgr.state.UDPStrict = nil\n'
    '\tmgr.state.QuicBlock = false\n'
    '\tmgr.state.BypassEnabled = nil\n'
    '\tmgr.state.BypassList = []string{}\n'
    '\tmgr.state.DnsTunnel = nil',
    'test 收尾清理')

s = repl(s, '超级严格模式', 'UDP 全量拒止', 'test 改名')
save(P, s)
print('proxy_test.go done\n')

# ==================== 3) 前端三个文件：文案 ====================
for P in ('ui/index.html', 'ui/templates/settings/proxy.html'):
    shutil.copy(P, '.tools/backups/' + os.path.basename(P) + '.prerename')
    s, nl = load(P)
    s = repl(s, 'DNS 经隧道解析', 'DNS 隧道解析', P + ' DNS 名')
    s = sub(s, nl,
        '<span class="udp-policy-name">超级严格模式 (须先开启 QUIC 收口)</span>',
        '<span class="udp-policy-name">UDP 全量拒止 (须先开启 QUIC 收口)</span>',
        P + ' 开关名')
    s = sub(s, nl,
        '<span class="udp-policy-desc">拒止下游全部 UDP（WebRTC、联机游戏、QUIC）；开启时会强制打开 IPv6 拒止、IPv6 UDP 拒止、QUIC 收口，禁用排除名单，并锁定这四项不可更改</span>',
        '<span class="udp-policy-desc">拒止下游全部 UDP（WebRTC、联机游戏、QUIC）；开启时会强制打开 DNS 隧道解析、IPv6 拒止、IPv6 UDP 拒止、QUIC 收口，禁用排除名单，并锁定这五项不可更改</span>',
        P + ' 开关描述')
    s = sub(s, nl,
        '关闭 <strong>QUIC 收口</strong> 与 <strong>超级严格模式</strong>',
        '关闭 <strong>QUIC 收口</strong> 与 <strong>UDP 全量拒止</strong>',
        P + ' 场景建议')
    s = repl(s, '超级严格', 'UDP 全量拒止', P + ' 其余提法') if '超级严格' in s else s
    save(P, s)
    print(P + ' done\n')

# ==================== 4) air-proxy.js ====================
P = 'ui/air-proxy.js'
shutil.copy(P, '.tools/backups/air-proxy.js.prerename')
s, nl = load(P)

s = sub(s, nl,
    "  const udpStrictRow = document.getElementById('udp-row-udp-strict');\n"
    "  const dnsTunnelEl = document.getElementById('proxy-dns-tunnel');",
    "  const udpStrictRow = document.getElementById('udp-row-udp-strict');\n"
    "  const dnsTunnelEl = document.getElementById('proxy-dns-tunnel');\n"
    "  const dnsTunnelRow = document.getElementById('udp-row-dns-tunnel');",
    'proxy.js dnsTunnelRow')

s = sub(s, nl,
    '    setSwitchLock(bypassEnabledEl, bypassEnabledRow, strictLocked);',
    '    setSwitchLock(bypassEnabledEl, bypassEnabledRow, strictLocked);\n'
    '    setSwitchLock(dnsTunnelEl, dnsTunnelRow, strictLocked);',
    'proxy.js 锁定行')

s = sub(s, nl,
    "    dnsTunnelEl.addEventListener('change', function() {\n"
    "      const target = dnsTunnelEl.checked;",
    "    dnsTunnelEl.addEventListener('change', function() {\n"
    "      if (strictLocked) { dnsTunnelEl.checked = true; return; } // UDP 全量拒止锁定期内不可更改\n"
    "      const target = dnsTunnelEl.checked;",
    'proxy.js change 兜底')

s = sub(s, nl,
    '    // 超级严格模式开启时，这四项被强制对齐后锁定：置灰 + 输入禁用，点不动',
    '    // UDP 全量拒止开启时，这五项被强制对齐后锁定：置灰 + 输入禁用，点不动',
    'proxy.js 注释 五项')

s = repl(s, '超级严格模式', 'UDP 全量拒止', 'proxy.js 改名')
s = repl(s, '超级严格', 'UDP 全量拒止', 'proxy.js 简称') if '超级严格' in s else s
save(P, s)
print('air-proxy.js done\n')

# ==================== 5) README ====================
P = 'README.md'
shutil.copy(P, '.tools/backups/README.md.prerename')
s, nl = load(P)

s = repl(s, 'DNS 经隧道解析', 'DNS 隧道解析', 'README DNS 名')
s = repl(s, '超级严格模式', 'UDP 全量拒止', 'README 改名')
s = repl(s, '超级严格', 'UDP 全量拒止', 'README 简称')
s = repl(s, '这四项', '这五项', 'README 四项→五项')
s = repl(s, '的四项开关改为锁定不可更改', '的五项开关改为锁定不可更改', 'README 标题四项')
s = repl(s, '四项随即解锁', '五项随即解锁', 'README 解锁')
s = repl(s, '强制打开 IPv6 拒止、IPv6 UDP 拒止、QUIC 收口', '强制打开 DNS 隧道解析、IPv6 拒止、IPv6 UDP 拒止、QUIC 收口', 'README 拉齐清单')

row = ('| 开关改名与 DNS 隧道纳入全量拒止联动 (2026-09-25) | 1. **改名**：原「超级严格模式」更名为「**UDP 全量拒止**」，'
       '「DNS 经隧道解析」更名为「**DNS 隧道解析**」（界面、接口报错文案与本文档统一）。'
       '2. **联动扩为五项**：UDP 全量拒止开启时，除 QUIC 收口 / IPv6 拒止 / IPv6 UDP 拒止 / 排除名单外，'
       '**DNS 隧道解析也被强制打开并锁定**（`dns_tunnel` 加入拉齐与接口层拒绝清单：锁定期内写入 `false` 返回 400，'
       '幂等写入 `true` 仍 200）；关闭后 `dns_tunnel` 保持开启（更安全的默认值，不再回滚），'
       '其余四项按原逻辑解锁。3. **测试**：`proxy_test.go` 的 1.56 段预置 `dns_tunnel=false` 以验证被拉回、'
       '锁定期间写入 `{"dns_tunnel":false}` 返回 400 且状态不变。 |')
sub(s, nl, '\n\n## 备份与空间状态', '\n' + row + '\n\n## 备份与空间状态', 'README 升级记录')

save(P, s)
print('README.md done')
