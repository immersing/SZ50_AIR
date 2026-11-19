import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
subprocess.run([ADB, 'forward', 'tcp:18899', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

with sync_playwright() as p:
    browser = p.chromium.launch()
    # 1. 桌面端 1080P
    page = browser.new_page(viewport={'width': 1920, 'height': 1080})
    page.goto('http://127.0.0.1:18899/')
    if '/air-login' in page.url:
        page.fill('#username', U)
        page.fill('#password', P)
        page.click('.login-submit')
        page.wait_for_load_state('load')
    page.wait_for_timeout(2500)
    page.screenshot(path='.tools/audit_shots/r4_desktop_dashboard.png')

    # check monitor
    page.click("a[data-section='monitor']")
    page.wait_for_timeout(2500)
    page.screenshot(path='.tools/audit_shots/r4_desktop_monitor.png')

    # check mobile 390px
    page.set_viewport_size({'width': 390, 'height': 844})
    page.click("a[data-section='dashboard']")
    page.wait_for_timeout(2000)
    page.screenshot(path='.tools/audit_shots/r4_mobile_dashboard.png')

    print("Screenshots captured successfully!")
    browser.close()
