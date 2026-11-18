# -*- coding: utf-8 -*-
"""验证：WiFi 页的确认已是自定义顶部提示条，不再是浏览器原生 confirm"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18999
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

with sync_playwright() as p:
    b = p.chromium.launch()
    for theme in ['dark', 'light']:
        ctx = b.new_context(viewport={'width': 1500, 'height': 1000}, extra_http_headers=HDR)
        ctx.add_init_script("localStorage.setItem('air-theme','%s');" % theme)
        pg = ctx.new_page()
        errs, native = [], []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('dialog', lambda d: (native.append(d.type), d.dismiss()))   # 原生 confirm 若还出现就会被记到
        pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
        pg.wait_for_timeout(2500)
        pg.evaluate("""() => { const a=document.querySelector('.nav-menu a[data-section=\\'usbmodeweb\\']'); if(a) a.click(); }""")
        pg.wait_for_timeout(5000)
        has = pg.evaluate("() => { const s=document.getElementById('channel-select'); return s ? s.value : null; }")
        print('[%s] channel-select 当前值: %s' % (theme, has))
        pg.evaluate("() => document.getElementById('apply-channel').click()")
        pg.wait_for_timeout(1200)
        print('[%s] 原生 confirm 次数: %d' % (theme, len(native)))
        print('[%s] 自定义确认条:' % theme, pg.evaluate("""() => {
            const c = document.querySelector('.confirmation.air-confirm');
            if (!c) return {missing: true};
            const r = c.getBoundingClientRect();
            const cs = getComputedStyle(c);
            const btn = c.querySelector('.dialog-confirm');
            return {shown: c.classList.contains('show'), opacity: cs.opacity,
                    title: (c.querySelector('h2')||{}).textContent,
                    confirmText: (btn||{}).textContent,
                    confirmBg: btn ? getComputedStyle(btn).backgroundColor : null,
                    rect: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)],
                    parent: c.parentElement.tagName};
        }"""))
        if theme == 'dark':
            pg.screenshot(path='.tools/wifi_confirm_dark.png', full_page=False)
        # 点取消 → 条消失、不应发出切换请求
        pg.evaluate("""() => { const c=document.querySelector('.confirmation.air-confirm'); if(c) c.querySelector('.dialog-cancel').click(); }""")
        pg.wait_for_timeout(700)
        print('[%s] 取消后是否还在:' % theme,
              pg.evaluate("() => !!document.querySelector('.confirmation.air-confirm.show')"))
        print('[%s] JS 报错:' % theme, errs if errs else '无')
        ctx.close()
    b.close()
