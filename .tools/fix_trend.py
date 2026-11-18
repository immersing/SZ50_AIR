
p = r'ui/air-trend.css'
raw = open(p,'rb').read(); crlf = b'\r\n' in raw
t = raw.decode('utf-8').replace('\r\n','\n')
old = '.connection-banner.compact{padding:16px 20px;min-height:0;background:#fff;border:1px solid #e5eaf2;'
new = '.connection-banner.compact{padding:16px 20px;min-height:0;background:linear-gradient(105deg,rgba(237,243,255,.7),rgba(240,245,255,.52) 64%,rgba(233,240,255,.66));border:1px solid rgba(255,255,255,.8);'
assert t.count(old) == 1, '匹配 %d 次' % t.count(old)
t = t.replace(old, new, 1)
open(p,'wb').write((t.replace('\n','\r\n') if crlf else t).encode('utf-8'))
assert new in open(p,'rb').read().decode('utf-8')
print('ok  air-trend.css  .connection-banner.compact 纯白 → 半透明')
