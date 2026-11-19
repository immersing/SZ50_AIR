from playwright.sync_api import sync_playwright
import json, subprocess

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18890
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)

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

    res = pg.evaluate('''() => {
        const doc = document.documentElement;
        const body = document.body;
        const main = document.querySelector('.main-content');
        const card = document.querySelector('.nearby-card');
        const scrollBox = document.querySelector('.table-scroll');
        const tbl = document.querySelector('.network-table');
        return {
            windowInnerWidth: window.innerWidth,
            docClientWidth: doc.clientWidth,
            docScrollWidth: doc.scrollWidth,
            bodyScrollWidth: body.scrollWidth,
            mainScrollWidth: main ? main.scrollWidth : null,
            cardClientWidth: card ? card.clientWidth : null,
            cardScrollWidth: card ? card.scrollWidth : null,
            scrollBoxClientWidth: scrollBox ? scrollBox.clientWidth : null,
            scrollBoxScrollWidth: scrollBox ? scrollBox.scrollWidth : null,
            tblWidth: tbl ? tbl.offsetWidth : null,
            tblRect: tbl ? tbl.getBoundingClientRect() : null,
            scrollBoxRect: scrollBox ? scrollBox.getBoundingClientRect() : null
        };
    }''')
    print(json.dumps(res, indent=2))
