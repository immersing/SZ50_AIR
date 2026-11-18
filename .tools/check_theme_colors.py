import json, subprocess
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18890
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.add_init_script("localStorage.setItem('air-theme','dark');")
    pg = ctx.new_page()
    pg.goto(f'http://127.0.0.1:{PORT}/')
    if '/air-login' in pg.url:
        pg.fill('#username', creds['username'])
        pg.fill('#password', creds['password'])
        pg.click('.login-submit')
        pg.wait_for_load_state('load')
    pg.wait_for_timeout(2000)
    res = pg.evaluate('''() => {
        const sb = document.querySelector('.sidebar');
        const card = document.querySelector('.stat-card');
        const bg = getComputedStyle(document.body);
        return {
            theme: document.documentElement.getAttribute('data-theme'),
            bodyBg: bg.backgroundColor,
            bodyImg: bg.backgroundImage,
            sbImg: getComputedStyle(sb).backgroundImage,
            cardImg: card ? getComputedStyle(card).backgroundImage : 'none',
            cardBg: card ? getComputedStyle(card).backgroundColor : 'none',
            cardColor: card ? getComputedStyle(card.querySelector('.stat-value') || card).color : 'none'
        };
    }''')
    print(json.dumps(res, indent=2, ensure_ascii=False))
