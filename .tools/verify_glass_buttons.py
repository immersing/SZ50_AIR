# -*- coding: utf-8 -*-
"""验证：各页「实底」按钮是否已变透明玻璃"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18988
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

BG = """(sel) => {
  const el = document.querySelector(sel);
  if (!el) return {missing: true};
  const cs = getComputedStyle(el);
  return {sel, bg: cs.backgroundColor, color: cs.color,
          border: cs.borderTopColor, backdrop: (cs.backdropFilter || '').slice(0, 24)};
}"""

PAGES = [
    ('dashboard', ['.icon-button', '.btn', '.btn.primary']),
    ('monitor', ['#monitor-refresh']),
    ('proxyweb', ['.action-button', '.secondary-button', '.primary-button']),
    ('devices', ['#refresh', '#clean-unnoted']),
]

with sync_playwright() as p:
    b = p.chromium.launch()
    for theme in ['light', 'dark']:
        print('======== %s ========' % theme)
        ctx = b.new_context(viewport={'width': 1500, 'height': 1000}, extra_http_headers=HDR)
        ctx.add_init_script("localStorage.setItem('air-theme','%s');" % theme)
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
        pg.wait_for_timeout(2500)
        for section, sels in PAGES:
            pg.evaluate("() => { const a=document.querySelector('.nav-menu a[data-section=\\'%s\\']'); if(a) a.click(); }" % section)
            pg.wait_for_timeout(3500)
            for sel in sels:
                r = pg.evaluate(BG, sel)
                print('  %-22s %s' % (sel, json.dumps(r, ensure_ascii=False)))
        print('  JS 报错:', errs if errs else '无')
        ctx.close()
    b.close()
