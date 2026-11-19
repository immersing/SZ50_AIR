
# -*- coding: utf-8 -*-
def load(p):
    raw = open(p,'rb').read(); return raw.decode('utf-8'), (b'\r\n' in raw)
def save(p,t,crlf):
    open(p,'wb').write((t.replace('\n','\r\n') if crlf else t).encode('utf-8'))
def rep(p, old, new, label):
    t, crlf = load(p)
    o = old.replace('\r\n','\n'); nw = new.replace('\r\n','\n')
    c = t.count(o)
    assert c == 1, '!! %s 匹配 %d 次: %r' % (p, c, o[:70])
    save(p, t.replace(o, nw, 1), crlf)
    back, _ = load(p); assert nw in back, '!! %s 回读失败' % p
    print('  ok  %-20s %s' % (p.replace('ui/',''), label))

print('=== ① 修正上一轮的误伤：.device-details 规则限定到 <details> 标签 ===')
rep('ui/air-ui.css',
    '.device-details{display:block!important}\n'
    '.device-details>summary{display:flex!important;align-items:center;justify-content:space-between;width:100%!important}\n'
    '.device-details>.info-table{width:100%!important;text-align:left!important;margin:0!important}',
    'details.device-details{display:block!important}\n'
    'details.device-details>summary{display:flex!important;align-items:center;justify-content:space-between;width:100%!important}\n'
    'details.device-details>.info-table{width:100%!important;text-align:left!important;margin:0!important}\n'
    '/* ⚠️ 只限定 details 标签：div.device-details 是连接设备页 JS 生成的三列网格，\n'
    '   上一版没限定标签，把「IPv4 地址 / 在线时长 / 最后在线」从一行改成了竖排。 */',
    '限定 details 标签')

print()
print('=== ② 「速率与配额」模块 → 半透明 ===')
rep('ui/air-devices.css',
    '.limits-panel{margin:0 16px 12px;padding:12px 14px;background:var(--blue-soft);border-radius:10px}',
    '.limits-panel{margin:0 16px 12px;padding:12px 14px;background:rgba(237,243,255,.66);border:1px solid rgba(255,255,255,.7);border-radius:10px}',
    'limits-panel 半透明')

print()
print('=== ③ 电池页：阈值行 / 统计项 的底色与卡片统一（.68 → .74） ===')
rep('ui/air-inner.css',
    '.air-inner .air-charge-field-row,.air-inner .air-charge-stat-item,.air-inner .parsed-details{ background:linear-gradient(160deg,rgba(255,255,255,.68),rgba(255,255,255,.5))!important;',
    '.air-inner .air-charge-field-row,.air-inner .air-charge-stat-item,.air-inner .parsed-details{ background:linear-gradient(160deg,rgba(255,255,255,.74),rgba(255,255,255,.5))!important;',
    '与卡片同色 (.74)')

print()
print('=== 版本号 ===')
t = open('ui/index.html', encoding='utf-8').read()
for a, b in [('air-ui.css?v=2.33','air-ui.css?v=2.34'), ('air-inner.css?v=2.26','air-inner.css?v=2.27'),
             ('air-devices.css?v=2.2','air-devices.css?v=2.3')]:
    assert t.count(a) == 1, a
    t = t.replace(a, b, 1)
open('ui/index.html','w',encoding='utf-8').write(t)
print('  ok  index.html 版本号已升')
