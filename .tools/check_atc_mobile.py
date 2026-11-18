# -*- coding: utf-8 -*-
"""窄屏（手机视口）下 AT 控制台的渲染检查 + 截图"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18951
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, extra_http_headers=HDR,
                        is_mobile=True, has_touch=True)
    ctx.add_init_script("localStorage.setItem('air-theme','dark');")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
    if '/air-login' in pg.url:
        pg.fill('#username', creds['username']); pg.fill('#password', creds['password'])
        pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=45000)
    pg.wait_for_timeout(2500)
    pg.evaluate("""() => { const a = document.querySelector('.nav-menu a[data-section=\\'atweb\\']'); if (a) a.click(); }""")
    pg.wait_for_timeout(6000)
    print('横向溢出检查:', pg.evaluate("""() => {
        const doc = document.documentElement;
        const over = [];
        document.querySelectorAll('#atweb-section *').forEach(e => {
            const r = e.getBoundingClientRect();
            if (r.width > 0 && (r.right > doc.clientWidth + 2 || r.left < -2)) {
                over.push((e.className || e.tagName) + ' right=' + Math.round(r.right));
            }
        });
        return {scrollW: doc.scrollWidth, clientW: doc.clientWidth, overflow: over.slice(0, 6)};
    }"""))
    print('频段标签数:', pg.evaluate("() => document.querySelectorAll('.air-atc-chip').length"))
    print('JS 报错:', errs if errs else '无')
    pg.screenshot(path='.tools/atc_mobile_band.png', full_page=True)
    pg.evaluate("() => { document.querySelector('.air-atc-tab[data-atc-tab=\"debug\"]').click(); }")
    pg.wait_for_timeout(1500)
    pg.screenshot(path='.tools/atc_mobile_debug.png', full_page=True)
    b.close()
