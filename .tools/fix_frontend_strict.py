#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""前端（修正版）：air-proxy.js 严格模式开关与七项锁定 + 路由卡片禁用 + 版本号。"""
import io, os, shutil, sys

os.makedirs('.tools/backups', exist_ok=True)


def load(p):
    with io.open(p, 'r', encoding='utf-8', newline='') as f:
        s = f.read()
    return s, ('\r\n' if '\r\n' in s[:200000] else '\n')


def save(p, s):
    with io.open(p, 'w', encoding='utf-8', newline='') as f:
        f.write(s)


def sub(s, nl, old, new, label):
    o, n = old.replace('\n', nl), new.replace('\n', nl)
    c = s.count(o)
    if c != 1:
        print('!! ABORT %s: count=%d' % (label, c))
        sys.exit(1)
    print('   ok  %s' % label)
    return s.replace(o, n, 1)


def repl(s, old, new, label):
    c = s.count(old)
    if c == 0:
        print('!! ABORT %s: 未找到' % label)
        sys.exit(1)
    print('   ok  %s（%d 处）' % (label, c))
    return s.replace(old, new)


P = 'ui/air-proxy.js'
shutil.copy(P, '.tools/backups/air-proxy.js.prestrictmode')
s, nl = load(P)

s = repl(s, 'strictLocked', 'strictModeLocked', '重命名锁定标志')
s = repl(s, '// UDP 全量拒止锁定期内不可更改', '// 严格模式锁定期内不可更改', 'handler 注释')

s = sub(s, nl,
    '  // UDP 全量拒止开启时，这四项被强制对齐并锁定（界面置灰 + 输入禁用，接口层同样拒绝更改）\n'
    '  let strictModeLocked = false;',
    '  // 严格模式开启时，下列七项被强制对齐后锁定（界面置灰 + 输入禁用，接口层同样拒绝更改）：\n'
    '  // DNS 隧道解析 / IPv6 拒止 / IPv6 UDP 拒止 / QUIC 收口 / UDP 全量拒止 / 路由分流模式 / 排除名单开关\n'
    '  let strictModeLocked = false;',
    '标志注释')

s = sub(s, nl,
    "  const dnsTunnelEl = document.getElementById('proxy-dns-tunnel');\n"
    "  const dnsTunnelRow = document.getElementById('udp-row-dns-tunnel');",
    "  const dnsTunnelEl = document.getElementById('proxy-dns-tunnel');\n"
    "  const dnsTunnelRow = document.getElementById('udp-row-dns-tunnel');\n"
    "  const strictModeEl = document.getElementById('proxy-strict-mode');\n"
    "  const strictModeRow = document.getElementById('udp-row-strict-mode');",
    '元素定义')

s = sub(s, nl,
    "    if (input) input.disabled = locked;\n"
    "  }",
    "    if (input) input.disabled = locked;\n"
    "  }\n"
    "\n"
    "  // 路由分流模式的两张卡片：严格模式期间置灰不可点\n"
    "  function lockModeCards(locked) {\n"
    "    [modeCardBypass, modeCardGlobal].forEach(function(card) {\n"
    "      if (card) card.classList.toggle('is-disabled', locked);\n"
    "    });\n"
    "    if (radioBypass) radioBypass.disabled = locked;\n"
    "    if (radioGlobal) radioGlobal.disabled = locked;\n"
    "  }",
    'lockModeCards')

s = sub(s, nl,
    '    strictModeLocked = !!data.udp_strict;',
    '    strictModeLocked = !!data.strict_mode;',
    '锁定标志来源')

s = sub(s, nl,
    '    if (udpStrictEl) udpStrictEl.checked = strictModeLocked;',
    '    if (udpStrictEl) udpStrictEl.checked = !!data.udp_strict;\n'
    '    if (strictModeEl) strictModeEl.checked = strictModeLocked;',
    '勾选状态')

s = sub(s, nl,
    '    setSwitchLock(dnsTunnelEl, dnsTunnelRow, strictModeLocked);',
    '    setSwitchLock(dnsTunnelEl, dnsTunnelRow, strictModeLocked);\n'
    '    setSwitchLock(udpStrictEl, udpStrictRow, strictModeLocked);\n'
    '    lockModeCards(strictModeLocked);',
    '锁定范围')

s = sub(s, nl,
    "    // UDP 全量拒止开启时，这五项被强制对齐后锁定：置灰 + 输入禁用，点不动",
    "    // 严格模式开启时，这七项被强制对齐后锁定：置灰 + 输入禁用，点不动",
    '锁定注释')

s = sub(s, nl,
    "    if (udpStrictRow) udpStrictRow.classList.toggle('is-disabled', !data.quic_block);",
    "    if (udpStrictRow && !strictModeLocked) udpStrictRow.classList.toggle('is-disabled', !data.quic_block);",
    '依赖置灰加锁保护')

s = sub(s, nl,
    "  // UDP 全量拒止：拒止下游全部 UDP\n"
    "  if (udpStrictEl) {\n"
    "    udpStrictEl.addEventListener('change', function() {\n"
    "      const target = udpStrictEl.checked;",
    "  // 严格模式：一键拉满全部防护（含切全局代理与禁用排除名单）并锁定\n"
    "  if (strictModeEl) {\n"
    "    strictModeEl.addEventListener('change', function() {\n"
    "      const target = strictModeEl.checked;\n"
    "      updateUDPPolicy({ strict_mode: target }, function() { strictModeEl.checked = !target; });\n"
    "    });\n"
    "  }\n"
    "\n"
    "  // UDP 全量拒止：拒止下游全部 UDP（依赖 QUIC 收口）\n"
    "  if (udpStrictEl) {\n"
    "    udpStrictEl.addEventListener('change', function() {\n"
    "      if (strictModeLocked) { udpStrictEl.checked = true; return; } // 严格模式锁定期内不可更改\n"
    "      const target = udpStrictEl.checked;",
    '严格模式 handler')

s = sub(s, nl,
    "  modeCardBypass.addEventListener('click', () => switchRoutingMode('bypass_cn'));\n"
    "  modeCardGlobal.addEventListener('click', () => switchRoutingMode('global'));",
    "  modeCardBypass.addEventListener('click', () => { if (strictModeLocked) return; switchRoutingMode('bypass_cn'); });\n"
    "  modeCardGlobal.addEventListener('click', () => { if (strictModeLocked) return; switchRoutingMode('global'); });",
    '路由卡片点击保护')

save(P, s)
print('air-proxy.js done\n')

# 禁用样式
P = 'ui/air-proxy.css'
s, nl = load(P)
if '.mode-card.is-disabled' not in s:
    if not s.endswith(nl):
        s += nl
    s += nl + '/* 严格模式：路由分流模式的两张卡片锁定（置灰不可点） */' + nl + \
         '.mode-card.is-disabled { opacity: .45; pointer-events: none; }' + nl
    save(P, s)
    print('air-proxy.css 追加禁用样式\n')
else:
    print('air-proxy.css 已有，跳过\n')

# 版本号
P = 'ui/air-ui.js'
s, nl = load(P)
s = sub(s, nl, 'proxyweb:"air-proxy.js?v=1.12"', 'proxyweb:"air-proxy.js?v=1.13"', 'air-proxy 版本')
save(P, s)

P = 'ui/index.html'
s, nl = load(P)
s = sub(s, nl, '<script src="/air-ui.js?v=2.32"></script>', '<script src="/air-ui.js?v=2.33"></script>', 'air-ui 版本')
save(P, s)
print('版本号 done')
