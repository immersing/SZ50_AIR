# -*- coding: utf-8 -*-
"""确认雷达卡片里各个条状/块状元素的身份（按坐标问 DOM）。只读。"""
import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18904
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']
JS = r"""
(pts) => {
  const desc = el => { if(!el) return 'null'; let s=el.tagName.toLowerCase(); if(el.id) s+='#'+el.id;
    const cl=(typeof el.className==='string')?el.className.trim().split(/\s+/).filter(Boolean):[];
    if(cl.length) s+='.'+cl.slice(0,3).join('.'); return s; };
  const out = [];
  for (const [x,y] of pts) {
    const el = document.elementFromPoint(x,y);
    if (!el) { out.push({x,y,el:'null'}); continue; }
    const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    out.push({x, y, el: desc(el), rect: `${Math.round(r.left)},${Math.round(r.top)} ${Math.round(r.width)}x${Math.round(r.height)}`,
      bg: cs.backgroundColor, bi: (cs.backgroundImage||'').slice(0,34), border: cs.border.slice(0,34),
      radius: cs.borderRadius, shadow: cs.boxShadow.slice(0,44), color: cs.color,
      text: (el.textContent||'').trim().slice(0,34)});
  }
  return out;
}
"""
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1600, 'height': 1000})
    ctx.add_init_script("localStorage.setItem('air-theme','dark');")
    pg = ctx.new_page()
    pg.goto(f'http://127.0.0.1:{PORT}/', wait_until='load', timeout=40000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P); pg.click('.login-submit')
        pg.wait_for_load_state('load', timeout=40000)
    pg.wait_for_timeout(2500)
    pg.evaluate("""()=>{const a=document.querySelector('.nav-menu a[data-section="usbmodeweb"]'); if(a) a.click();}""")
    pg.wait_for_timeout(3000)
    pts = [[310, 688], [900, 740], [900, 730], [900, 700], [700, 660], [1150, 660], [900, 900], [330, 660]]
    for it in pg.evaluate(JS, pts):
        print(f"({it['x']},{it['y']}) -> {it['el']}  [{it['rect']}]")
        print(f"    bg={it['bg']} bi={it['bi']} border={it['border']} r={it['radius']}")
        print(f"    shadow={it['shadow']}  color={it['color']}  text=\"{it['text']}\"")
    b.close()
