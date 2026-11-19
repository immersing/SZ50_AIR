# -*- coding: utf-8 -*-
"""验证 WiFi 页三处修复：频段文字两态、雷达 tab 两态、开关在 2.4G/5G 下的两态。
只在本地 DOM 改状态（不点按钮、不发请求），不改变设备。只读。"""
import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18900
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

JS = r"""
() => {
  const out = {};
  const col = sel => { const e = document.querySelector(sel); if(!e) return 'null';
    const cs = getComputedStyle(e); return cs.color + ' | bg=' + cs.backgroundColor + ' | weight=' + cs.fontWeight; };
  out.mode_active = col('#usbmodeweb-section .mode-active-setting');
  out.mode_inactive = col('#usbmodeweb-section .mode-inactive-setting');
  out.tab24 = col('#radar-tab-24g');
  out.tab5g = col('#radar-tab-5g');
  // 开关两态
  const mi = document.querySelector('#switch-mode input');
  const ms = mi ? mi.nextElementSibling : null;
  out.switch_now = mi ? (mi.checked ? 'ON' : 'off') + ' 轨道=' + getComputedStyle(ms).backgroundColor : 'null';
  return out;
}
"""
JS_SIM = r"""
(which) => {
  // 只改本地 DOM 状态来模拟 2.4G / 5G，不触发任何请求
  const box = document.getElementById('wifi-mode-setting');
  const mi = document.querySelector('#switch-mode input');
  if (which === '24g') {
    if (box) box.innerHTML = '<span class="mode-active-setting">2.4G</span><span class="mode-inactive-setting">/5G</span>';
    if (mi) mi.checked = false;
  } else {
    if (box) box.innerHTML = '<span class="mode-inactive-setting">2.4G</span><span class="mode-active-setting">/5G</span>';
    if (mi) mi.checked = true;
  }
  const col = sel => { const e = document.querySelector(sel); if(!e) return 'null';
    const cs = getComputedStyle(e); return cs.color + ' | bg=' + cs.backgroundColor + ' | weight=' + cs.fontWeight; };
  const ms = mi ? mi.nextElementSibling : null;
  return {
    active: col('#usbmodeweb-section .mode-active-setting'),
    inactive: col('#usbmodeweb-section .mode-inactive-setting'),
    switchTrack: ms ? getComputedStyle(ms).backgroundColor : 'null',
    switchOn: mi ? mi.checked : 'null'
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
    r = pg.evaluate(JS)
    print('=== 雷达频段 tab（WPA/信道 那行的切换） ===')
    print('  未选中 2.4GHz :', r['tab24'])
    print('  选中   5 GHz  :', r['tab5g'])
    print('=== 当前实际状态 ===')
    print('  频段行文字(active)  :', r['mode_active'])
    print('  频段行文字(inactive):', r['mode_inactive'])
    print('  开关:', r['switch_now'])
    print('\n=== 模拟切到 2.4G（仅改本地 DOM） ===')
    a = pg.evaluate(JS_SIM, '24g')
    print('  选中文字 :', a['active'])
    print('  未选中文字:', a['inactive'])
    print('  开关状态 :', a['switchOn'], '  轨道色 =', a['switchTrack'])
    print('\n=== 模拟切回 5G ===')
    c = pg.evaluate(JS_SIM, '5g')
    print('  选中文字 :', c['active'])
    print('  未选中文字:', c['inactive'])
    print('  开关状态 :', c['switchOn'], '  轨道色 =', c['switchTrack'])
    b.close()
