# -*- coding: utf-8 -*-
"""查剩余问题元素的实际 DOM 结构（给 CSS 定选择器用）。只读。"""
import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18891
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

JS = r"""
() => {
  const path = el => { const out=[]; let n=el;
    while(n && n.tagName!=='BODY'){ let s=n.tagName.toLowerCase();
      if(n.id) s+='#'+n.id;
      if(n.className && typeof n.className==='string') s+='.'+n.className.trim().split(/\s+/).join('.');
      out.unshift(s); n=n.parentElement; } return out.join(' > '); };
  const res = {};
  // 1. atcommand 里含 IMEI 的 div
  const ac = [];
  document.querySelectorAll('#atcommand-section *').forEach(el=>{
    if(['DIV','SPAN','LABEL','P'].includes(el.tagName) && el.children.length===0){
      const t=(el.textContent||'').trim();
      if(t.includes('IMEI') || t.includes('串号')){
        const cs=getComputedStyle(el);
        ac.push({path:path(el), color:cs.color, text:t.slice(0,20)});
      }
    }
  });
  res.atcommand = ac.slice(0,6);
  // 2. clashweb 速率徽标
  const cb = [];
  document.querySelectorAll('#clashweb-section *').forEach(el=>{
    const cl = (typeof el.className==='string')?el.className:'';
    if(/badge-(label|num|arrow|tag)/.test(cl)){
      const cs=getComputedStyle(el);
      cb.push({path:path(el), cls:cl, color:cs.color, text:(el.textContent||'').trim().slice(0,12)});
    }
  });
  res.badges = cb.slice(0,12);
  // 3. devices 页 role/stats 里剩余低对比度元素（文字色暗 + 深底）
  const dv = [];
  document.querySelectorAll('#devices-section *').forEach(el=>{
    if(el.children.length) return;
    const t=(el.textContent||'').trim(); if(!t) return;
    const cs=getComputedStyle(el);
    const m=/rgba?\((\d+), (\d+), (\d+)/.exec(cs.color); if(!m) return;
    const [r,g,b]=[+m[1],+m[2],+m[3]];
    const L=0.2126*(r/255)+0.7152*(g/255)+0.0722*(b/255);
    if(L<0.45) dv.push({path:path(el), color:cs.color, text:t.slice(0,18)});
  });
  res.devices = dv.slice(0,12);
  return res;
}
"""
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.add_init_script("localStorage.setItem('air-theme','dark');")
    pg = ctx.new_page()
    pg.goto(f'http://127.0.0.1:{PORT}/', wait_until='load', timeout=40000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P); pg.click('.login-submit')
        pg.wait_for_load_state('load', timeout=40000)
    pg.wait_for_timeout(2500)
    for sec in ['atcommand', 'clashweb', 'devices']:
        pg.evaluate("""(s)=>{const a=document.querySelector('.nav-menu a[data-section="'+s+'"]'); if(a) a.click();}""", sec)
        pg.wait_for_timeout(2500)
    r = pg.evaluate(JS)
    for k, v in r.items():
        print(f"\n===== {k} =====")
        for it in v:
            print(' ', json.dumps(it, ensure_ascii=False)[:220])
    b.close()
