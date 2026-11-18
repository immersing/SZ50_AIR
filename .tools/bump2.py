
p = r'ui/index.html'
raw = open(p,'rb').read(); crlf = b'\r\n' in raw
t = raw.decode('utf-8').replace('\r\n','\n')
for old, new in [('air-page-sim.css?v=1.5','air-page-sim.css?v=1.6'),
                 ('air-page-wifi.css?v=1.4','air-page-wifi.css?v=1.5'),
                 ('air-page-liuliang.css?v=1.5','air-page-liuliang.css?v=1.6'),
                 ('air-trend.css?v=2.25','air-trend.css?v=2.26'),
                 ('air-system.css?v=1.7','air-system.css?v=1.8')]:
    assert t.count(old) == 1, '%s → %d 次' % (old, t.count(old))
    t = t.replace(old, new, 1)
open(p,'wb').write((t.replace('\n','\r\n') if crlf else t).encode('utf-8'))
back = open(p,'rb').read().decode('utf-8')
for v in ['air-page-sim.css?v=1.6','air-page-wifi.css?v=1.5','air-page-liuliang.css?v=1.6','air-trend.css?v=2.26','air-system.css?v=1.8']:
    assert v in back, v
print('版本号已更新并回读校验')
