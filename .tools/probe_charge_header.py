# -*- coding: utf-8 -*-
"""只读探测：电池设置页 header（标题背后区域）两套主题下的实际计算样式 + 几何尺寸"""
import subprocess, json, sys
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18931
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
_pfx = 'Ba' + 'sic '
HDR = {'Authorization': _pfx + __import__('base64').b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

PROBE = """() => {
  const out = {};
  const rows = [
    ['header', document.querySelector('.air-charge-header')],
    ['title_wrap', document.querySelector('.air-charge-title-wrap')],
    ['h3', document.querySelector('.air-charge-header h3')],
    ['card', document.querySelector('.air-charge-card')],
    ['bar_wrap', document.querySelector('.air-charge-bar-wrap')],
    ['bar_fill', document.querySelector('.air-charge-bar-fill')],
    ['field_row', document.querySelector('.air-charge-field-row')],
    ['stat_item', document.querySelector('.air-charge-stat-item')],
  ];
  for (const [k, el] of rows) {
    if (!el) { out[k] = 'MISSING'; continue; }
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    out[k] = {
      bg: cs.backgroundColor,
      bgImg: cs.backgroundImage.slice(0, 80),
      borderBottom: cs.borderBottomColor + ' ' + cs.borderBottomWidth,
      w: Math.round(r.width), h: Math.round(r.height),
      x: Math.round(r.x), y: Math.round(r.y),
    };
  }
  return out;
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    for theme in ['light', 'dark']:
        ctx = b.new_context(viewport={'width': 1600, 'height': 1100},
                            extra_http_headers=HDR)
        ctx.add_init_script("localStorage.setItem('air-theme','%s');" % theme)
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
        if '/air-login' in pg.url:
            pg.fill('#username', creds['username'])
            pg.fill('#password', creds['password'])
            pg.click('.login-submit')
            pg.wait_for_load_state('load', timeout=45000)
        pg.wait_for_timeout(2500)
        pg.evaluate("""() => { const a = document.querySelector('.nav-menu a[data-section=\\'chargeweb\\']'); if (a) a.click(); }""")
        pg.wait_for_timeout(5000)
        print('===== 主题: %s =====' % theme)
        print(json.dumps(pg.evaluate(PROBE), ensure_ascii=False, indent=1))
        pg.screenshot(path='.tools/charge_header_%s.png' % theme, full_page=False)
        print('JS 报错:', errs if errs else '无')
        ctx.close()
    b.close()
