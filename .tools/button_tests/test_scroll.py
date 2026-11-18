import json, subprocess
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18890
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 1440, 'height': 1200})
    pg.goto(f'http://127.0.0.1:{PORT}/')
    if '/air-login' in pg.url:
        pg.fill('#username', U)
        pg.fill('#password', P)
        pg.click('.login-submit')
        pg.wait_for_load_state('load')
    pg.wait_for_timeout(2000)

    pg.evaluate("document.documentElement.setAttribute('data-theme', 'dark')")
    pg.evaluate("document.querySelector('.nav-menu a[data-section=\"proxyweb\"]').click()")
    pg.wait_for_timeout(1000)
    pg.evaluate("window.scrollTo(0, 1000)")
    pg.wait_for_timeout(600)
    pg.screenshot(path='.tools/button_tests/dark_proxy_bottom.png')
    
    # Also scroll on traffic page
    pg.evaluate("document.querySelector('.nav-menu a[data-section=\"tfcweb\"]').click()")
    pg.wait_for_timeout(1000)
    pg.evaluate("window.scrollTo(0, 700)")
    pg.wait_for_timeout(600)
    pg.screenshot(path='.tools/button_tests/dark_traffic_bottom.png')

    # Also capture light overview wifi hover
    pg.evaluate("document.documentElement.removeAttribute('data-theme')")
    pg.evaluate("document.querySelector('.nav-menu a[data-section=\"dashboard\"]').click()")
    pg.wait_for_timeout(1000)
    wifi_btn = pg.locator('.connection-actions .btn.primary')
    wifi_btn.hover()
    pg.wait_for_timeout(300)
    pg.screenshot(path='.tools/button_tests/light_overview_wifi_hover.png')

    b.close()
print("Captured successfully!")
