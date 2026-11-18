import json, subprocess
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18890
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={'width': 1440, 'height': 900})
    page.goto(f'http://127.0.0.1:{PORT}/')
    if '/air-login' in page.url:
        page.fill('#username', U)
        page.fill('#password', P)
        page.click('.login-submit')
        page.wait_for_load_state('load')
    page.wait_for_timeout(3000)
    page.screenshot(path='.tools/_current_dashboard_desktop.png', full_page=True)
    
    sections = ['dashboard', 'clashweb', 'devices', 'tfcweb', 'proxyweb', 'chargeweb', 'atweb', 'clashui']
    for sec in sections:
        page.evaluate(f"document.querySelector('.nav-menu a[data-section=\"{sec}\"]').click()")
        page.wait_for_timeout(1500)
        page.screenshot(path=f'.tools/_snap_{sec}.png')

    browser.close()
print('All logged-in screenshots saved!')
