import json, subprocess
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18890
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)

SECTIONS = ['dashboard', 'monitor', 'clashweb', 'usbmodeweb', 'devices', 'tfcweb', 'proxyweb', 'chargeweb', 'atweb', 'terminalweb', 'atcommand', 'clashui']

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    pg.goto(f'http://127.0.0.1:{PORT}/')
    if '/air-login' in pg.url:
        pg.fill('#username', creds['username'])
        pg.fill('#password', creds['password'])
        pg.click('.login-submit')
        pg.wait_for_load_state('load')
    pg.wait_for_timeout(1000)

    overflow_report = {}
    for sec in SECTIONS:
        pg.evaluate("s => showSection(s)", sec)
        pg.wait_for_timeout(1200)
        items = pg.evaluate('''s => {
            const secEl = document.getElementById(s + '-section');
            if (!secEl) return [];
            const docW = document.documentElement.clientWidth;
            const res = [];
            secEl.querySelectorAll('*').forEach(el => {
                const r = el.getBoundingClientRect();
                if (r.right > docW + 2 && r.width > 0) {
                    res.push({
                        tag: el.tagName.toLowerCase(),
                        id: el.id,
                        cls: el.className ? el.className.toString().slice(0, 30) : '',
                        w: Math.round(r.width),
                        right: Math.round(r.right),
                        text: el.textContent.trim().slice(0, 15)
                    });
                }
            });
            return res;
        }''', sec)
        if items:
            overflow_report[sec] = items
    print("Mobile Overflows:", json.dumps(overflow_report, indent=2, ensure_ascii=False))
