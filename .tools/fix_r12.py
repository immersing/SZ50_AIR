
# -*- coding: utf-8 -*-
def load(p):
    raw = open(p,'rb').read(); return raw.decode('utf-8'), (b'\r\n' in raw)
def save(p,t,crlf):
    open(p,'wb').write((t.replace('\n','\r\n') if crlf else t).encode('utf-8'))

print('=== 修 toast 不居中的真正根因 ===')
p = 'ui/air-ui.css'
t, crlf = load(p)
old = '@keyframes airSectionEnter{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}'
new = ('@keyframes airSectionEnter{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}'
       '/* to 帧必须写 none：写成 translateY(0) 配合 fill:both 会永久留下一个 transform，\n'
       '   使 section 成为 containing block —— 里面的 position:fixed（消息提示框）就改成相对\n'
       '   这个 section 定位，不再相对视口，表现为「提示框不居中」。 */')
assert t.count(old) == 1, '关键帧锚点匹配 %d 次' % t.count(old)
save(p, t.replace(old, new, 1), crlf)
back, _ = load(p)
assert 'to{opacity:1;transform:none}' in back
print('   ok  airSectionEnter 的 to 帧：translateY(0) → none')

print()
print('=== 版本号 ===')
t = open('ui/index.html', encoding='utf-8').read()
a, b = 'air-ui.css?v=2.36', 'air-ui.css?v=2.37'
assert t.count(a) == 1
open('ui/index.html','w',encoding='utf-8').write(t.replace(a, b, 1))
print('   ok  air-ui.css 2.36 → 2.37')
