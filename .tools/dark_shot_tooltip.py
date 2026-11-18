# -*- coding: utf-8 -*-
"""强制弹出雷达图气泡（.radar-tooltip）并截图 + 量色，供用户确认「气泡」是不是它。只读（不改设备状态）。"""
import subprocess, json, io
from playwright.sync_api import sync_playwright
from PIL import Image

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18907
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

SHOW = r"""
() => {
  const tip = document.getElementById('radar-tooltip');
  if (!tip) return 'no tooltip element';
  tip.innerHTML = `
    <div class="radar-tip-header">
      <span class="radar-tip-ch">信道 36</span>
      <span class="radar-tip-count">共 3 个热点</span>
    </div>
    <div class="radar-tip-list">
      <div class="radar-tip-item"><span>TP-LINK_5G_A1B2</span><span class="radar-tip-rssi">-62 dBm</span></div>
      <div class="radar-tip-item"><span>ChinaNet-8fZk</span><span class="radar-tip-rssi">-74 dBm</span></div>
      <div class="radar-tip-item self"><span>test（本机）</span><span class="radar-tip-rssi">-38 dBm</span></div>
    </div>`;
  tip.style.display = 'block';
  document.body.appendChild(tip);
  tip.style.setProperty('position', 'fixed', 'important');
  tip.style.setProperty('left', '600px', 'important');
  tip.style.setProperty('top', '640px', 'important');
  tip.style.setProperty('transform', 'none', 'important');
  tip.style.setProperty('z-index', '99999', 'important');
  const r = tip.getBoundingClientRect();
  const g = sel => { const e = tip.querySelector(sel); return e ? getComputedStyle(e).color : 'n/a'; };
  const cs = getComputedStyle(tip);
  return {rect: `${Math.round(r.left)},${Math.round(r.top)} ${Math.round(r.width)}x${Math.round(r.height)}`,
          tipbg: cs.backgroundColor, tipcolor: cs.color, border: cs.borderColor, shadow: cs.boxShadow.slice(0, 46),
          ch: g('.radar-tip-ch'), count: g('.radar-tip-count'), item: g('.radar-tip-item'),
          rssi: g('.radar-tip-rssi'), self: g('.radar-tip-item.self')};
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
    r = pg.evaluate(SHOW)
    print('tooltip 位置:', r['rect'])
    print('  容器底:', r['tipbg'], ' 字:', r['tipcolor'], ' 边:', r['border'])
    print('  阴影:', r['shadow'])
    print('  内部字色 → 标题:', r['ch'], ' 计数:', r['count'], ' 条目:', r['item'], ' 信号:', r['rssi'], ' 本机:', r['self'])
    png = pg.screenshot()
    im = Image.open(io.BytesIO(png))
    im.save('.tools/tooltip_full.png')
    # 裁剪气泡周边并放大 2 倍
    x, y = [int(v) for v in r['rect'].split()[0].split(',')]
    w, h = [int(v) for v in r['rect'].split()[1].split('x')]
    box = im.crop((max(0,x-30), max(0,y-30), min(im.width, x+w+30), min(im.height, y+h+30)))
    box.resize((box.width*2, box.height*2), Image.LANCZOS).save('.tools/tooltip_zoom.png')
    print('\n截图 -> .tools/tooltip_full.png  放大 -> .tools/tooltip_zoom.png')
    b.close()
