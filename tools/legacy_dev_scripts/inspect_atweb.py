import json, subprocess
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18890
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    pg.goto(f'http://127.0.0.1:{PORT}/')
    if '/air-login' in pg.url:
        pg.fill('#username', creds['username'])
        pg.fill('#password', creds['password'])
        pg.click('.login-submit')
        pg.wait_for_load_state('load')
    pg.wait_for_timeout(1000)
    pg.evaluate("showSection('atweb')")
    pg.wait_for_timeout(2000)
    chips = pg.evaluate('''() => {
        return Array.from(document.querySelectorAll('.air-atc-chip')).map(c => ({
            text: c.textContent.trim(),
            isOn: c.classList.contains('is-on'),
            isDead: c.classList.contains('is-dead'),
            title: c.title
        }));
    }''')
    print(f'Total chips: {len(chips)}')
    print('Dead bands:', [c['text'] for c in chips if c['isDead']])
    print('Active bands:', [c['text'] for c in chips if c['isOn']])
