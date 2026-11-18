
# -*- coding: utf-8 -*-
import re
def load(p):
    raw = open(p,'rb').read(); return raw.decode('utf-8'), (b'\r\n' in raw)
def save(p,t,crlf):
    open(p,'wb').write((t.replace('\n','\r\n') if crlf else t).encode('utf-8'))

# 电池卡片底色 → 与其内部「阈值行/统计项」完全同一个值（用户要求"字体下方的颜色跟旁边卡片的颜色一样"）
p = 'ui/air-charge.css'
t, crlf = load(p)
pat = r'\.air-charge-card \{([^}]*?)background:\s*linear-gradient\([^)]*\)[^;]*;'
m = re.search(pat, t, re.S)
assert m, '找不到 .air-charge-card 的背景'
t2, n = re.subn(pat,
    lambda mm: '.air-charge-card {' + mm.group(1) +
                'background: linear-gradient(160deg, rgba(255,255,255,.74), rgba(255,255,255,.5));',
    t, count=1)
assert n == 1
save(p, t2, crlf)
back, _ = load(p)
i = back.find('.air-charge-card {')
print('  ok  air-charge.css')
print('      ', re.sub(r'\s+', ' ', back[i:i+200])[:190])

p2 = 'ui/index.html'
t = open(p2, encoding='utf-8').read()
a, b = 'air-charge.css?v=2.5', 'air-charge.css?v=2.6'
assert t.count(a) == 1
open(p2,'w',encoding='utf-8').write(t.replace(a, b, 1))
print('  ok  index.html 版本号 2.5 → 2.6')
