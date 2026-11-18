# -*- coding: utf-8 -*-
"""深色模式截图（给用户做观感对照）。只读。"""
import subprocess, json, os
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18892
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']
PAGES = [('dashboard', '概览'), ('proxyweb', '代理'), ('usbmodeweb', 'WiFi'), ('devices', '设备'),
         ('tfcweb', '流量'), ('chargeweb', '电池')]
os.makedirs('.tools/dark_shots', exist_ok=True)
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
    for sec, name in PAGES:
        pg.evaluate("""(s)=>{const a=document.querySelector('.nav-menu a[data-section="'+s+'"]'); if(a) a.click();}""", sec)
        pg.wait_for_timeout(2500)
        pg.screenshot(path=f'.tools/dark_shots/dark_{sec}.png', full_page=True)
        print('shot', sec, name)
    b.close()
