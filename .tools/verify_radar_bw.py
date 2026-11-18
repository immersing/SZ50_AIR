# -*- coding: utf-8 -*-
"""验证本机热点带宽随频段变化：2.4G 应为 40MHz。顺带截频域图。只读。"""
import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18914
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

JS = r"""
() => {
  const tags = Array.from(document.querySelectorAll('#radar-ap-list .radar-ap-bw-tag')).map(e => e.textContent.trim());
  const rows = Array.from(document.querySelectorAll('#radar-ap-list .radar-ap-item'));
  const first = rows.length ? rows[0].textContent.replace(/\s+/g, ' ').trim().slice(0, 72) : '(无行)';
  const rd = window.radarData || {};
  // 本机带宽标签的 title 里带说明，可直接读出来核对
  const firstTag = document.querySelector('#radar-ap-list .radar-ap-bw-tag');
  // 频谱里各峰的可见宽度（self 峰排第一）
  const svg = document.querySelector('#radar-chart svg') || document.querySelector('.radar-chart-container svg');
  let widths = [];
  if (svg) {
    widths = Array.from(svg.querySelectorAll('path')).map(p => {
      try { const b = p.getBBox(); return Math.round(b.width); } catch (e) { return -1; }
    }).filter(w => w > 0).sort((a, b) => b - a).slice(0, 4);
  }
  return {
    cur: `${rd.current_channel} / ${rd.current_mode} / ${rd.current_freq}MHz`,
    selfBwTag: firstTag ? firstTag.textContent.trim() : 'n/a',
    bwTagsTop: tags.slice(0, 5),
    firstRow: first,
    widestCurvesPx: widths
  };
}
"""
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1600, 'height': 1200})
    ctx.add_init_script("localStorage.setItem('air-theme','dark');")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(f'http://127.0.0.1:{PORT}/', wait_until='load', timeout=40000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P); pg.click('.login-submit')
        pg.wait_for_load_state('load', timeout=40000)
    pg.wait_for_timeout(2500)
    pg.evaluate("""()=>{const a=document.querySelector('.nav-menu a[data-section="usbmodeweb"]'); if(a) a.click();}""")
    pg.wait_for_timeout(12000)
    r = pg.evaluate(JS)
    print('当前射频      :', r['cur'])
    print('本机带宽标签  :', r['selfBwTag'], '   (2.4G 应为 40M)')
    print('列表带宽标签  :', r['bwTagsTop'])
    print('列表第一行    :', r['firstRow'])
    print('频谱最宽曲线  :', r['widestCurvesPx'], 'px')
    print('JS 报错       :', errs if errs else '无')
    el = pg.query_selector('.setting-group.wifi-radar-card')
    if el:
        el.screenshot(path='.tools/radar_2g_40m.png')
        print('截图          : .tools/radar_2g_40m.png')
    b.close()
