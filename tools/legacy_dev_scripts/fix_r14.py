
# -*- coding: utf-8 -*-
p = 'ui/air-bg.js'
raw = open(p,'rb').read(); crlf = b'\r\n' in raw
t = raw.decode('utf-8').replace('\r\n','\n')
lines = t.split('\n')

# 校验待删区域
assert lines[81].strip() == 'watchFps(now);', '调用点不对: %r' % lines[81]
assert '自适应降级' in lines[178], '降级块起始不对: %r' % lines[178]
assert 'function watchFps' in lines[180], '函数定义不对'
assert lines[192].strip() == '}', '降级块结束不对: %r' % lines[192]
assert 'requestAnimationFrame(frame);' in lines[176], '前一函数结尾不对: %r' % lines[176]

# 从后往前删：179~193 行(1-based) = index 178..192；再删第 82 行 = index 81
del lines[178:193]
del lines[81]
t2 = '\n'.join(lines)
assert 'watchFps' not in t2 and 'slowStreak' not in t2 and 'degraded' not in t2 and 'air-lite' not in t2
open(p,'wb').write((t2.replace('\n','\r\n') if crlf else t2).encode('utf-8'))
print('   ok  已删除自适应降级（不再自动减粒子）')

# 版本号
h = open('ui/index.html', encoding='utf-8').read()
import re
m = re.search(r'air-bg\.js\?v=([\d.]+)', h)
print('   air-bg.js 当前版本引用:', m.group(0) if m else '未引用')
if m:
    old, new = m.group(0), 'air-bg.js?v=' + str(float(m.group(1)) + 0.1).rstrip('0').rstrip('.')
    h = h.replace(old, new, 1)
    open('ui/index.html','w',encoding='utf-8').write(h)
    print('   ok  %s → %s' % (old, new))
