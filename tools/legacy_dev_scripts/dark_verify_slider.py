# -*- coding: utf-8 -*-
"""像素级复核开关滑块：截图后采样每个滑块中心的真实颜色。只读。"""
import subprocess, json, io
from playwright.sync_api import sync_playwright
from PIL import Image

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18898
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

JS = r"""
() => {
  const out = [];
  document.querySelectorAll('input[type=checkbox]').forEach(inp => {
    const sl = inp.nextElementSibling;
    if (!sl || !/slider/.test(typeof sl.className === 'string' ? sl.className : '')) return;
    const host = inp.closest('section');
    if (host && host.hidden) return;
    const r = sl.getBoundingClientRect();
    if (r.width < 5 || r.top < 0 || r.bottom > window.innerHeight) return;
    // 取轨道左端（避开圆钮）中心点
    out.push({checked: inp.checked, disabled: inp.disabled,
              x: Math.round(r.left + 4), y: Math.round(r.top + r.height / 2),
              cx: Math.round(r.left + r.width - 4), cy: Math.round(r.top + r.height / 2)});
  });
  return out;
}
"""
SECTIONS = [('proxyweb', '代理'), ('chargeweb', '电池'), ('usbmodeweb', 'WiFi'), ('clashui', '系统设置')]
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
    for sec, name in SECTIONS:
        pg.evaluate("""(s)=>{const a=document.querySelector('.nav-menu a[data-section="'+s+'"]'); if(a) a.click();}""", sec)
        pg.wait_for_timeout(2000)
        items = pg.evaluate(JS)
        if not items:
            continue
        png = pg.screenshot()
        im = Image.open(io.BytesIO(png)).convert('RGB')
        print(f"\n--- {name} ({sec}) ---  视口 {im.size}")
        for it in items:
            left = im.getpixel((max(0, it['x']), it['y']))
            right = im.getpixel((max(0, it['cx']), it['cy']))
            st = 'ON ' if it['checked'] else 'off'
            print(f"  {st} 轨道左端像素={left}  轨道右端像素={right}   (圆钮应为近白)")
    b.close()
