# -*- coding: utf-8 -*-
"""验证：清理按钮与刷新按钮的间距、字色主次"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18991
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

JS = """() => {
  const c = document.getElementById('clean-unnoted'), r = document.getElementById('refresh');
  if (!c || !r) return {missing: true};
  const gc = getComputedStyle(c), gr = getComputedStyle(r);
  const rc = c.getBoundingClientRect(), rr = r.getBoundingClientRect();
  return {
    clean: {text: c.textContent, color: gc.color, marginRight: gc.marginRight, x: Math.round(rc.x), w: Math.round(rc.width)},
    refresh: {text: r.textContent.trim(), color: gr.color, x: Math.round(rr.x)},
    gapPx: Math.round(rr.x - (rc.x + rc.width)),
  };
}"""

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
        print('[%s]' % theme, json.dumps(pg.evaluate(JS), ensure_ascii=False))
        if theme == 'light':
            pg.screenshot(path='.tools/devices_toolbar.png', full_page=False)
        print('[%s] JS 报错:' % theme, errs if errs else '无')
        ctx.close()
    b.close()
