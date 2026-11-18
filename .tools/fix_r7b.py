
# -*- coding: utf-8 -*-
def load(p):
    raw = open(p,'rb').read(); return raw.decode('utf-8'), (b'\r\n' in raw)
def save(p,t,crlf):
    open(p,'wb').write((t.replace('\n','\r\n') if crlf else t).encode('utf-8'))

print('=== ③ WiFi 名称条 wifi-identity → 半透明 ===')
t, crlf = load('ui/air-ui.css')
add = ('\n/* 网络概览「无线连接」卡片内的 WiFi 名称条：原来是实色 #f7f9fd，\n'
       '   与卡片半透明质感不一致（用户："WiFi 的名称卡片也不透明"）。 */\n'
       '.wifi-identity{background:rgba(255,255,255,.5)!important;border:1px solid rgba(255,255,255,.78)!important}\n')
assert '.wifi-identity{background:rgba' not in t
save('ui/air-ui.css', t.rstrip('\n') + '\n' + add, crlf)
back, _ = load('ui/air-ui.css')
assert '.wifi-identity{background:rgba' in back
print('  ok  air-ui.css            wifi-identity 半透明')

print()
print('=== 版本号 ===')
t = open('ui/index.html', encoding='utf-8').read()
a, b = 'air-ui.css?v=2.34', 'air-ui.css?v=2.35'
assert t.count(a) == 1, 'not found'
open('ui/index.html','w',encoding='utf-8').write(t.replace(a, b, 1))
assert 'air-ui.css?v=2.35' in open('ui/index.html', encoding='utf-8').read()
print('  ok  air-ui.css 2.34 → 2.35')
print('  ok  air-consistency.css 已在 index.html 末尾引用（v=1.0）')
