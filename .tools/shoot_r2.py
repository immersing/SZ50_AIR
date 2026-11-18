# -*- coding: utf-8 -*-
"""按用户这一轮反馈逐页截图（2560x1300，2K 屏等效）"""
import subprocess, json

ADB = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'
subprocess.run([ADB, 'forward', 'tcp:18899', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']
BASE = 'http://127.0.0.1:18899'

from playwright.sync_api import sync_playwright

SHOTS = [('dashboard', 'overview'), ('clashweb', 'sim'), ('usbmodeweb', 'wifi'),
         ('tfcweb', 'liuliang'), ('chargeweb', 'charge')]

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 2560, 'height': 1300})
    pg = ctx.new_page()
    pg.goto(BASE + '/', wait_until='load', timeout=45000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P)
        pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=30000)
    pg.wait_for_timeout(2500)
    for sec, tag in SHOTS:
        pg.evaluate("(s)=>{const a=document.querySelector('a[data-section=\"'+s+'\"]');if(a)a.click()}", sec)
        pg.wait_for_timeout(5500)
        pg.screenshot(path='.tools/r2_%s.png' % tag)
        # 顺带记页面总高，判断"一页看不完"
        h = pg.evaluate("()=>document.documentElement.scrollHeight")
        print('  %-10s 截图 .tools/r2_%s.png   页面总高 %s (视口 1300)' % (sec, tag, h))
    b.close()
