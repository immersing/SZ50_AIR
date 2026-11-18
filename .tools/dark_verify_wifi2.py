# -*- coding: utf-8 -*-
"""WiFi 页最终验收：tab 两态、频段文字两态、滑块两态、脉冲圆点。只读（滑块两态仅改本地 DOM）。"""
import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18905
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

READ = r"""
() => {
  const g = sel => { const e = document.querySelector(sel); if (!e) return 'null';
    const cs = getComputedStyle(e);
    return cs.color + '  底=' + cs.backgroundColor + '  粗=' + cs.fontWeight; };
  const mi = document.querySelector('#switch-mode input');
  const ms = mi ? mi.nextElementSibling : null;
  const pulse = document.querySelector('#usbmodeweb-section .radar-badge-pulse');
  const pc = pulse ? getComputedStyle(pulse) : null;
  return {
    tab_off: g('#radar-tab-24g'), tab_on: g('#radar-tab-5g'),
    band_active: g('#usbmodeweb-section .mode-active-setting'),
    band_inactive: g('#usbmodeweb-section .mode-inactive-setting'),
    switch_track: ms ? getComputedStyle(ms).backgroundColor : 'null',
    switch_checked: mi ? mi.checked : 'null',
    pulse: pc ? (pc.backgroundColor + ' 光环=' + pc.boxShadow.slice(0, 34) + ' 动画=' + pc.animationName) : 'null'
  };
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
    r = pg.evaluate(READ)
    print('雷达频段 tab :')
    print('   未选中 2.4 GHz :', r['tab_off'])
    print('   选中   5 GHz   :', r['tab_on'])
    print('WiFi频段文字 :')
    print('   选中   :', r['band_active'])
    print('   未选中 :', r['band_inactive'])
    print(f"开关滑块 : checked={r['switch_checked']}  轨道={r['switch_track']}")
    print('（切到 2.4G 时的轨道色，另测）')
    print('脉冲圆点 :', r['pulse'])
    # 滑块两态（分步执行 + 等 transition 结束）
    for val, label in [('false', '关(2.4G)'), ('true', '开(5G)')]:
        pg.evaluate("() => { document.querySelector('#switch-mode input').checked = %s; }" % val)
        pg.wait_for_timeout(700)
        t = pg.evaluate("() => getComputedStyle(document.querySelector('#switch-mode input').nextElementSibling).backgroundColor")
        print(f"   滑块 {label:<10} 轨道={t}")
    b.close()
