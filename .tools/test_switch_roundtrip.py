# -*- coding: utf-8 -*-
"""双向切换实测：5G → 2.4G → 5G，验证「切频段后热点能自动恢复」。
重点看：每次切换后热点多久恢复广播（carrier=1）、是否出现 Not supported、界面提示是否正确。"""
import subprocess, json, time, urllib.request
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18930
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']
pwd = urllib.request.HTTPPasswordMgrWithDefaultRealm()
pwd.add_password(None, 'http://127.0.0.1:%d' % PORT, U, P)
opener = urllib.request.build_opener(urllib.request.HTTPBasicAuthHandler(pwd))


def api(path):
    # adb 端口转发会因 adb server 重启/USB 抖动而丢失（表现为 http=000）。
    # 这里失败就重建转发再试一次，避免把「转发掉了」误读成「网关挂了」。
    for attempt in (1, 2):
        try:
            with opener.open('http://127.0.0.1:%d%s' % (PORT, path), timeout=30) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception as e:
            if attempt == 1:
                subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
                time.sleep(1)
            else:
                return {'error': str(e)[:50]}


def sh(cmd):
    return subprocess.run([ADB, 'shell', cmd], capture_output=True, text=True).stdout.strip()


def carrier():
    return sh('cat /sys/class/net/wlan0/carrier 2>/dev/null || echo 0').strip()


READ = r"""
() => {
  const mi = document.querySelector('#switch-mode input');
  const wi = document.querySelector('#toggle-wifi input');
  const el = id => (document.getElementById(id) || {}).textContent || '';
  return {mc: mi ? mi.checked : null, md: mi ? mi.disabled : null,
          wc: wi ? wi.checked : null, band: el('wifi-mode-setting').trim(),
          ms: el('mode-status').trim(), toast: (document.querySelector('.toast.show') || {}).textContent || ''};
}
"""


def sample(pg, tag):
    s = pg.evaluate(READ)
    d = api('/air-api/wifi/power')
    c = carrier()
    print('  %-10s 界面: 频段开关=%s 禁用=%s 指示=%s | 网关: mode=%s ch=%s enabled=%s | carrier=%s'
          % (tag, s['mc'], s['md'], s['band'], d.get('mode'), d.get('channel'), d.get('enabled'), c))
    if s['ms']:
        print('             status: %s' % s['ms'][:60])
    if s['toast']:
        print('             toast : %s' % s['toast'][:70])
    return s, d, c


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1600, 'height': 1000})
    ctx.add_init_script("localStorage.setItem('air-theme','dark');")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept())
    pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=40000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P); pg.click('.login-submit')
        pg.wait_for_load_state('load', timeout=40000)
    pg.wait_for_timeout(2500)
    pg.evaluate('()=>{const a=document.querySelector(".nav-menu a[data-section=\\"usbmodeweb\\"]"); if(a) a.click();}')
    pg.wait_for_timeout(11000)

    print('=== 起始 ===')
    sample(pg, '起始')

    results = []
    for round_no in (1, 2):
        target = '2.4G' if round_no == 1 else '5G'
        print('\n=== 第 %d 次切换 → %s ===' % (round_no, target))
        t0 = time.time()
        try:
            pg.click('#switch-mode', timeout=6000)
        except Exception as e:
            print('  点击异常: %s' % str(e)[:90])
        recovered_at = None
        for i in range(50):                       # 最多 150 秒
            pg.wait_for_timeout(3000)
            el = time.time() - t0
            s, d, c = sample(pg, '%.0fs' % el)
            # 判定条件必须同时满足：热点在广播(carrier=1) + 网关报告的目标频段已到位。
            # （只看 carrier 会误判 —— 平滑切换时 carrier 可能一直是 1。）
            if c == '1' and d.get('enabled') and d.get('mode') == target:
                recovered_at = el
                break
        results.append((target, recovered_at, d.get('channel')))
        print('  → %s 切换结果：热点恢复耗时 %s，目标信道 %s'
              % (target, ('%.0f 秒' % recovered_at) if recovered_at else '★ 未恢复', d.get('channel')))

    print('\n=== 汇总 ===')
    for target, rec, ch in results:
        print('  切到 %-5s : %s（信道 %s）' % (target, ('恢复耗时 %.0fs' % rec) if rec else '★ 未恢复', ch))
    print('  JS 报错:', errs if errs else '无')
    b.close()
