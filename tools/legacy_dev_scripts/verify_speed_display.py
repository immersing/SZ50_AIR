# -*- coding: utf-8 -*-
"""验证测速卡片显示：值应为 MB/s（原始 Mbps ÷ 8），不是直接把 Mbps 贴个 MB/s"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18990
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

with sync_playwright() as p:
    b = p.chromium.launch()
    for theme in ['dark', 'light']:
        ctx = b.new_context(viewport={'width': 1500, 'height': 1100}, extra_http_headers=HDR)
        ctx.add_init_script("localStorage.setItem('air-theme','%s');" % theme)
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
        if '/air-login' in pg.url:
            pg.fill('#username', creds['username']); pg.fill('#password', creds['password'])
            pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=45000)
        pg.wait_for_timeout(2500)
        pg.evaluate("""() => { const a = document.querySelector('.nav-menu a[data-section=\\'atweb\\']'); if (a) a.click(); }""")
        pg.wait_for_timeout(4000)
        pg.evaluate("""() => { document.querySelector('.air-atc-tab[data-atc-tab="speed"]').click(); }""")
        pg.wait_for_timeout(3000)
        print('主题', theme, '->', pg.evaluate("""() => {
            const api = fetch('/air-api/speedtest', {cache:'no-store'}).then(r => r.json());
            return {
                uiDown: document.getElementById('atc-sp-down').textContent,
                uiUp: document.getElementById('atc-sp-up').textContent,
                uiLat: document.getElementById('atc-sp-lat').textContent,
                uiState: document.getElementById('atc-speed-state').textContent,
            };
        }"""))
        pg.screenshot(path='.tools/atc_speed_%s.png' % theme, full_page=False)
        print('   JS 报错:', errs if errs else '无')
        ctx.close()
    b.close()

# 直接读接口原始值做对照
import urllib.request
pwd_mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
pwd_mgr.add_password(None, 'http://127.0.0.1:%d' % PORT, creds['username'], creds['password'])
opener = urllib.request.build_opener(urllib.request.HTTPBasicAuthHandler(pwd_mgr))
with opener.open('http://127.0.0.1:%d/air-api/speedtest' % PORT, timeout=30) as r:
    d = json.loads(r.read().decode())
print('\n接口原始值: download_mbps=%s upload_mbps=%s latency_ms=%s' % (d['download_mbps'], d['upload_mbps'], d['latency_ms']))
if d.get('download_mbps'):
    print('换算成 MB/s 应为: %.2f / %.2f' % (d['download_mbps'] / 8, (d['upload_mbps'] or 0) / 8))
