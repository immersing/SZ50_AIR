# -*- coding: utf-8 -*-
"""分步验证滑块两态（改状态与读样式分两次执行，避免同帧读到旧值）。只读。"""
import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18903
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

READ = r"""
() => {
  const mi = document.querySelector('#switch-mode input');
  const ms = mi.nextElementSibling;
  return {checked: mi.checked,
          checkedMatch: ms.matches('input:checked + .toggle-slider'),
          track: getComputedStyle(ms).backgroundColor,
          knob: getComputedStyle(ms, '::before').backgroundColor};
}
"""
SET = "() => { const mi = document.querySelector('#switch-mode input'); mi.checked = %s; return mi.checked; }"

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
    for val, label in [('false', '关闭（2.4G 态）'), ('true', '开启（5G 态）')]:
        pg.evaluate(SET % val)                 # 第一次：只改状态
        pg.wait_for_timeout(700)               # 等 transition(.25s) 跑完，别读中间值
        r = pg.evaluate(READ)                  # 第二次：只读
        print(f"  {label:<14} checked={str(r['checked']):<5} 伪类匹配={str(r['checkedMatch']):<5} 轨道={r['track']:<22} 圆钮={r['knob']}")
    b.close()
