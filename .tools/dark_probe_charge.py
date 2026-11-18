# -*- coding: utf-8 -*-
"""查充电页那条红字元素的真实选择器。只读。"""
import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18895
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']
JS = r"""
() => {
  const path = el => { const o=[]; let n=el;
    while(n && n.tagName!=='BODY'){ let s=n.tagName.toLowerCase();
      if(n.id) s+='#'+n.id;
      if(typeof n.className==='string' && n.className.trim()) s+='.'+n.className.trim().split(/\s+/).join('.');
      o.unshift(s); n=n.parentElement; } return o.join(' > '); };
  const out=[];
  document.querySelectorAll('#chargeweb-section *, #devices-section *').forEach(el=>{
    if(el.children.length) return;
    const t=(el.textContent||'').trim(); if(!t) return;
    const c=getComputedStyle(el).color;
    const m=/rgba?\((\d+), (\d+), (\d+)/.exec(c); if(!m) return;
    const [r,g,b]=[+m[1],+m[2],+m[3]];
    if (r>150 && g<120 && b<160 && r-g>60) out.push({where: el.closest('#chargeweb-section')?'charge':'devices',
        path: path(el).slice(-160), color: c, text: t.slice(0,26)});
  });
  return out.slice(0,10);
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
    for sec in ['chargeweb', 'devices']:
        pg.evaluate("""(s)=>{const a=document.querySelector('.nav-menu a[data-section="'+s+'"]'); if(a) a.click();}""", sec)
        pg.wait_for_timeout(2500)
    for it in pg.evaluate(JS):
        print(f"[{it['where']}] {it['color']}  {it['text']}")
        print(f"    {it['path']}")
    b.close()
