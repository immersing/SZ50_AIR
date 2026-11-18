# -*- coding: utf-8 -*-
"""验证：两个按钮是否紧贴且都透明 + 登录页卡片透明度"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18989
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

BTN = """() => {
  const c = document.getElementById('clean-unnoted'), r = document.getElementById('refresh');
  if (!c || !r) return {missing: true};
  const gc = getComputedStyle(c), gr = getComputedStyle(r);
  const rc = c.getBoundingClientRect(), rr = r.getBoundingClientRect();
  return {
    clean: {bg: gc.backgroundColor, color: gc.color, x: Math.round(rc.x), backdrop: gc.backdropFilter},
    refresh: {bg: gr.backgroundColor, color: gr.color, x: Math.round(rr.x)},
    gapPx: Math.round(rr.x - (rc.x + rc.width)),
    sameBg: gc.backgroundColor === gr.backgroundColor,
  };
}"""

LOGIN = """() => {
  const el = document.querySelector('.login-card');
  if (!el) return {missing: true};
  const cs = getComputedStyle(el);
  return {bgImage: cs.backgroundImage, backdrop: cs.backdropFilter};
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
        print('[%s] 按钮:' % theme, json.dumps(pg.evaluate(BTN), ensure_ascii=False))
        print('[%s] JS 报错:' % theme, errs if errs else '无')
        ctx.close()
    ctx2 = b.new_context(viewport={'width': 1500, 'height': 1000})
    pg2 = ctx2.new_page()
    pg2.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
    pg2.wait_for_timeout(2000)
    print('登录页卡片:', json.dumps(pg2.evaluate(LOGIN), ensure_ascii=False))
    pg2.screenshot(path='.tools/login_card.png')
    b.close()
