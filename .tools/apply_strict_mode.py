#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""UDP 全量拒止卸掉联动；新增「严格模式」一键拉满+锁定+原值回滚。"""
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


# ==================== 后端 ====================
P = 'admin-auth/proxy.go'
shutil.copy(P, '.tools/backups/proxy.go.prestrictmode')
s, nl = load(P)

# state 字段 + 备份结构
s = sub(s, nl,
    '\tDnsTunnel    *bool `json:"dns_tunnel,omitempty"`     // 境外域名解析是否经隧道（缺省 = 经隧道；国内域名始终本地直连解析）',
    '\tDnsTunnel    *bool `json:"dns_tunnel,omitempty"`     // 境外域名解析是否经隧道（缺省 = 经隧道；国内域名始终本地直连解析）\n'
    '\tStrictMode   *bool `json:"strict_mode,omitempty"`    // 严格模式：一键拉满全部防护并锁定（缺省 = 关）\n'
    '\tStrictBackup *StrictBackup `json:"strict_backup,omitempty"` // 开启严格模式前的各项原值（关闭时逐项回滚）',
    'state 字段')

s = sub(s, nl,
    'type ProxyDayRecord struct {',
    '// StrictBackup 记录开启「严格模式」前的策略原值：关闭严格模式时按它逐项回滚。\n'
    'type StrictBackup struct {\n'
    '\tDnsTunnel     *bool  `json:"dns_tunnel,omitempty"`\n'
    '\tIPv6Reject    *bool  `json:"ipv6_reject,omitempty"`\n'
    '\tIPv6UDPBlock  *bool  `json:"ipv6_udp_block,omitempty"`\n'
    '\tQuicBlock     bool   `json:"quic_block"`\n'
    '\tUDPStrict     *bool  `json:"udp_strict,omitempty"`\n'
    '\tBypassEnabled *bool  `json:"bypass_enabled,omitempty"`\n'
    '\tRoutingMode   string `json:"routing_mode"`\n'
    '}\n'
    '\n'
    'type ProxyDayRecord struct {',
    'StrictBackup 类型')

# helper
s = sub(s, nl,
    '// ipv6UDPBlocked 报告 IPv6 拒止链是否连同 UDP 一起拒止；字段缺省视为开启（保持既有行为）。',
    '// strictModeEnabled 报告是否启用严格模式（一键拉满全部防护并锁定，关闭时按快照回滚）。\n'
    'func (m *proxyManager) strictModeEnabled() bool {\n'
    '\tif m.state.StrictMode == nil {\n'
    '\t\treturn false\n'
    '\t}\n'
    '\treturn *m.state.StrictMode\n'
    '}\n'
    '\n'
    '// ipv6UDPBlocked 报告 IPv6 拒止链是否连同 UDP 一起拒止；字段缺省视为开启（保持既有行为）。',
    'helper')

# status 字段 + GET 赋值
s = sub(s, nl, '\tDnsTunnel     bool        `json:"dns_tunnel"`',
        '\tDnsTunnel     bool        `json:"dns_tunnel"`\n\tStrictMode    bool        `json:"strict_mode"`', 'status 字段')
s = sub(s, nl, '\t\t\tDnsTunnel:     m.dnsTunnelEnabled(),',
        '\t\t\tDnsTunnel:     m.dnsTunnelEnabled(),\n\t\t\tStrictMode:    m.strictModeEnabled(),', 'GET 赋值')

# /udp 请求结构 + 校验
s = sub(s, nl,
    '\t\t\tUDPStrict    *bool           `json:"udp_strict"`\n'
    '\t\t\tDnsTunnel    *bool           `json:"dns_tunnel"`\n'
    '\t\t}',
    '\t\t\tUDPStrict    *bool           `json:"udp_strict"`\n'
    '\t\t\tDnsTunnel    *bool           `json:"dns_tunnel"`\n'
    '\t\t\tStrictMode   *bool           `json:"strict_mode"`\n'
    '\t\t}',
    '/udp 请求字段')
s = sub(s, nl,
    '\t\tif req.QuicBlock == nil && len(req.IPv6Reject) == 0 && req.IPv6UDPBlock == nil && req.UDPStrict == nil && req.DnsTunnel == nil {',
    '\t\tif req.QuicBlock == nil && len(req.IPv6Reject) == 0 && req.IPv6UDPBlock == nil && req.UDPStrict == nil && req.DnsTunnel == nil && req.StrictMode == nil {',
    '/udp 参数校验')

# 锁定块：条件改为严格模式，文案改名，补 UDP 全量拒止一项
s = sub(s, nl,
    '\t\tif m.udpStrictEnabled() && (req.UDPStrict == nil || *req.UDPStrict) {',
    '\t\tif m.strictModeEnabled() && (req.StrictMode == nil || *req.StrictMode) {',
    '锁定条件')
for old_msg, new_msg in [
    ('{\\"error\\":\\"UDP 全量拒止已开启，QUIC 收口被锁定，不可更改\\"}', None),
]:
    pass
s = repl(s, '已开启，QUIC 收口被锁定，不可更改', '严格模式：已开启，QUIC 收口被锁定，不可更改', '锁定文案 quic')
s = repl(s, '严格模式：已开启，QUIC 收口被锁定，不可更改', '严格模式已开启，QUIC 收口被锁定，不可更改', '锁定文案 quic2')
s = repl(s, 'UDP 全量拒止已开启，IPv6 UDP 拒止被锁定，不可更改', '严格模式已开启，IPv6 UDP 拒止被锁定，不可更改', '锁定文案 v6udp')
s = repl(s, 'UDP 全量拒止已开启，IPv6 拒止被锁定，不可更改', '严格模式已开启，IPv6 拒止被锁定，不可更改', '锁定文案 v6')
s = repl(s, 'UDP 全量拒止已开启，DNS 隧道解析被锁定，不可更改', '严格模式已开启，DNS 隧道解析被锁定，不可更改', '锁定文案 dns')

s = sub(s, nl,
    '\t\t\tif req.DnsTunnel != nil && !*req.DnsTunnel {\n'
    '\t\t\t\tm.mu.Unlock()\n'
    '\t\t\t\thttp.Error(w, `{"error":"严格模式已开启，DNS 隧道解析被锁定，不可更改"}`, 400)\n'
    '\t\t\t\treturn\n'
    '\t\t\t}',
    '\t\t\tif req.DnsTunnel != nil && !*req.DnsTunnel {\n'
    '\t\t\t\tm.mu.Unlock()\n'
    '\t\t\t\thttp.Error(w, `{"error":"严格模式已开启，DNS 隧道解析被锁定，不可更改"}`, 400)\n'
    '\t\t\t\treturn\n'
    '\t\t\t}\n'
    '\t\t\tif req.UDPStrict != nil && !*req.UDPStrict {\n'
    '\t\t\t\tm.mu.Unlock()\n'
    '\t\t\t\thttp.Error(w, `{"error":"严格模式已开启，UDP 全量拒止被锁定，不可更改"}`, 400)\n'
    '\t\t\t\treturn\n'
    '\t\t\t}',
    '锁定 UDP 全量拒止')

# 拉齐块 → 严格模式快照/拉满/回滚 + 保留 QUIC 依赖
s = sub(s, nl,
    '\t\t// UDP 全量拒止的联动与依赖：\n'
    '\t\t//   开启 → 强制拉齐 QUIC 收口 / IPv6 拒止 / IPv6 UDP 拒止，并禁用代理排除名单\n'
    '\t\t//          （名单是"强制直连"，与UDP 全量拒止"不留任何绕过口子"的语义冲突）；\n'
    '\t\t//   显式关闭 → 恢复排除名单为启用；\n'
    '\t\t//   QUIC 收口关闭时 → UDP 全量拒止失去前提，自动跟随关闭（并恢复名单）。\n'
    '\t\tif req.UDPStrict != nil && *req.UDPStrict {\n'
    '\t\t\ton := true\n'
    '\t\t\toff := false\n'
    '\t\t\tm.state.QuicBlock = true\n'
    '\t\t\tm.state.IPv6Reject = &on\n'
    '\t\t\tm.state.IPv6UDPBlock = &on\n'
    '\t\t\tm.state.DnsTunnel = &on\n'
    '\t\t\tm.state.BypassEnabled = &off\n'
    '\t\t} else {\n'
    '\t\t\tif req.UDPStrict != nil {\n'
    '\t\t\t\ton := true\n'
    '\t\t\t\tm.state.BypassEnabled = &on\n'
    '\t\t\t}\n'
    '\t\t\tif m.udpStrictEnabled() && !m.state.QuicBlock {\n'
    '\t\t\t\ton := true\n'
    '\t\t\t\toff := false\n'
    '\t\t\t\tm.state.UDPStrict = &off\n'
    '\t\t\t\tm.state.BypassEnabled = &on\n'
    '\t\t\t}\n'
    '\t\t}',
    '\t\t// 严格模式：开启时先把当前各项原值快照下来，再一键拉满；显式关闭时按快照逐项回滚。\n'
    '\t\tif req.StrictMode != nil {\n'
    '\t\t\tif *req.StrictMode {\n'
    '\t\t\t\tm.state.StrictBackup = &StrictBackup{\n'
    '\t\t\t\t\tDnsTunnel:     m.state.DnsTunnel,\n'
    '\t\t\t\t\tIPv6Reject:    m.state.IPv6Reject,\n'
    '\t\t\t\t\tIPv6UDPBlock:  m.state.IPv6UDPBlock,\n'
    '\t\t\t\t\tQuicBlock:     m.state.QuicBlock,\n'
    '\t\t\t\t\tUDPStrict:     m.state.UDPStrict,\n'
    '\t\t\t\t\tBypassEnabled: m.state.BypassEnabled,\n'
    '\t\t\t\t\tRoutingMode:   m.state.RoutingMode,\n'
    '\t\t\t\t}\n'
    '\t\t\t\ton := true\n'
    '\t\t\t\toff := false\n'
    '\t\t\t\tm.state.DnsTunnel = &on\n'
    '\t\t\t\tm.state.IPv6Reject = &on\n'
    '\t\t\t\tm.state.IPv6UDPBlock = &on\n'
    '\t\t\t\tm.state.QuicBlock = true\n'
    '\t\t\t\tm.state.UDPStrict = &on\n'
    '\t\t\t\tm.state.BypassEnabled = &off\n'
    '\t\t\t\tm.state.RoutingMode = "global"\n'
    '\t\t\t} else if m.state.StrictBackup != nil {\n'
    '\t\t\t\tb := m.state.StrictBackup\n'
    '\t\t\t\tm.state.DnsTunnel = b.DnsTunnel\n'
    '\t\t\t\tm.state.IPv6Reject = b.IPv6Reject\n'
    '\t\t\t\tm.state.IPv6UDPBlock = b.IPv6UDPBlock\n'
    '\t\t\t\tm.state.QuicBlock = b.QuicBlock\n'
    '\t\t\t\tm.state.UDPStrict = b.UDPStrict\n'
    '\t\t\t\tm.state.BypassEnabled = b.BypassEnabled\n'
    '\t\t\t\tif b.RoutingMode != "" {\n'
    '\t\t\t\t\tm.state.RoutingMode = b.RoutingMode\n'
    '\t\t\t\t}\n'
    '\t\t\t\tm.state.StrictBackup = nil\n'
    '\t\t\t}\n'
    '\t\t}\n'
    '\t\t// UDP 全量拒止依赖 QUIC 收口：后者关闭时它失去前提，自动跟随关闭。\n'
    '\t\tif m.udpStrictEnabled() && !m.state.QuicBlock {\n'
    '\t\t\toff := false\n'
    '\t\t\tm.state.UDPStrict = &off\n'
    '\t\t}',
    '严格模式快照/拉满/回滚')

# 响应回显
s = sub(s, nl,
    '\t\t\t"dns_tunnel":     m.dnsTunnelEnabled(),\n'
    '\t\t})',
    '\t\t\t"dns_tunnel":     m.dnsTunnelEnabled(),\n'
    '\t\t\t"strict_mode":    m.strictModeEnabled(),\n'
    '\t\t})',
    '/udp 回显')

# /mode 锁定
s = sub(s, nl,
    '\t\tm.mu.Lock()\n'
    '\t\tm.state.RoutingMode = req.Mode',
    '\t\tm.mu.Lock()\n'
    '\t\tif m.strictModeEnabled() && req.Mode != "global" {\n'
    '\t\t\tm.mu.Unlock()\n'
    '\t\t\thttp.Error(w, `{"error":"严格模式已开启，全局代理被锁定，不可更改"}`, 400)\n'
    '\t\t\treturn\n'
    '\t\t}\n'
    '\t\tm.state.RoutingMode = req.Mode',
    '/mode 锁定')

# /bypass 锁定条件
s = sub(s, nl,
    '\t\t// UDP 全量拒止期间排除名单被强制禁用并锁定：接口层不允许重新启用（名单内容仍可编辑）\n'
    '\t\tif m.udpStrictEnabled() && req.BypassEnabled != nil && *req.BypassEnabled {',
    '\t\t// 严格模式期间排除名单被强制禁用并锁定：接口层不允许重新启用（名单内容仍可编辑）\n'
    '\t\tif m.strictModeEnabled() && req.BypassEnabled != nil && *req.BypassEnabled {',
    '/bypass 锁定')

save(P, s)
print('proxy.go done\n')

# ==================== proxy_test.go：1.56 段重写 ====================
P = 'admin-auth/proxy_test.go'
shutil.copy(P, '.tools/backups/proxy_test.go.prestrictmode')
s, nl = load(P)

s = sub(s, nl,
    '\t// 1.56 UDP 全量拒止的联动：强制拉齐开关并禁用排除名单；QUIC 收口关闭时自动跟随关闭',
    '\t// 1.56 严格模式：一键拉满全部防护（含全局代理）并锁定；关闭时按快照逐项回滚',
    'test 段标题')

s = sub(s, nl,
    '\t_off := false\n'
    '\tmgr.state.DnsTunnel = &_off\n'
    '\treq = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader([]byte(`{"udp_strict":true}`)))',
    '\t_off := false\n'
    '\tmgr.state.DnsTunnel = &_off\n'
    '\tmgr.state.UDPStrict = nil\n'
    '\tmgr.state.StrictMode = nil\n'
    '\tmgr.state.RoutingMode = "bypass_cn"\n'
    '\t// UDP 全量拒止本身不再联动其它开关\n'
    '\treq = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader([]byte(`{"udp_strict":true}`)))',
    'test 预置状态')

s = sub(s, nl,
    '\tif w.Code != 200 {\n'
    '\t\tt.Fatalf("expected 200 on udp_strict enable, got %d", w.Code)\n'
    '\t}\n'
    '\tif !mgr.state.QuicBlock {\n'
    '\t\tt.Errorf("strict must force quic_block on")\n'
    '\t}\n'
    '\tif !mgr.ipv6RejectEnabled() {\n'
    '\t\tt.Errorf("strict must force ipv6_reject on")\n'
    '\t}\n'
    '\tif !mgr.ipv6UDPBlocked() {\n'
    '\t\tt.Errorf("strict must force ipv6_udp_block on")\n'
    '\t}\n'
    '\tif !mgr.dnsTunnelEnabled() {\n'
    '\t\tt.Errorf("strict must force dns_tunnel on")\n'
    '\t}\n'
    '\tif mgr.bypassEnabled() {\n'
    '\t\tt.Errorf("strict must disable bypass list")\n'
    '\t}',
    '\tif w.Code != 200 {\n'
    '\t\tt.Fatalf("expected 200 on udp_strict enable, got %d", w.Code)\n'
    '\t}\n'
    '\tif mgr.state.QuicBlock {\n'
    '\t\tt.Errorf("udp_strict must NOT force quic_block any more")\n'
    '\t}\n'
    '\tif mgr.state.IPv6Reject != nil || mgr.state.IPv6UDPBlock != nil {\n'
    '\t\tt.Errorf("udp_strict must NOT touch ipv6 switches any more")\n'
    '\t}\n'
    '\tif mgr.dnsTunnelEnabled() {\n'
    '\t\tt.Errorf("udp_strict must NOT force dns_tunnel any more")\n'
    '\t}\n'
    '\tif !mgr.bypassEnabled() {\n'
    '\t\tt.Errorf("udp_strict must NOT disable bypass list any more")\n'
    '\t}\n'
    '\t// 严格模式：一键拉满 + 切全局代理 + 禁用名单\n'
    '\treq = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader([]byte(`{"strict_mode":true}`)))\n'
    '\tw = httptest.NewRecorder()\n'
    '\tmgr.ServeHTTP(w, req)\n'
    '\tif w.Code != 200 {\n'
    '\t\tt.Fatalf("expected 200 on strict_mode enable, got %d: %s", w.Code, w.Body.String())\n'
    '\t}\n'
    '\tif !mgr.state.QuicBlock {\n'
    '\t\tt.Errorf("strict mode must force quic_block on")\n'
    '\t}\n'
    '\tif !mgr.ipv6RejectEnabled() {\n'
    '\t\tt.Errorf("strict mode must force ipv6_reject on")\n'
    '\t}\n'
    '\tif !mgr.ipv6UDPBlocked() {\n'
    '\t\tt.Errorf("strict mode must force ipv6_udp_block on")\n'
    '\t}\n'
    '\tif !mgr.dnsTunnelEnabled() {\n'
    '\t\tt.Errorf("strict mode must force dns_tunnel on")\n'
    '\t}\n'
    '\tif !mgr.udpStrictEnabled() {\n'
    '\t\tt.Errorf("strict mode must force udp_strict on")\n'
    '\t}\n'
    '\tif mgr.state.RoutingMode != "global" {\n'
    '\t\tt.Errorf("strict mode must switch to global routing, got %s", mgr.state.RoutingMode)\n'
    '\t}\n'
    '\tif mgr.bypassEnabled() {\n'
    '\t\tt.Errorf("strict mode must disable bypass list")\n'
    '\t}',
    'test 断言拉满')

s = sub(s, nl,
    '\t\t`{"dns_tunnel":false}`,\n'
    '\t} {',
    '\t\t`{"dns_tunnel":false}`,\n'
    '\t\t`{"udp_strict":false}`,\n'
    '\t} {',
    'test 锁定清单')

s = sub(s, nl,
    '\t\tif !mgr.udpStrictEnabled() || !mgr.state.QuicBlock || !mgr.ipv6RejectEnabled() || !mgr.ipv6UDPBlocked() || !mgr.dnsTunnelEnabled() {',
    '\t\tif !mgr.strictModeEnabled() || !mgr.udpStrictEnabled() || !mgr.state.QuicBlock || !mgr.ipv6RejectEnabled() || !mgr.ipv6UDPBlocked() || !mgr.dnsTunnelEnabled() {',
    'test 锁定状态断言')

s = sub(s, nl,
    '\tif mgr.bypassEnabled() {\n'
    '\t\tt.Errorf("bypass list must stay disabled while strict on")\n'
    '\t}',
    '\tif mgr.bypassEnabled() {\n'
    '\t\tt.Errorf("bypass list must stay disabled while strict on")\n'
    '\t}\n'
    '\t// 路由模式同样锁定：不允许切回智能分流\n'
    '\treq = httptest.NewRequest("POST", "/air-api/proxy/mode", bytes.NewReader([]byte(`{"mode":"bypass_cn"}`)))\n'
    '\tw = httptest.NewRecorder()\n'
    '\tmgr.ServeHTTP(w, req)\n'
    '\tif w.Code != 400 {\n'
    '\t\tt.Errorf("expected 400 on switching routing mode while strict on, got %d", w.Code)\n'
    '\t}\n'
    '\tif mgr.state.RoutingMode != "global" {\n'
    '\t\tt.Errorf("routing mode must stay global while strict on, got %s", mgr.state.RoutingMode)\n'
    '\t}',
    'test 路由锁定')

s = sub(s, nl,
    '\t// 显式关闭 UDP 全量拒止 → 解锁：四个开关保持原值（都仍是开），排除名单恢复启用\n'
    '\treq = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader([]byte(`{"udp_strict":false}`)))\n'
    '\tw = httptest.NewRecorder()\n'
    '\tmgr.ServeHTTP(w, req)\n'
    '\tif w.Code != 200 {\n'
    '\t\tt.Fatalf("expected 200 on udp_strict disable, got %d: %s", w.Code, w.Body.String())\n'
    '\t}\n'
    '\tif mgr.udpStrictEnabled() {\n'
    '\t\tt.Errorf("expected udp_strict=false after explicit disable")\n'
    '\t}\n'
    '\tif !mgr.bypassEnabled() {\n'
    '\t\tt.Errorf("bypass list should be re-enabled after strict disable")\n'
    '\t}\n'
    '\tif !mgr.state.QuicBlock {\n'
    '\t\tt.Errorf("quic_block must keep its value when strict is disabled")\n'
    '\t}',
    '\t// 显式关闭严格模式 → 解锁并按快照回滚到开启前的原值\n'
    '\treq = httptest.NewRequest("POST", "/air-api/proxy/udp", bytes.NewReader([]byte(`{"strict_mode":false}`)))\n'
    '\tw = httptest.NewRecorder()\n'
    '\tmgr.ServeHTTP(w, req)\n'
    '\tif w.Code != 200 {\n'
    '\t\tt.Fatalf("expected 200 on strict_mode disable, got %d: %s", w.Code, w.Body.String())\n'
    '\t}\n'
    '\tif mgr.strictModeEnabled() {\n'
    '\t\tt.Errorf("expected strict_mode=false after explicit disable")\n'
    '\t}\n'
    '\tif mgr.state.QuicBlock {\n'
    '\t\tt.Errorf("quic_block should roll back to false")\n'
    '\t}\n'
    '\tif mgr.state.IPv6Reject != nil || mgr.state.IPv6UDPBlock != nil {\n'
    '\t\tt.Errorf("ipv6 switches should roll back to unset")\n'
    '\t}\n'
    '\tif mgr.dnsTunnelEnabled() {\n'
    '\t\tt.Errorf("dns_tunnel should roll back to false")\n'
    '\t}\n'
    '\tif mgr.udpStrictEnabled() {\n'
    '\t\tt.Errorf("udp_strict should roll back to false")\n'
    '\t}\n'
    '\tif !mgr.bypassEnabled() {\n'
    '\t\tt.Errorf("bypass list should roll back to enabled")\n'
    '\t}\n'
    '\tif mgr.state.RoutingMode != "bypass_cn" {\n'
    '\t\tt.Errorf("routing mode should roll back to bypass_cn, got %s", mgr.state.RoutingMode)\n'
    '\t}\n'
    '\tif mgr.state.StrictBackup != nil {\n'
    '\t\tt.Errorf("strict backup should be cleared after rollback")\n'
    '\t}',
    'test 回滚断言')

s = sub(s, nl,
    '\tmgr.state.BypassList = []string{}\n'
    '\tmgr.state.DnsTunnel = nil',
    '\tmgr.state.BypassList = []string{}\n'
    '\tmgr.state.DnsTunnel = nil\n'
    '\tmgr.state.StrictMode = nil\n'
    '\tmgr.state.StrictBackup = nil',
    'test 收尾清理')

save(P, s)
print('proxy_test.go done')
