# -*- coding: utf-8 -*-
import subprocess, json
ADB = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'
subprocess.run([ADB,'forward','tcp:18899','tcp:18080'],capture_output=True)
c = json.loads(subprocess.run([ADB,'shell','cat /home/root/admin-auth/credentials.json'],capture_output=True,text=True).stdout)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width':1440,'height':900}); pg = ctx.new_page()
    pg.goto('http://127.0.0.1:18899/', wait_until='load', timeout=45000)
    if '/air-login' in pg.url:
        pg.fill('#username', c['username']); pg.fill('#password', c['password'])
        pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=30000)
    pg.wait_for_timeout(2000)
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"terminalweb\"]');a&&a.click()}")
    pg.wait_for_timeout(6000)
    print(pg.evaluate("""() => {
      const f = document.getElementById('terminalweb');
      if (!f) return '找不到 iframe';
      const cs = getComputedStyle(f), r = f.getBoundingClientRect();
      const card = f.closest('.frame-card');
      return {overflow: cs.overflowY, scrolling: f.getAttribute('scrolling'),
              autoHeight: f.dataset.autoHeight || '(未设置)',
              w: Math.round(r.width), h: Math.round(r.height),
              cardOverflow: card ? getComputedStyle(card).overflow : null,
              src: f.getAttribute('src') || f.dataset.src};
    }"""))
    pg.screenshot(path='.tools/fixed_terminal.png')
    print('截图 .tools/fixed_terminal.png')
    b.close()
