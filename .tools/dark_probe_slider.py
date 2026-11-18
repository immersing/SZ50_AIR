# -*- coding: utf-8 -*-
"""实测深色模式下各类开关滑块的两态颜色（逐页切换，只读可见元素）。只读。"""
import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18897
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

JS = r"""
() => {
  const out = [];
  document.querySelectorAll('input[type=checkbox]').forEach(inp => {
    const sl = inp.nextElementSibling;
    if (!sl || !/slider/.test(typeof sl.className === 'string' ? sl.className : '')) return;
    const r = sl.getBoundingClientRect();
    const host = inp.closest('section');
    if (host && host.hidden) return;
    if (r.width < 5) return;
    const cs = getComputedStyle(sl);
    const before = getComputedStyle(sl, '::before');
    out.push({cls: sl.className, checked: inp.checked, disabled: inp.disabled,
              track: cs.backgroundColor, knob: before.backgroundColor,
              cx: Math.round(r.left + r.width - 6), cy: Math.round(r.top + r.height / 2),
              cl: (inp.closest('.udp-policy-row, .control-group, .switch-container, .device-proxy-ctrl, .air-charge-switch') || {}).textContent ?
                  (inp.closest('.udp-policy-row, .control-group, .switch-container, .device-proxy-ctrl, .air-charge-switch').textContent || '').trim().slice(0, 16) : ''});
  });
  return {list: out, scrollY: window.scrollY};
}
"""
SECTIONS = ['clashui', 'proxyweb', 'chargeweb', 'usbmodeweb', 'tfcweb', 'devices']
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
    for sec in SECTIONS:
        pg.evaluate("""(s)=>{const a=document.querySelector('.nav-menu a[data-section="'+s+'"]'); if(a) a.click();}""", sec)
        pg.wait_for_timeout(1800)
        r = pg.evaluate(JS)
        items = r['list']
        if items:
            print(f"\n--- {sec} ---")
        for it in items:
            st = 'ON ' if it['checked'] else 'off'
            dis = ' disabled' if it['disabled'] else ''
            print(f"  {st}{dis:<9} {str(it['cls'])[:22]:<22} 轨道={it['track']:<26} 圆钮={it['knob']:<22} 开关名={it['cl'][:14]}")
    b.close()
