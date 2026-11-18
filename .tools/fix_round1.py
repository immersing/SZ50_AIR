# -*- coding: utf-8 -*-
"""本轮真修复：
① 三个原厂页 window.onload → 动态注入可用的入口（折线图/数据/按钮事件本来全都没执行）
② 分界线：body 加 min-height:100vh + html 背景与 body 统一
"""
import sys

def load(p):
    raw = open(p, 'rb').read()
    return raw.decode('utf-8'), (b'\r\n' in raw)

def save(p, txt, crlf):
    d = txt.replace('\r\n', '\n')
    if crlf:
        d = d.replace('\n', '\r\n')
    open(p, 'wb').write(d.encode('utf-8'))

def rep(p, old, new, cnt=1, label=''):
    txt, crlf = load(p)
    flat = txt.replace('\r\n', '\n')
    o = old.replace('\r\n', '\n')
    n = flat.count(o)
    assert n == cnt, '!! %s  匹配 %d 次（期望 %d）' % (p, n, cnt)
    flat = flat.replace(o, new, cnt)
    save(p, flat, crlf)
    back = open(p, 'rb').read().decode('utf-8').replace('\r\n', '\n')
    assert new in back, '!! %s 回读校验失败' % p
    assert back.count(new) == cnt, '!! %s 回读数量不符' % p
    print('  ok  %-28s %s' % (p.replace('ui/', ''), label))

INIT_TAIL = ("        if (document.readyState === 'loading') { window.addEventListener('load', %s); } else { %s(); }")

print('=== ① 三个原厂页：window.onload → 注入即执行 ===')

rep('ui/air-page-sim.js',
"""        window.onload = function() {
            loadSimData();
            loadNetworkModeData();
            setupButtonEvents();
            initSpeedChart();
        };""",
"""        function airSimInit() {
            loadSimData();
            loadNetworkModeData();
            setupButtonEvents();
            initSpeedChart();
        }
""" + INIT_TAIL % ('airSimInit', 'airSimInit'),
label='sim 页入口（折线图+数据）')

rep('ui/air-page-wifi.js',
"""        window.onload = function() {
            startRealTimeRefresh();
            setupPasswordToggle();
            setupToggleEvents();
        };""",
"""        function airWifiInit() {
            startRealTimeRefresh();
            setupPasswordToggle();
            setupToggleEvents();
        }
""" + INIT_TAIL % ('airWifiInit', 'airWifiInit'),
label='wifi 页入口（数据+开关）')

rep('ui/air-page-liuliang.js',
"""        window.onload = function() {
            timerStartTime = Date.now();
            startAutoRefresh();
            loadStats();
            loadDailyChart();
        };""",
"""        function airLiuInit() {
            timerStartTime = Date.now();
            startAutoRefresh();
            loadStats();
            loadDailyChart();
        }
""" + INIT_TAIL % ('airLiuInit', 'airLiuInit'),
label='liuliang 页入口（数据+图表）')

print()
print('=== ② 分界线：html 与 body 背景统一 + body 撑满视口 ===')

rep('ui/air-ui.css',
    'body{background:radial-gradient(60% 50% at 12% 8%,#f4f8ff 0%,rgba(244,248,255,0) 70%),radial-gradient(55% 45% at 92% 88%,#f3eeff 0%,rgba(243,238,255,0) 70%),#eef2f8}',
    'body{background:radial-gradient(60% 50% at 12% 8%,#f4f8ff 0%,rgba(244,248,255,0) 70%),radial-gradient(55% 45% at 92% 88%,#f3eeff 0%,rgba(243,238,255,0) 70%),#eef2f8;min-height:100vh}',
    label='body min-height:100vh')

rep('ui/air-inner.css',
    'html{background:var(--air-canvas)}',
    'html{background:#eef2f8}',
    label='html 背景与 body 同色')

print()
print('=== ③ 版本号（击穿缓存） ===')
rep('ui/index.html', 'air-ui.css?v=2.30', 'air-ui.css?v=2.31', label='air-ui.css 2.30→2.31')
rep('ui/index.html', 'air-inner.css?v=2.24', 'air-inner.css?v=2.25', label='air-inner.css 2.24→2.25')
rep('ui/index.html', 'air-ui.js?v=2.19', 'air-ui.js?v=2.20', label='air-ui.js 2.19→2.20')
rep('ui/air-ui.js', 'air-page-sim.js?v=1.0', 'air-page-sim.js?v=1.1', label='sim.js 1.0→1.1')
rep('ui/air-ui.js', 'air-page-wifi.js?v=1.0', 'air-page-wifi.js?v=1.1', label='wifi.js 1.0→1.1')
rep('ui/air-ui.js', 'air-page-liuliang.js?v=1.0', 'air-page-liuliang.js?v=1.1', label='liuliang.js 1.0→1.1')

print()
print('全部替换完成，且逐条回读校验通过')
