
# -*- coding: utf-8 -*-
import re
def load(p):
    raw = open(p,'rb').read(); return raw.decode('utf-8'), (b'\r\n' in raw)
def save(p,t,crlf):
    open(p,'wb').write((t.replace('\n','\r\n') if crlf else t).encode('utf-8'))

# ③ 电池页 field-row / stat-item / parsed-details：底色 .68 → .74（与卡片一致）
p = 'ui/air-inner.css'
t, crlf = load(p)
pat = r'(\.air-inner \.air-charge-field-row[^{]*\{[^}]*?)rgba\(255,\s*255,\s*255,\s*\.68\)'
t2, n = re.subn(pat, lambda m: m.group(0).replace('.68', '.74'), t)
assert n == 1, '匹配 %d 次' % n
save(p, t2, crlf)
back, _ = load(p)
assert 'rgba(255,255,255,.74)' in back or 'rgba(255, 255, 255, .74)' in back, '回读失败'
# 确认这条规则里的值已变
i = back.find('.air-charge-field-row')
print('  ok  air-inner.css        阈值行/统计项底色 → .74')
print('      规则现在:', re.sub(r'\s+', ' ', back[i:i+230])[:200])

print()
print('=== 版本号 ===')
t = open('ui/index.html', encoding='utf-8').read()
done = []
for a, b in [('air-ui.css?v=2.33','air-ui.css?v=2.34'), ('air-inner.css?v=2.26','air-inner.css?v=2.27'),
             ('air-devices.css?v=2.2','air-devices.css?v=2.3')]:
    if a in t:
        t = t.replace(a, b, 1); done.append(a.split('?')[0])
    elif b in t:
        done.append(a.split('?')[0] + '(已是新版)')
    else:
        raise AssertionError('找不到 ' + a)
open('ui/index.html','w',encoding='utf-8').write(t)
back = open('ui/index.html', encoding='utf-8').read()
for v in ['air-ui.css?v=2.34','air-inner.css?v=2.27','air-devices.css?v=2.3']:
    assert v in back, v
print('  ok  版本号：', ', '.join(done))
