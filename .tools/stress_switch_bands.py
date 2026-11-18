# -*- coding: utf-8 -*-
"""频段切换稳定性压力测试：多轮 2.4G ↔ 5G 往返切换，每轮记录目标信道、热点恢复耗时、界面状态。
只做「点频段开关」这一个动作，其余全是观测。"""
import subprocess, json, time, urllib.request
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18921
ROUNDS = 4
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

pwd_mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
pwd_mgr.add_password(None, 'http://127.0.0.1:%d' % PORT, U, P)
opener = urllib.request.build_opener(urllib.request.HTTPBasicAuthHandler(pwd_mgr))


def api(path, timeout=40):
    try:
        with opener.open('http://127.0.0.1:%d%s' % (PORT, path), timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8'))
    except Exception as e:
        return {'error': str(e)[:60]}


def carrier():
    out = subprocess.run([ADB, 'shell', 'cat /sys/class/net/wlan0/carrier'],
                         capture_output=True, text=True).stdout.strip()
    return out.splitlines()[0].strip() if out else '?'


READ = r"""
() => {
  const mi = document.querySelector('#switch-mode input');
  const wi = document.querySelector('#toggle-wifi input');
  const el = id => (document.getElementById(id) || {}).textContent || '';
  return {mc: mi ? mi.checked : null, md: mi ? mi.disabled : null, wc: wi ? wi.checked : null,
          ms: el('mode-status').trim(),
          toast: ((document.querySelector('.toast.show') || {}).textContent || '').trim()};
}
"""

results = []
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1600, 'height': 1000})
    ctx.add_init_script("localStorage.setItem('air-theme','dark');")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    dialogs = []
    pg.on('dialog', lambda d: (dialogs.append(d.message[:60]), d.accept()))
    pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=40000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P); pg.click('.login-submit')
        pg.wait_for_load_state('load', timeout=40000)
    pg.wait_for_timeout(2500)
    pg.evaluate('()=>{const a=document.querySelector(".nav-menu a[data-section=\\"usbmodeweb\\"]"); if(a) a.click();}')
    pg.wait_for_timeout(11000)

    for rnd in range(1, ROUNDS + 1):
        before = api('/air-api/wifi/power')
        print('\n──── 第 %d 轮 ────' % rnd)
        print('  切换前: mode=%s ch=%s enabled=%s carrier=%s'
              % (before.get('mode'), before.get('channel'), before.get('enabled'), carrier()))
        t0 = time.time()
        try:
            pg.click('#switch-mode', timeout=6000)
        except Exception as e:
            print('  点击失败:', str(e)[:80]); continue
        target = None
        # 等热点恢复：最多 130 秒
        while time.time() - t0 < 130:
            pg.wait_for_timeout(2000)
            d = api('/air-api/wifi/power', timeout=20)
            car = carrier()
            if target is None and d.get('channel'):
                target = d.get('channel')
            if d.get('enabled') and car == '1':
                break
        dt = time.time() - t0
        after = api('/air-api/wifi/power')
        ui = pg.evaluate(READ)
        ok = bool(after.get('enabled')) and carrier() == '1'
        print('  目标信道=%s  热点恢复耗时=%.1fs  结果=%s' % (target, dt, '✓ 正常' if ok else '✗ 未恢复'))
        print('  切换后: mode=%s ch=%s enabled=%s carrier=%s | 界面: 频段开关=%s(禁用=%s) WiFi=%s'
              % (after.get('mode'), after.get('channel'), after.get('enabled'), carrier(),
                 ui['mc'], ui['md'], ui['wc']))
        if ui['ms']:
            print('  modeStatus: %s' % ui['ms'][:60])
        results.append((rnd, target, dt, ok))

    print('\n===== 汇总 =====')
    for rnd, target, dt, ok in results:
        print('  第 %d 轮: 信道 %s, %.1fs, %s' % (rnd, target, dt, '正常' if ok else '失败'))
    print('  对话框:', dialogs)
    print('  JS 报错:', errs if errs else '无')
    b.close()
