
# -*- coding: utf-8 -*-
t = open('ui/index.html', encoding='utf-8').read()
a, b = 'air-consistency.css?v=1.0', 'air-consistency.css?v=1.1'
assert t.count(a) == 1
open('ui/index.html','w',encoding='utf-8').write(t.replace(a, b, 1))
assert 'air-consistency.css?v=1.1' in open('ui/index.html', encoding='utf-8').read()
print('ok  air-consistency.css 版本 1.0 → 1.1')
