# -*- coding: utf-8 -*-
"""这一轮反馈的逐条修复（全部 CSS/HTML，不动 DOM 结构）：
 ① 网络概览标题  page-heading/h1(29px) → panel-heading/h2(23px)，与其它页一致
 ② connection-banner（右边两个按钮所在的卡）纯白不透明 → 半透明，与全站一致
 ③ 该卡右侧按钮被 flex 压到 50px、文字溢出（内容需 68px）→ 不压缩 + 不换行
 ④ 电池设置页 .air-charge-card / .air-charge-form-box 白色不透明 → 半透明
 ⑤ 网络与SIM 代理/非代理之间加一条不明显的分隔线
"""
def load(p):
    raw = open(p, 'rb').read()
    return raw.decode('utf-8'), (b'\r\n' in raw)

def save(p, t, crlf):
    open(p, 'wb').write((t.replace('\n', '\r\n') if crlf else t).encode('utf-8'))

def rep(p, old, new, label=''):
    t, crlf = load(p)
    old = old.replace('\r\n', '\n'); new = new.replace('\r\n', '\n')
    n = t.count(old)
    assert n == 1, '!! %s  匹配 %d 次（期望 1）\n  锚点: %r' % (p, n, old[:90])
    t = t.replace(old, new, 1)
    save(p, t, crlf)
    back = open(p, 'rb').read().decode('utf-8').replace('\r\n', '\n')
    assert new in back, '!! %s 回读失败' % p
    print('  ok  %-24s %s' % (p.replace('ui/', ''), label))

print('=== ① 网络概览标题统一 ===')
rep('ui/index.html',
    '<div class="page-heading"><h1>网络概览</h1></div>',
    '<div class="panel-heading"><h2>网络概览</h2><p>实时状态与信号概览</p></div>',
    'page-heading/h1 → panel-heading/h2')

print()
print('=== ② connection-banner 半透明（原来是纯白/不透明纯色渐变） ===')
rep('ui/air-ui.css',
    'background:linear-gradient(105deg,#edf3ff,#f0f5ff 64%,#e9f0ff);border:1px solid #e3ebfc',
    'background:linear-gradient(105deg,rgba(237,243,255,.7),rgba(240,245,255,.52) 64%,rgba(233,240,255,.66));border:1px solid rgba(255,255,255,.8)',
    '淡蓝渐变换成半透明')

print()
print('=== ③ 右侧两个按钮不再被压缩 / 文字不溢出 ===')
t, crlf = load('ui/air-ui.css')
add = ('\n/* 概览页横幅右侧按钮：曾被 flex 压到 50px 装不下「Wi-Fi 设置」（需 68px），文字溢出卡片 */\n'
       '.connection-actions .btn{flex:0 0 auto;white-space:nowrap}\n')
assert '.connection-actions .btn{flex:0 0 auto' not in t
t = t.rstrip('\n') + '\n' + add
save('ui/air-ui.css', t, crlf)
print('  ok  air-ui.css              追加按钮不压缩规则')

print()
print('=== ④ 电池设置页卡片半透明 ===')
rep('ui/air-charge.css',
    'background: linear-gradient(180deg, #ffffff 0%, #fbfcff 100%);\n    border: 1px solid #e4ebf5;',
    'background: linear-gradient(180deg, rgba(255,255,255,.7) 0%, rgba(251,252,255,.52) 100%);\n    border: 1px solid rgba(255,255,255,.82);',
    '.air-charge-card 半透明')

print()
print('=== ⑤ 代理 / 非代理之间的浅分隔线 ===')
t, crlf = load('ui/air-page-sim.css')
add = ('\n/* 代理通道 / 非代理直连 之间的分隔线（用户要求：不要显眼） */\n'
       '.sim-speed-subcard.proxy-chart-subcard{border-left:1px solid #eef2f8}\n')
assert 'proxy-chart-subcard{border-left' not in t
t = t.rstrip('\n') + '\n' + add
save('ui/air-page-sim.css', t, crlf)
print('  ok  air-page-sim.css        追加分隔线')
