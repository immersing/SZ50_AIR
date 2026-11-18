# -*- coding: utf-8 -*-
"""验证前端：清理按钮 + 设备标题显示"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18992
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

with sync_playwright() as p:
    b = p.chromium.launch()
    for theme in ['light', 'dark']:
        ctx = b.new_context(viewport={'width': 1500, 'height': 1000}, extra_http_headers=HDR)
        ctx.add_init_script("localStorage.setItem('air-theme','%s');" % theme)
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
        pg.wait_for_timeout(2500)
        pg.evaluate("""() => { const a=document.querySelector('.nav-menu a[data-section=\\'devices\\']'); if(a) a.click(); }""")
        pg.wait_for_timeout(4000)
        print('[%s] 清理按钮:' % theme, pg.evaluate("""() => {
            const b = document.getElementById('clean-unnoted');
            if (!b) return {missing: true};
            const r = b.getBoundingClientRect();
            return {text: b.textContent, cls: b.className, visible: r.width > 0,
                    rect: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]};
        }"""))
        print('[%s] 设备卡片标题:' % theme, pg.evaluate(
            "() => Array.from(document.querySelectorAll('.device-card h2')).map(h => h.textContent)"))
        print('[%s] 工具栏按钮顺序:' % theme, pg.evaluate(
            "() => Array.from(document.querySelectorAll('.devices-toolbar button')).map(b => b.textContent.trim())"))
        if theme == 'light':
            pg.screenshot(path='.tools/devices_clean_button.png', full_page=False)
        print('[%s] JS 报错:' % theme, errs if errs else '无')
        ctx.close()
    b.close()
