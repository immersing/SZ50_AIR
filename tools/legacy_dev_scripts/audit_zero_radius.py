# -*- coding: utf-8 -*-
"""列出 radius=0 且带背景色的可见元素（确认它们是无须圆角的表格/分割类元素）"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18985
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

JS = """() => {
  const SKIP = ['HTML','BODY','MAIN','HEADER','SECTION','ARTICLE','UL','LI','FORM','SVG','CANVAS','SCRIPT','STYLE'];
  const out = [];
  for (const el of document.querySelectorAll('*')) {
    const r = el.getBoundingClientRect();
    if (r.width < 8 || r.height < 8) continue;
    const cs = getComputedStyle(el);
    if (cs.borderTopLeftRadius !== '0px') continue;
    const bg = cs.backgroundColor;
    if (bg === 'rgba(0, 0, 0, 0)' || bg === 'transparent') continue;
    if (SKIP.includes(el.tagName)) continue;
    const cls = (typeof el.className === 'string') ? el.className : '';
    out.push({tag: el.tagName, cls: cls.slice(0, 34), bg: bg,
              w: Math.round(r.width), h: Math.round(r.height)});
  }
  return out.slice(0, 30);
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1500, 'height': 1000}, extra_http_headers=HDR)
    ctx.add_init_script("localStorage.setItem('air-theme','light');")
    pg = ctx.new_page()
    pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
    pg.wait_for_timeout(2500)
    seen = {}
    for sec in ['dashboard', 'monitor', 'devices', 'proxyweb', 'chargeweb',
                'clashweb', 'usbmodeweb', 'tfcweb', 'atweb', 'clashui']:
        pg.evaluate("() => { const a=document.querySelector('.nav-menu a[data-section=\"%s\"]'); if(a) a.click(); }" % sec)
        pg.wait_for_timeout(3000)
        for it in pg.evaluate(JS):
            k = it['tag'] + '|' + it['cls']
            if k not in seen:
                it['page'] = sec
                seen[k] = it
    print('radius=0 且带背景的元素：%d 种' % len(seen))
    for it in list(seen.values())[:18]:
        print('  [%-9s] %-8s %-34s bg=%-22s %dx%d' %
              (it['page'], it['tag'], it['cls'], it['bg'], it['w'], it['h']))
    b.close()
