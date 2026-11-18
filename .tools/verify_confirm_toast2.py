# -*- coding: utf-8 -*-
"""纯验证：确认条是否顶部居中滑入（改完搬 body 后复验）"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18998
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

DUMP = """(sel) => {
  const el = document.querySelector(sel);
  if (!el) return {missing: true};
  const cs = getComputedStyle(el);
  const r = el.getBoundingClientRect();
  return {parent: el.parentElement ? el.parentElement.tagName : null,
    transform: cs.transform, opacity: cs.opacity, visibility: cs.visibility,
    radius: cs.borderRadius, shadow: cs.boxShadow.slice(0, 40), padding: cs.padding,
    rect: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]};
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1500, 'height': 1000}, extra_http_headers=HDR)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
    pg.wait_for_timeout(2500)
    pg.evaluate("""() => { const a=document.querySelector('.nav-menu a[data-section=\\'clashui\\']'); if(a) a.click(); }""")
    pg.wait_for_timeout(3000)
    print('视口宽:', pg.evaluate("() => document.documentElement.clientWidth"))
    print('隐藏态:', json.dumps(pg.evaluate(DUMP, '#confirmation'), ensure_ascii=False))
    pg.evaluate("() => window.showConfirmation('reboot')")
    pg.wait_for_timeout(900)
    print('显示态:', json.dumps(pg.evaluate(DUMP, '#confirmation'), ensure_ascii=False))
    print('标题:', pg.evaluate("() => document.getElementById('dialog-title').textContent"))
    pg.screenshot(path='.tools/sys_confirm_toast.png', full_page=False)
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(700)
    print('ESC 后:', pg.evaluate("() => getComputedStyle(document.getElementById('confirmation')).opacity"))
    # 退出登录入口也走同一个条
    pg.evaluate("() => window.showLogoutConfirm && window.showLogoutConfirm()")
    pg.wait_for_timeout(900)
    print('退出登录条:', pg.evaluate("() => document.getElementById('dialog-title').textContent"),
          '| 按钮:', pg.evaluate("() => document.getElementById('dialog-confirm').textContent"))
    pg.evaluate("() => window.hideConfirmation && window.hideConfirmation()")
    print('JS 报错:', errs if errs else '无')
    b.close()
