
# -*- coding: utf-8 -*-
p = r'ui/air-page-liuliang.css'
raw = open(p,'rb').read(); crlf = b'\r\n' in raw
t = raw.decode('utf-8').replace('\r\n','\n')
old = """.charts-unified-grid {
            display: flex;
            flex-direction: column;
            gap: 14px;
            margin-top: 10px;
        }"""
new = """.charts-unified-grid {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 14px;
            margin-top: 10px;
        }"""
assert t.count(old) == 1, '匹配 %d 次' % t.count(old)
t = t.replace(old, new, 1)
open(p,'wb').write((t.replace('\n','\r\n') if crlf else t).encode('utf-8'))
back = open(p,'rb').read().decode('utf-8').replace('\r\n','\n')
assert new in back
print('ok  两个图表改为两列并列')
