# -*- coding: utf-8 -*-
"""定位流量管理页深色下的亮块。只读。"""
import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18893
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

JS = r"""
() => {
  const rel = c => { const f=v=>{v/=255; return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4)};
    return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); };
  const toRGB = s => { const m=/rgba?\(([^)]+)\)/.exec(s||''); if(!m) return null;
    const p=m[1].split(',').map(Number); return {r:p[0],g:p[1],b:p[2],a:(p[3]===undefined?1:p[3])}; };
  const desc = el => { let s=el.tagName.toLowerCase(); if(el.id) s+='#'+el.id;
    const cl=(typeof el.className==='string')?el.className.trim().split(/\s+/).filter(Boolean):[];
    if(cl.length) s+='.'+cl.slice(0,3).join('.'); return s; };
  const out = [];
  document.querySelectorAll('#tfcweb-section *').forEach(el=>{
    const r = el.getBoundingClientRect();
    if (r.width < 250 || r.height < 40) return;
    const cs = getComputedStyle(el);
    const bg = toRGB(cs.backgroundColor);
    const L = (bg && bg.a > 0.5) ? rel(bg) : -1;
    const bi = cs.backgroundImage && cs.backgroundImage !== 'none' ? cs.backgroundImage.slice(0,60) : '';
    if (L > 0.2 || /rgb\(2[0-9][0-9]/.test(bi)) {
      out.push({sel: desc(el), y: Math.round(r.top), h: Math.round(r.height), w: Math.round(r.width),
                bg: cs.backgroundColor, L: +L.toFixed(3), bi, txt: (el.textContent||'').trim().slice(0,20)});
    }
  });
  // 另外：svg 内部元素
  const svgs = [];
  document.querySelectorAll('#tfcweb-section svg *').forEach(el=>{
    const f = el.getAttribute('fill');
    if (f && /^#(f|e|d|c)/i.test(f)) svgs.push({tag: el.tagName, fill: f, stroke: el.getAttribute('stroke')});
  });
  return {out, svgsPreview: svgs.slice(0,6)};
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
    r = pg.evaluate(JS)
    print('=== 亮底元素(有效背景 L>0.2 或渐变含亮色) ===')
    for it in r['out'][:25]:
        print(f"  y={it['y']:>5} h={it['h']:>4} w={it['w']:>5} L={it['L']:>6}  {it['sel'][:46]:<46} bg={it['bg']:<22} {it['bi'][:40]}")
    print('=== SVG 内亮色属性 ===', r['svgsPreview'])
    b.close()
