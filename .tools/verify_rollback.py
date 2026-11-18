# -*- coding: utf-8 -*-
"""验证回退：颜色/不透明度都回到「改按钮间距之前」的状态"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18980
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

JS = """(sel) => {
  const el = document.querySelector(sel);
  if (!el) return {missing: true};
  const cs = getComputedStyle(el);
  return {bg: cs.backgroundColor, radius: cs.borderTopLeftRadius, color: cs.color};
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1500, 'height': 1000}, extra_http_headers=HDR)
    ctx.add_init_script("localStorage.setItem('air-theme','light');")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
    pg.wait_for_timeout(2500)
    plan = [('devices', ['.save-button', '#refresh', '#clean-unnoted']),
            ('proxyweb', ['.primary-button', '.action-button']),
            ('monitor', ['#monitor-refresh'])]
    for sec, sels in plan:
        pg.evaluate("() => { const a=document.querySelector('.nav-menu a[data-section=\"%s\"]'); if(a) a.click(); }" % sec)
        pg.wait_for_timeout(3200)
        for sel in sels:
            r = pg.evaluate(JS, sel)
            print('  [%-9s] %-17s %s' % (sec, sel,
                  '没有' if r.get('missing') else 'bg=%-24s r=%-6s color=%s' % (r['bg'], r['radius'], r['color'])))
    print('  JS 报错:', errs if errs else '无')
    ctx.close()
    ctx2 = b.new_context(viewport={'width': 1280, 'height': 900})
    pg2 = ctx2.new_page()
    pg2.goto('http://127.0.0.1:%d/air-login' % PORT, wait_until='load', timeout=45000)
    pg2.wait_for_timeout(2200)
    for sel in ['.login-submit', '.login-card', '#username', '.visitor-enter']:
        r = pg2.evaluate(JS, sel)
        print('  [%-9s] %-17s %s' % ('登录页', sel,
              '没有' if r.get('missing') else 'bg=%-26s r=%-6s color=%s' % (r['bg'][:26], r['radius'], r['color'])))
    b.close()
