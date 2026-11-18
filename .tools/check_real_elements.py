import json, subprocess
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18890
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 1440, 'height': 900})
    pg.goto(f'http://127.0.0.1:{PORT}/')
    if '/air-login' in pg.url:
        pg.fill('#username', U)
        pg.fill('#password', P)
        pg.click('.login-submit')
        pg.wait_for_load_state('load')
    pg.wait_for_timeout(1000)

    # 1. 检查 Wi-Fi 设置
    pg.evaluate("showSection('usbmodeweb')")
    pg.wait_for_timeout(1500)
    wifi_res = pg.evaluate('''() => {
        const sel = document.getElementById('channel-select');
        const opts = sel ? Array.from(sel.options).map(o => o.value) : [];
        const dfs = opts.filter(v => ['52', '56', '60', '64'].includes(v));
        return {
            totalOptions: opts.length,
            currentVal: sel ? sel.value : null,
            dfsChannels: dfs
        };
    }''')
    print("Wi-Fi Channel Select:", wifi_res)

    # 2. 检查 系统设置
    pg.evaluate("showSection('clashui')")
    pg.wait_for_timeout(1500)
    sys_res = pg.evaluate('''() => {
        return {
            hasLogout: !!document.getElementById('logout-btn'),
            hasSfpToggle: !!document.getElementById('sfp-toggle'),
            sfpChecked: document.getElementById('sfp-toggle') ? document.getElementById('sfp-toggle').checked : null,
            hasPwdSave: !!document.getElementById('pwd-save'),
            hasReboot: Array.from(document.querySelectorAll('button')).some(b => b.textContent.includes('重启')),
            hasPoweroff: Array.from(document.querySelectorAll('button')).some(b => b.textContent.includes('关机'))
        };
    }''')
    print("System Settings:", sys_res)

    # 3. 检查 流量管理
    pg.evaluate("showSection('tfcweb')")
    pg.wait_for_timeout(1500)
    tfc_res = pg.evaluate('''() => {
        const charts = document.querySelectorAll('#tfcweb-section svg');
        return {
            svgChartsCount: charts.length,
            hasClearBtn: Array.from(document.querySelectorAll('button')).some(b => b.textContent.includes('清空'))
        };
    }''')
    print("Traffic Management:", tfc_res)
