# -*- coding: utf-8 -*-
"""④ 内联页卡片的不透明白底 → 与其它页一致的半透明（用户："有些卡片是白的不透明，周围全是透明的，很不美观"）
   air-inner.css 里内联页的卡片类被写成 background:white / linear-gradient(#fff,#f9fbff)，
   而主界面其它页的卡片是 rgba(255,255,255,.68→.44) + backdrop-filter。两套质感并存，看起来就是"断层"。
"""
TRANSPARENT_CARD = ('linear-gradient(155deg,rgba(255,255,255,.68),rgba(255,255,255,.44))'
                    ';backdrop-filter:blur(14px) saturate(175%);-webkit-backdrop-filter:blur(14px) saturate(175%)')

def load(p):
    raw = open(p, 'rb').read()
    return raw.decode('utf-8'), (b'\r\n' in raw)

def save(p, t, crlf):
    open(p, 'wb').write((t.replace('\n', '\r\n') if crlf else t).encode('utf-8'))

def rep(p, old, new, label):
    t, crlf = load(p)
    old = old.replace('\r\n', '\n'); new = new.replace('\r\n', '\n')
    n = t.count(old)
    assert n == 1, '!! %s 匹配 %d 次: %r' % (p, n, old[:70])
    save(p, t.replace(old, new, 1), crlf)
    back, _ = load(p)
    assert new in back, '!! %s 回读失败' % p
    print('  ok  %-20s %s' % (p.replace('ui/', ''), label))

print('=== 内联页卡片：纯白 → 半透明（与主界面其它页统一） ===')

rep('ui/air-inner.css',
    '.air-inner .stats-box,.air-inner .setting-group{margin:0;background:white;border:1px solid var(--air-line);',
    '.air-inner .stats-box,.air-inner .setting-group{margin:0;background:' + TRANSPARENT_CARD +
    ';border:1px solid rgba(255,255,255,.78);',
    'stats-box / setting-group')

rep('ui/air-inner.css',
    '.air-inner .stats-box{background:linear-gradient(125deg,#fff,#f9fbff)}',
    '.air-inner .stats-box{background:' + TRANSPARENT_CARD + '}',
    'stats-box 渐变覆盖')

rep('ui/air-inner.css',
    'background:#fff9ef;color:#ab884f',
    'background:rgba(255,249,239,.72);color:#ab884f',
    'alert 告警条')

rep('ui/air-inner.css',
    '.air-inner .power-buttons .btn{display:flex;align-items:flex-start;text-align:left;gap:17px;padding:26px;background:#fff;border:1px solid var(--air-line);',
    '.air-inner .power-buttons .btn{display:flex;align-items:flex-start;text-align:left;gap:17px;padding:26px;background:rgba(255,255,255,.55);border:1px solid rgba(255,255,255,.78);',
    '电源按钮卡')

t, crlf = load('ui/air-charge.css')
i = t.find('.air-charge-form-box')
seg = t[i:i+400]
if 'background: #ffffff' in seg:
    t2 = t[:i] + seg.replace('background: #ffffff', 'background: rgba(255,255,255,.5)', 1) + t[i+400:]
    save('ui/air-charge.css', t2, crlf)
    print('  ok  air-charge.css        form-box 白底 → 半透明')
else:
    print('  --  air-charge.css        form-box 未找到白底')

print()
print('=== 版本号 ===')
p = 'ui/index.html'
t = open(p, encoding='utf-8').read()
for a, b in [('air-inner.css?v=2.25', 'air-inner.css?v=2.26'), ('air-charge.css?v=2.3', 'air-charge.css?v=2.4')]:
    assert t.count(a) == 1, a
    t = t.replace(a, b, 1)
open(p, 'w', encoding='utf-8').write(t)
assert 'air-inner.css?v=2.26' in t
print('  ok  index.html 版本号已升')
