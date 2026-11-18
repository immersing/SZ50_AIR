# -*- coding: utf-8 -*-
"""验证频域图恢复：读网关 radar 接口内容 + 界面实际渲染（频域图 SVG / AP 列表）。只读。"""
import subprocess, json, io
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18912
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

BASE = f'http://127.0.0.1:{PORT}'
import urllib.request, base64
auth = base64.b64encode(f'{U}:{P}'.encode()).decode()
req = urllib.request.Request(BASE + '/air-api/wifi/radar?force=1', headers={'Authorization': 'Basic ' + auth})
with urllib.request.urlopen(req, timeout=120) as r:
    d = json.loads(r.read().decode('utf-8'))
print('=== 网关 radar 接口 ===')
print(f"  发现热点        : {len(d.get('networks', []))} 个")
print(f"  当前            : 信道 {d.get('current_channel')} / {d.get('current_mode')} / {d.get('current_ssid')}")
print(f"  推荐信道        : 2.4G -> {d.get('best_channel_24g')} | 5G -> {d.get('best_channel_5g')}")
print(f"  评分条目        : 2.4G {len(d.get('scores_24g', []))} / 5G {len(d.get('scores_5g', []))}")

JS = r"""
() => {
  const rows = document.querySelectorAll('#radar-ap-list .radar-ap-item, #radar-ap-list li, #radar-ap-list > div');
  const svg = document.querySelector('.radar-chart-container svg') || document.querySelector('#radar-chart svg');
  return {
    apCountText: (document.getElementById('radar-ap-count') || {}).textContent || '',
    apRows: rows.length,
    svgPaths: svg ? svg.querySelectorAll('path').length : 0,
    svgCircles: svg ? svg.querySelectorAll('circle').length : 0,
    scanStatus: (document.getElementById('radar-scan-status') || {}).textContent || '',
    recommendText: (document.getElementById('radar-rec-channel') || {}).textContent || ''
  };
}
"""
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1600, 'height': 1200})
    ctx.add_init_script("localStorage.setItem('air-theme','dark');")
    pg = ctx.new_page()
    errors = []
    pg.on('pageerror', lambda e: errors.append(str(e)))
    pg.goto(BASE + '/', wait_until='load', timeout=40000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P); pg.click('.login-submit')
        pg.wait_for_load_state('load', timeout=40000)
    pg.wait_for_timeout(2500)
    pg.evaluate("""()=>{const a=document.querySelector('.nav-menu a[data-section="usbmodeweb"]'); if(a) a.click();}""")
    pg.wait_for_timeout(9000)   # 等雷达扫描完成
    r = pg.evaluate(JS)
    print('=== 界面实际渲染 ===')
    print(f"  AP 计数徽标     : {r['apCountText']}")
    print(f"  AP 列表条目     : {r['apRows']} 行")
    print(f"  频域图 SVG      : {r['svgPaths']} 条曲线 / {r['svgCircles']} 个点")
    print(f"  推荐信道显示    : {r['recommendText']}")
    print(f"  状态条文字      : {r['scanStatus'][:60]}")
    print(f"  JS 报错         : {errors if errors else '无'}")
    el = pg.query_selector('.setting-group.wifi-radar-card')
    if el:
        el.screenshot(path='.tools/radar_recovered.png')
        print('  雷达卡片截图    : .tools/radar_recovered.png')
    b.close()
