import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
subprocess.run([ADB, 'forward', 'tcp:18899', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

with sync_playwright() as p:
    browser = p.chromium.launch()
    m_page = browser.new_page(viewport={'width': 390, 'height': 900}, is_mobile=True, has_touch=True)
    m_page.goto('http://127.0.0.1:18899/')
    if '/air-login' in m_page.url:
        m_page.fill('#username', U)
        m_page.fill('#password', P)
        m_page.click('.login-submit')
        m_page.wait_for_load_state('load')
    m_page.wait_for_timeout(2500)
    m_page.evaluate("""() => {
        const el = document.getElementById('battery-estimate-banner');
        if (el) el.scrollIntoView({ behavior: 'instant', block: 'center' });
    }""")
    m_page.wait_for_timeout(1000)
    m_page.screenshot(path='.tools/audit_shots/r4_mobile_battery_view.png')
    browser.close()
