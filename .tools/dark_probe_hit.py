# -*- coding: utf-8 -*-
"""定位亮块：按坐标问 DOM 是谁。只读。"""
import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18894
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

JS = r"""
(pts) => {
  const desc = el => { if(!el) return 'null'; let s=el.tagName.toLowerCase(); if(el.id) s+='#'+el.id;
    const cl=(typeof el.className==='string')?el.className.trim().split(/\s+/).filter(Boolean):[];
    if(cl.length) s+='.'+cl.slice(0,4).join('.'); return s; };
  const out = [];
  for (const [x,y] of pts) {
    const el = document.elementFromPoint(x, y);
    if (!el) { out.push({x,y,el:'null'}); continue; }
    const cs = getComputedStyle(el);
    const chain = [];
    let n = el;
    while (n && n.tagName !== 'HTML') {
      const c = getComputedStyle(n);
      chain.push(desc(n) + ' [' + c.backgroundColor + ' | ' + (c.backgroundImage||'').slice(0,40) + ']');
      n = n.parentElement;
    }
    out.push({x, y, el: desc(el), color: cs.color, bg: cs.backgroundColor,
              rect: JSON.stringify(el.getBoundingClientRect()), chain: chain.slice(0,7),
              text: (el.textContent||'').trim().slice(0,30)});
  }
  return {out, scroll: window.scrollY, docH: document.documentElement.scrollHeight};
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
    pg.evaluate("""()=>{const a=document.querySelector('.nav-menu a[data-section="tfcweb"]'); if(a) a.click();}""")
    pg.wait_for_timeout(3000)
    r = pg.evaluate(JS, [[300, 380], [900, 380], [300, 620], [900, 620], [1200, 380], [300, 200]])
    print('scrollY =', r['scroll'], ' docH =', r['docH'])
    for it in r['out']:
        print(f"\n--- 点 ({it['x']},{it['y']}) -> {it['el']}  text={it['text']}")
        print(f"    color={it.get('color')} bg={it.get('bg')} rect={it.get('rect')}")
        for c in it.get('chain', []):
            print('      ^', c[:130])
    b.close()
