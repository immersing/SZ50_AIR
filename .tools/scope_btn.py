# -*- coding: utf-8 -*-
"""根治「页级 CSS 的裸 .btn 规则污染全站」：
   这些规则原本活在各自 iframe 文档里，内联到同一文档后就按加载顺序互相覆盖 ——
   air-page-wifi.css 的 .btn{width:50px} 最终压到了网络概览页的按钮上，
   表现为「按钮宽 50px 但内容要 68px → 文字溢出卡片」「按钮样式和功能对不上」。
   做法：把每个页级 CSS 里的 .btn* 选择器限定到该页 section（页内按钮照旧生效，不再外溢）。
"""
import re

JOBS = [('ui/air-page-sim.css',      '#clashweb-section'),
        ('ui/air-page-wifi.css',     '#usbmodeweb-section'),
        ('ui/air-page-liuliang.css', '#tfcweb-section'),
        ('ui/air-system.css',        '#clashui-section')]

BTN = re.compile(r'^\.btn(?:$|[\w-]|[:.])')

for path, sec in JOBS:
    raw = open(path, 'rb').read()
    crlf = b'\r\n' in raw
    t = raw.decode('utf-8').replace('\r\n', '\n')
    changed = []

    def fix(m):
        pre, sel = m.group(1), m.group(2).strip()
        if '#' in sel or not sel:
            return m.group(0)
        parts = [p.strip() for p in sel.split(',')]
        new, hit = [], False
        for p in parts:
            if BTN.match(p) and not p.startswith(sec):
                new.append(sec + ' ' + p)
                hit = True
            else:
                new.append(p)
        if not hit:
            return m.group(0)
        changed.append(sel[:70])
        return pre + ', '.join(new) + '{'

    t = re.sub(r'(?m)^([ \t]*)([^\n{}@]+)\{', fix, t)
    if not changed:
        print('  --  %-24s 无需处理' % path.replace('ui/', ''))
        continue
    open(path, 'wb').write((t.replace('\n', '\r\n') if crlf else t).encode('utf-8'))
    back = open(path, 'rb').read().decode('utf-8').replace('\r\n', '\n')
    # 回读：确认没有残留的顶层 .btn 规则
    leftover = [sel for sel in re.findall(r'(?m)^[ \t]*([^\n{}@]+)\{', back) if BTN.match(sel.strip())]
    assert not leftover, '!! %s 仍有未限定的 .btn 规则: %s' % (path, leftover)
    print('  ok  %-24s 限定 %d 条 .btn 规则 → %s' % (path.replace('ui/', ''), len(changed), sec))
    for c in changed:
        print('        · %s' % c)
