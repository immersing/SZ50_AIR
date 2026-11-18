# -*- coding: utf-8 -*-
"""复现「2.4G → 5G 切频段出问题」：完整走 UI 路径点击一次，全程密集采样。
只做「点频段开关」这一个动作，其余全是观测。"""
import subprocess, json, time, urllib.request, os
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18920
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

# 用 HTTPBasicAuthHandler，避免手写 Authorization 头
pwd_mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
pwd_mgr.add_password(None, 'http://127.0.0.1:%d' % PORT, U, P)
opener = urllib.request.build_opener(urllib.request.HTTPBasicAuthHandler(pwd_mgr))


def api(path):
    t0 = time.time()
    try:
        with opener.open('http://127.0.0.1:%d%s' % (PORT, path), timeout=40) as r:
            return json.loads(r.read().decode('utf-8')), time.time() - t0
    except Exception as e:
        return {'error': str(e)[:70]}, time.time() - t0


def dev(cmd):
    return subprocess.run([ADB, 'shell', cmd], capture_output=True, text=True).stdout.strip()


DEVSTATE = 'echo carrier=$(cat /sys/class/net/wlan0/carrier) oper=$(cat /sys/class/net/wlan0/operstate); wpa_cli -i wlan0 status | grep -E "^(mode|freq)" | tr "\\n" " "'

READ = r"""
() => {
  const mi = document.querySelector('#switch-mode input');
  const wi = document.querySelector('#toggle-wifi input');
  const el = id => (document.getElementById(id) || {}).textContent || '';
  return {mc: mi ? mi.checked : null, md: mi ? mi.disabled : null,
          wc: wi ? wi.checked : null, wd: wi ? wi.disabled : null,
          band: el('wifi-mode-setting').trim(), ms: el('mode-status').trim(),
          toast: (document.querySelector('.toast.show') || {}).textContent || ''};
}
"""

d0, _ = api('/air-api/wifi/power')
print('=== 切换前 网关接口: %s' % json.dumps(d0, ensure_ascii=False))
print('    设备: %s' % dev(DEVSTATE))

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1600, 'height': 1000})
    ctx.add_init_script("localStorage.setItem('air-theme','dark');")
    pg = ctx.new_page()
    errs, reqs = [], []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('dialog', lambda d: (print('    [对话框] %s' % d.message[:70]), d.accept()))
    pg.on('response', lambda r: reqs.append((r.request.method, r.url.split(str(PORT))[-1], r.status))
          if ('/air-api/' in r.url or '/cgi-bin/' in r.url) else None)
    pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=40000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P); pg.click('.login-submit')
        pg.wait_for_load_state('load', timeout=40000)
    pg.wait_for_timeout(2500)
    pg.evaluate('()=>{const a=document.querySelector(".nav-menu a[data-section=\\"usbmodeweb\\"]"); if(a) a.click();}')
    pg.wait_for_timeout(11000)

    before = pg.evaluate(READ)
    print('\n=== 切换前 界面: 频段开关=%s band=%r WiFi开关=%s modeStatus=%r' %
          (before['mc'], before['band'], before['wc'], before['ms']))

    print('\n=== 点击频段开关（2.4G → 5G）===')
    t0 = time.time()
    try:
        pg.click('#switch-mode', timeout=6000)
    except Exception as e:
        print('   点击异常: %s' % str(e)[:100])
    reqs.clear()

    for i in range(60):                    # 采样 60 × 2s = 120 秒（DFS 的 CAC 最长约 60 秒）
        pg.wait_for_timeout(2000)
        s = pg.evaluate(READ)
        d, dt = api('/air-api/wifi/power')
        car = dev('cat /sys/class/net/wlan0/carrier').strip()
        print('  [%5.1fs] 界面: 频段开关=%s 禁用=%s | 指示=%s | WiFi=%s(禁用=%s) | 网关: mode=%s ch=%s enabled=%s (%.1fs) | carrier=%s'
              % (time.time() - t0, s['mc'], s['md'], s['band'], s['wc'], s['wd'],
                 d.get('mode'), d.get('channel'), d.get('enabled'), dt, car))
        if s['toast']:
            print('            toast: %s' % s['toast'][:70])
        if s['ms']:
            print('            modeStatus: %s' % s['ms'][:70])

    print('\n=== 期间请求 ===')
    for m, u, code in reqs:
        print('  %s %s -> %s' % (m, u, code))
    print('\n=== JS 报错 ===', errs if errs else '无')
    a = pg.evaluate(READ)
    print('=== 最终界面: 频段开关=%s 禁用=%s band=%r WiFi=%s' % (a['mc'], a['md'], a['band'], a['wc']))
    print('=== 最终设备: %s' % dev(DEVSTATE))
    d1, _ = api('/air-api/wifi/power')
    print('=== 最终接口: %s' % json.dumps(d1, ensure_ascii=False))
    b.close()
