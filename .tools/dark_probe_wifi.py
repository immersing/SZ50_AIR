# -*- coding: utf-8 -*-
"""WiFi 设置页深色模式侦察：频段选择、开关两态、雷达 tab、以及那个「气泡」元素。只读。"""
import subprocess, json, io
from playwright.sync_api import sync_playwright
from PIL import Image

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18899
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

JS_CTRL = r"""
() => {
  const desc = el => { let s=el.tagName.toLowerCase(); if(el.id) s+='#'+el.id;
    const cl=(typeof el.className==='string')?el.className.trim().split(/\s+/).filter(Boolean):[];
    if(cl.length) s+='.'+cl.slice(0,3).join('.'); return s; };
  const info = el => { const cs=getComputedStyle(el); return {sel:desc(el), text:(el.textContent||'').trim().slice(0,14),
    color:cs.color, bg:cs.backgroundColor, bi:(cs.backgroundImage||'').slice(0,44), border:cs.borderColor,
    shadow:(cs.boxShadow||'').slice(0,40), opacity:cs.opacity, disabled:!!el.disabled,
    cls:(typeof el.className==='string')?el.className:''}; };
  const out = {toggles:[], buttons:[], tabs:[], bubbles:[]};
  document.querySelectorAll('#usbmodeweb-section input[type=checkbox]').forEach(inp=>{
    const row = inp.closest('.control-group, .switch-container, .form-group') || inp.parentElement;
    const sl = inp.nextElementSibling;
    out.toggles.push({row: (row.textContent||'').trim().slice(0,20), checked: inp.checked, disabled: inp.disabled,
      track: sl ? getComputedStyle(sl).backgroundColor : 'n/a'});
  });
  document.querySelectorAll('#usbmodeweb-section .button-group .btn, #usbmodeweb-section .button-group button').forEach(b=>out.buttons.push(info(b)));
  document.querySelectorAll('#usbmodeweb-section [class*=band] *, #usbmodeweb-section [class*=mode-]').forEach(el=>{
    if (el.children.length===0 && (el.textContent||'').trim()) out.tabs.push(info(el));
  });
  // 气泡特征：小尺寸 + 圆角 + 阴影/边框 + 半透明彩底
  document.querySelectorAll('#usbmodeweb-section *').forEach(el=>{
    const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
    if (r.width>4 && r.width<420 && r.height>4 && r.height<70 && cs.boxShadow!=='none'){
      out.bubbles.push({sel:desc(el), w:Math.round(r.width), h:Math.round(r.height), x:Math.round(r.left), y:Math.round(r.top),
        radius:cs.borderRadius, bg:cs.backgroundColor, bi:(cs.backgroundImage||'').slice(0,30), shadow:cs.boxShadow.slice(0,46),
        border:cs.border.slice(0,30), text:(el.textContent||'').trim().slice(0,18)});
    }
  });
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
    r = pg.evaluate(JS_CTRL)
    print('=== 开关 ===')
    for it in r['toggles']:
        print(f"  {'ON ' if it['checked'] else 'off'}{' disabled' if it['disabled'] else ''}  {it['row'][:22]:<22} 轨道={it['track']}")
    print('=== 按钮组 ===')
    for it in r['buttons']:
        print(f"  {it['text'][:12]:<12} color={it['color']:<22} bg={it['bg']:<24} border={it['border'][:22]:<22} {it['cls'][:30]}")
    print('=== 频段/mode 相关 ===')
    seen=set()
    for it in r['tabs']:
        k=it['sel']+it['color']
        if k in seen: continue
        seen.add(k)
        print(f"  {it['sel'][:34]:<34} \"{it['text'][:10]}\" color={it['color']:<22} bg={it['bg']:<22} bi={it['bi'][:26]}")
    print('=== 带阴影的小元素（疑似「气泡」） ===')
    for it in r['bubbles'][:14]:
        print(f"  {it['sel'][:30]:<30} {it['w']}x{it['h']} @({it['x']},{it['y']}) r={it['radius'][:8]} bg={it['bg'][:22]} bi={it['bi'][:22]}")
        print(f"       shadow={it['shadow']}  border={it['border']}  text=\"{it['text']}\"")
    png = pg.screenshot()
    Image.open(io.BytesIO(png)).save('.tools/wifi_dark_now.png')
    print('\n截图 -> .tools/wifi_dark_now.png')
    b.close()
