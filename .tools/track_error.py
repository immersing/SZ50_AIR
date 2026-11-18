import json, subprocess
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18890
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context()
    pg = ctx.new_page()

    def on_err(err):
        print("=== PAGE ERROR ===")
        print("Error:", err)

    pg.on("pageerror", on_err)

    pg.goto(f'http://127.0.0.1:{PORT}/')
    if '/air-login' in pg.url:
        pg.fill('#username', creds['username'])
        pg.fill('#password', creds['password'])
        pg.click('.login-submit')
        pg.wait_for_load_state('networkidle')
    pg.wait_for_timeout(2000)

    role_info = pg.evaluate("""() => {
        return {
            role: document.documentElement.getAttribute('data-role'),
            currentSection: localStorage.getItem('currentSection'),
            links: Array.from(document.querySelectorAll('.nav-menu a')).map(a => a.dataset.section)
        };
    }""")
    print("Role info:", role_info)

    # 尝试切换
    for sec in ['atcommand', 'clashui']:
        print(f"Switching to {sec}...")
        pg.evaluate(f"showSection('{sec}')")
        pg.wait_for_timeout(1500)
