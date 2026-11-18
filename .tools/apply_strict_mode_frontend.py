#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""前端：新增严格模式开关 + 锁定七项（含路由卡片）+ 场景建议重写。"""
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


ROW = ('        <div class="udp-policy-row" id="udp-row-strict-mode">\n'
       '          <div class="udp-policy-info">\n'
       '            <span class="udp-policy-name">严格模式</span>\n'
       '            <span class="udp-policy-desc">强制打开 DNS 隧道解析、IPv6 拒止、IPv6 UDP 拒止、QUIC 收口、UDP 全量拒止，切到全局代理并禁用排除名单；开启后这七项全部锁定不可更改，关闭时回滚为开启前的设置</span>\n'
       '          </div>\n'
       '          <label class="toggle-switch">\n'
       '            <input type="checkbox" id="proxy-strict-mode">\n'
       '            <span class="slider"></span>\n'
       '          </label>\n'
       '        </div>\n')

# ==================== index.html / 模板 ====================
for P in ('ui/index.html', 'ui/templates/settings/proxy.html'):
    shutil.copy(P, '.tools/backups/' + os.path.basename(P) + '.prestrictmode')
    s, nl = load(P)

    s = sub(s, nl,
        '<span class="udp-policy-desc">拒止下游全部 UDP（WebRTC、联机游戏、QUIC）；开启时会强制打开 DNS 隧道解析、IPv6 拒止、IPv6 UDP 拒止、QUIC 收口，禁用排除名单，并锁定这五项不可更改</span>',
        '<span class="udp-policy-desc">拒止下游全部 UDP（WebRTC、联机游戏、QUIC），客户端只能回退 TCP</span>',
        P + ' 全量拒止描述')

    s = sub(s, nl, '      <div class="udp-policy-tip">', ROW + '      <div class="udp-policy-tip">', P + ' 严格模式行')

    s = sub(s, nl,
        '关闭 <strong>QUIC 收口</strong> 与 <strong>UDP 全量拒止</strong>；这两项会把 UDP 一起拦掉。',
        '关闭 <strong>QUIC 收口</strong>、<strong>UDP 全量拒止</strong> 与 <strong>严格模式</strong>；这些会把 UDP 一起拦掉。',
        P + ' tip 游戏')

    s = sub(s, nl,
        '<strong>最严隐私（防追踪）</strong>：开关全开；UDP 不再有绕过口子，代价是 WebRTC、语音、游戏不可用，并强制禁用排除名单。',
        '<strong>最严隐私（防追踪）</strong>：直接开 <strong>严格模式</strong> —— 一键拉满全部防护、切到全局代理并禁用排除名单，锁定期间不可更改。',
        P + ' tip 最严')

    save(P, s)
    print(P + ' done\n')

# ==================== air-proxy.js ====================
P = 'ui/air-proxy.js'
shutil.copy(P, '.tools/backups/air-proxy.js.prestrictmode')
s, nl = load(P)

# 统一重命名锁定标志
s = repl(s, 'strictLocked', 'strictModeLocked', '重命名 strictLocked')

# 元素
s = sub(s, nl,
    "  const dnsTunnelEl = document.getElementById('proxy-dns-tunnel');\n"
    "  const dnsTunnelRow = document.getElementById('udp-row-dns-tunnel');",
    "  const dnsTunnelEl = document.getElementById('proxy-dns-tunnel');\n"
    "  const dnsTunnelRow = document.getElementById('udp-row-dns-tunnel');\n"
    "  const strictModeEl = document.getElementById('proxy-strict-mode');\n"
    "  const strictModeRow = document.getElementById('udp-row-strict-mode');",
    'proxy.js 元素')

s = sub(s, nl,
    '  // UDP 全量拒止开启时，这五项被强制对齐后锁定（界面置灰 + 输入禁用，接口层同样拒绝更改）\n'
    '  let strictModeLocked = false;',
    '  // 严格模式开启时，下列七项被强制对齐后锁定（界面置灰 + 输入禁用，接口层同样拒绝更改）：\n'
    '  // DNS 隧道解析 / IPv6 拒止 / IPv6 UDP 拒止 / QUIC 收口 / UDP 全量拒止 / 路由分流模式 / 排除名单开关\n'
    '  let strictModeLocked = false;',
    'proxy.js 标志注释')

# 锁定助手：路由卡片
s = sub(s, nl,
    '  function setSwitchLock(input, row, locked) {\n'
    '    if (row) row.classList.toggle(\'is-disabled\', locked);\n'
    '    if (input) input.disabled = locked;\n'
    '  }',
    '  function setSwitchLock(input, row, locked) {\n'
    '    if (row) row.classList.toggle(\'is-disabled\', locked);\n'
    '    if (input) input.disabled = locked;\n'
    '  }\n'
    '\n'
    '  // 路由分流模式的两张卡片：严格模式期间置灰不可点\n'
    '  function lockModeCards(locked) {\n'
    '    [modeCardBypass, modeCardGlobal].forEach(function(card) {\n'
    '      if (card) card.classList.toggle(\'is-disabled\', locked);\n'
    '    });\n'
    '    if (radioBypass) radioBypass.disabled = locked;\n'
    '    if (radioGlobal) radioGlobal.disabled = locked;\n'
    '  }',
    'proxy.js lockModeCards')

# renderStatus：来源、勾选与锁定范围
s = sub(s, nl,
    '    strictModeLocked = !!data.udp_strict;',
    '    strictModeLocked = !!data.strict_mode;',
    'proxy.js 标志来源')

s = sub(s, nl,
    '    if (udpStrictEl) udpStrictEl.checked = strictModeLocked;',
    "    if (udpStrictEl) udpStrictEl.checked = !!data.udp_strict;\n"
    '    if (strictModeEl) strictModeEl.checked = strictModeLocked;',
    'proxy.js 勾选')

s = sub(s, nl,
    '    setSwitchLock(dnsTunnelEl, dnsTunnelRow, strictModeLocked);',
    '    setSwitchLock(dnsTunnelEl, dnsTunnelRow, strictModeLocked);\n'
    '    setSwitchLock(udpStrictEl, udpStrictRow, strictModeLocked);\n'
    '    lockModeCards(strictModeLocked);',
    'proxy.js 锁定范围')

s = sub(s, nl,
    '    if (udpStrictRow) udpStrictRow.classList.toggle(\'is-disabled\', !data.quic_block);',
    '    if (udpStrictRow && !strictModeLocked) udpStrictRow.classList.toggle(\'is-disabled\', !data.quic_block);',
    'proxy.js 依赖置灰加锁保护')

# 严格模式 handler + UDP 全量拒止兜底
s = sub(s, nl,
    '  // 超级严格模式：拒止下游全部 UDP\n'
    '  if (udpStrictEl) {\n'
    '    udpStrictEl.addEventListener(\'change\', function() {\n'
    '      const target = udpStrictEl.checked;',
    '  // 严格模式：一键拉满全部防护（含全局代理与禁用排除名单）并锁定\n'
    '  if (strictModeEl) {\n'
    '    strictModeEl.addEventListener(\'change\', function() {\n'
    '      const target = strictModeEl.checked;\n'
    '      updateUDPPolicy({ strict_mode: target }, function() { strictModeEl.checked = !target; });\n'
    '    });\n'
    '  }\n'
    '\n'
    '  // UDP 全量拒止：拒止下游全部 UDP（依赖 QUIC 收口）\n'
    '  if (udpStrictEl) {\n'
    '    udpStrictEl.addEventListener(\'change\', function() {\n'
    '      if (strictModeLocked) { udpStrictEl.checked = true; return; } // 严格模式锁定期内不可更改\n'
    '      const target = udpStrictEl.checked;',
    'proxy.js 严格模式 handler')

# 路由卡片点击保护
s = sub(s, nl,
    "  modeCardBypass.addEventListener('click', () => switchRoutingMode('bypass_cn'));\n"
    "  modeCardGlobal.addEventListener('click', () => switchRoutingMode('global'));",
    "  modeCardBypass.addEventListener('click', () => { if (strictModeLocked) return; switchRoutingMode('bypass_cn'); });\n"
    "  modeCardGlobal.addEventListener('click', () => { if (strictModeLocked) return; switchRoutingMode('global'); });",
    'proxy.js 路由点击保护')

save(P, s)
print('air-proxy.js done\n')

# ==================== 路由卡片禁用样式 ====================
P = 'ui/air-proxy.css'
s, nl = load(P)
if '.mode-card.is-disabled' not in s:
    if not s.endswith(nl):
        s += nl
    s += nl + '/* 严格模式：路由分流模式卡片锁定（置灰不可点） */' + nl + \
         '.mode-card.is-disabled { opacity: .45; pointer-events: none; }' + nl
    save(P, s)
    print('air-proxy.css 追加禁用样式')
else:
    print('air-proxy.css 已有禁用样式，跳过')

# ==================== 版本号 ====================
P = 'ui/air-ui.js'
s, nl = load(P)
s = sub(s, nl, 'proxyweb:"air-proxy.js?v=1.12"', 'proxyweb:"air-proxy.js?v=1.13"', 'air-proxy 版本')
save(P, s)

P = 'ui/index.html'
s, nl = load(P)
s = sub(s, nl, '<script src="/air-ui.js?v=2.32"></script>', '<script src="/air-ui.js?v=2.33"></script>', 'air-ui 版本')
save(P, s)
print('版本号 done')
