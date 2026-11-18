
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

print('=== ① index.html 最后加载统一规范 ===')
rep('ui/index.html',
    '<link rel="stylesheet" href="/air-wifi-radar.css?v=2.27">',
    '<link rel="stylesheet" href="/air-wifi-radar.css?v=2.27"><link rel="stylesheet" href="/air-consistency.css?v=1.0">',
    '接入 air-consistency.css')

print()
print('=== ② 电池页四行：padding / 对齐统一 ===')
print('     （第一行 12px 14px、后三行 14px 0 → 统一成 12px 14px）')
rep('ui/air-charge.css',
    '.air-charge-field-row { display: flex; justify-content: space-between; align-items: center; padding: 14px 0;',
    '.air-charge-field-row { display: flex; justify-content: space-between; align-items: center; padding: 12px 14px;',
    'field-row padding 统一')

print()
print('=== ③ WiFi 名称那块（wifi-identity）→ 半透明 ===')
t, crlf = load('ui/air-ui.css')
add = ('\n/* 网络概览「无线连接」卡片内的 WiFi 名称条：原来是实色 #f7f9fd，\n'
       '   与卡片的半透明质感不一致（用户："WiFi 的名称卡片也不透明"）。 */\n'
       '.wifi-identity{background:rgba(255,255,255,.5)!important;border:1px solid rgba(255,255,255,.78)!important}\n')
assert '.wifi-identity{background:rgba' not in t
t = t.rstrip('\n') + '\n' + add
save('ui/air-ui.css', t, crlf)
back, _ = load('ui/air-ui.css')
assert '.wifi-identity{background:rgba' in back
print('  ok  air-ui.css            wifi-identity 半透明')

print()
print('=== 版本号 ===')
t = open('ui/index.html', encoding='utf-8').read()
a, b = 'air-ui.css?v=2.34', 'air-ui.css?v=2.35'
assert t.count(a) == 1
open('ui/index.html','w',encoding='utf-8').write(t.replace(a, b, 1))
print('  ok  air-ui.css 2.34 → 2.35')
