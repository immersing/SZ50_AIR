
import os
p = r'ui/index.html'
raw = open(p,'rb').read(); crlf = b'\r\n' in raw
t = raw.decode('utf-8').replace('\r\n','\n')
for old, new in [('air-ui.css?v=2.31','air-ui.css?v=2.32'),
                 ('air-charge.css?v=2.2','air-charge.css?v=2.3'),
                 ('air-page-sim.css?v=1.4','air-page-sim.css?v=1.5'),
                 ('air-page-liuliang.css?v=1.4','air-page-liuliang.css?v=1.5')]:
    assert t.count(old) == 1, '%s 匹配 %d 次' % (old, t.count(old))
    t = t.replace(old, new, 1)
    print('  ok ', old, '->', new)
open(p,'wb').write((t.replace('\n','\r\n') if crlf else t).encode('utf-8'))
back = open(p,'rb').read().decode('utf-8')
for v in ['air-ui.css?v=2.32','air-charge.css?v=2.3','air-page-sim.css?v=1.5','air-page-liuliang.css?v=1.5']:
    assert v in back, v
print('回读校验通过')
