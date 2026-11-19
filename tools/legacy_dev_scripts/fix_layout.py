# -*- coding: utf-8 -*-
"""布局统一：三个原厂页的容器从「1120px + 两列网格」改为「1340px + 单列」
   —— 与主界面其它页（.content-wrapper 1340px、整行卡片）保持一致，
   同时满足「网速折线图/信道雷达与频域图谱各自独占一行」。纯 CSS，不动 DOM。
"""
import io

APPEND = ("\n/* 布局统一（2026-09-23）：卡片铺满主内容区、每张独占一行。\n"
          "   原来被 .air-inner .container 的 1120px + 两列网格压住，2K 屏下卡片只占主内容区约四分之一宽。 */\n"
          "%s{max-width:1340px;grid-template-columns:minmax(0,1fr)}\n")

FILES = [
    ('ui/air-page-sim.css', '#clashweb-section .container'),
    ('ui/air-page-wifi.css', '#usbmodeweb-section .container'),
    ('ui/air-page-liuliang.css', '#tfcweb-section .container'),
]

for path, sel in FILES:
    raw = open(path, 'rb').read()
    crlf = b'\r\n' in raw
    txt = raw.decode('utf-8').replace('\r\n', '\n')
    assert sel not in txt, '!! %s 已经加过了' % path
    txt = txt.rstrip('\n') + '\n' + APPEND % sel
    out = txt.replace('\n', '\r\n') if crlf else txt
    open(path, 'wb').write(out.encode('utf-8'))
    back = open(path, 'rb').read().decode('utf-8').replace('\r\n', '\n')
    assert (sel in back) and ('max-width:1340px' in back), '!! %s 回读失败' % path
    print('  ok  %-26s 追加 %s  (%d 字节)' % (path.replace('ui/', ''), sel.split()[0], len(back)))


def rep(p, old, new):
    raw = open(p, 'rb').read()
    crlf = b'\r\n' in raw
    t = raw.decode('utf-8').replace('\r\n', '\n')
    assert t.count(old) == 1, '!! %s 匹配 %d 次' % (p, t.count(old))
    t = t.replace(old, new, 1)
    out = t.replace('\n', '\r\n') if crlf else t
    open(p, 'wb').write(out.encode('utf-8'))
    b = open(p, 'rb').read().decode('utf-8').replace('\r\n', '\n')
    assert new in b, '!! %s 回读失败' % p
    print('  ok  %-26s %s → %s' % (p.replace('ui/', ''), old, new))

print()
print('=== 版本号 ===')
rep('ui/index.html', 'air-page-sim.css?v=1.2', 'air-page-sim.css?v=1.3')
rep('ui/index.html', 'air-page-wifi.css?v=1.2', 'air-page-wifi.css?v=1.3')
rep('ui/index.html', 'air-page-liuliang.css?v=1.2', 'air-page-liuliang.css?v=1.3')
print('\n完成')
