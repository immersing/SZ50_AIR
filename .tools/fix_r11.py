
# -*- coding: utf-8 -*-
def load(p):
    raw = open(p,'rb').read(); return raw.decode('utf-8'), (b'\r\n' in raw)
def save(p,t,crlf):
    open(p,'wb').write((t.replace('\n','\r\n') if crlf else t).encode('utf-8'))

print('=== ① 侧边栏「连接设备」换成小手机图标 ===')
p = 'ui/index.html'
t, crlf = load(p)
old_nav = '<a href="#devices" data-section="devices"><svg class="icon" aria-hidden="true"><use href="#i-wifi"/></svg><span>连接设备</span>'
new_nav = '<a href="#devices" data-section="devices"><svg class="icon" aria-hidden="true"><use href="#i-phone"/></svg><span>连接设备</span>'
assert t.count(old_nav) == 1, '导航锚点匹配 %d 次' % t.count(old_nav)
t = t.replace(old_nav, new_nav, 1)

# 在图标库里补一个手机 symbol（与其它图标同样的线框风格）
anchor = '<symbol id="i-tower"'
assert t.count(anchor) == 1
phone = ('<symbol id="i-phone" viewBox="0 0 24 24"><rect x="7" y="2.5" width="10" height="19" rx="2.6"/>'
         '<path d="M10.5 5.6h3"/><circle cx="12" cy="18.2" r=".75"/></symbol>')
t = t.replace(anchor, phone + anchor, 1)
save(p, t, crlf)
back, _ = load(p)
assert '<use href="#i-phone"/>' in back and 'id="i-phone"' in back
print('   ok  已加 i-phone symbol，并把「连接设备」的图标换成它')

print()
print('=== ② 消息提示框恢复居中（页级 id 选择器优先级高于全局导致的） ===')
p2 = 'ui/air-consistency.css'
t, crlf = load(p2)
add = ("\n/* ---------- ⑫ 消息提示框（toast）：恢复「顶部居中」 ----------\n"
       "   全局 air-inner.css 里的 .air-inner .toast 本来是 left:50% + translate(-50%) 居中的；\n"
       "   但上一轮为消除同名 id 冲突，把三个页的 .toast 改成了 #wifi-toast / #liu-toast / #toast，\n"
       "   id 选择器(1,0,0) 反过来压过了全局的 (0,2,0) —— 于是页级那套「全宽贴在顶上、左对齐」\n"
       "   的定位生效了，提示框整体靠左不再居中。这里按全局那套定位统一回来（只统一定位，\n"
       "   各页自己的成功/失败配色仍由各自的 #xxx-toast.error 等规则负责）。 */\n"
       ".air-inner .toast,\n"
       "#toast, #wifi-toast, #liu-toast {\n"
       "  position: fixed !important;\n"
       "  top: 12px !important;\n"
       "  left: 50% !important;\n"
       "  right: auto !important;\n"
       "  width: calc(100% - 32px) !important;\n"
       "  max-width: 520px !important;\n"
       "  transform: translate(-50%, -160%) !important;\n"
       "  border-radius: var(--ui-radius) !important;\n"
       "  padding: 12px 17px !important;\n"
       "  font-size: 12px !important;\n"
       "  box-sizing: border-box !important;\n"
       "  z-index: 10000 !important;\n"
       "}\n"
       "#toast.show, #wifi-toast.show, #liu-toast.show {\n"
       "  transform: translate(-50%, 0) !important;\n"
       "}\n")
assert '#wifi-toast, #liu-toast {\n  position: fixed' not in t
save(p2, t.rstrip('\n') + '\n' + add, crlf)
back, _ = load(p2)
assert 'transform: translate(-50%, -160%) !important;' in back
print('   ok  toast 定位已按「顶部居中」统一')

print()
print('=== 版本号 ===')
t = open('ui/index.html', encoding='utf-8').read()
for a, b in [('air-consistency.css?v=1.4','air-consistency.css?v=1.5'), ('air-ui.css?v=2.35','air-ui.css?v=2.36')]:
    if a in t:
        t = t.replace(a, b, 1); print('   ok  %s → %s' % (a.split('?')[0], b.split('?')[1]))
open('ui/index.html','w',encoding='utf-8').write(t)
