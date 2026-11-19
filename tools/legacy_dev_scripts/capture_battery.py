import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
subprocess.run([ADB, 'forward', 'tcp:18899', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

with sync_playwright() as p:
    browser = p.chromium.launch()
    # 桌面端滚动到底部查看完整电池两张卡片
    page = browser.new_page(viewport={'width': 1920, 'height': 1280})
    page.goto('http://127.0.0.1:18899/')
    if '/air-login' in page.url:
        page.fill('#username', U)
        page.fill('#password', P)
        page.click('.login-submit')
        page.wait_for_load_state('load')
    page.wait_for_timeout(2500)
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(1000)
    page.screenshot(path='.tools/audit_shots/r4_desktop_battery_cards.png')

    # 手机端 390px 截图
    m_page = browser.new_page(viewport={'width': 390, 'height': 900}, is_mobile=True, has_touch=True)
    m_page.goto('http://127.0.0.1:18899/')
    if '/air-login' in m_page.url:
        m_page.fill('#username', U)
        m_page.fill('#password', P)
        m_page.click('.login-submit')
        m_page.wait_for_load_state('load')
    m_page.wait_for_timeout(2500)
    m_page.evaluate("window.scrollTo(0, 480)")
    m_page.wait_for_timeout(1000)
    m_page.screenshot(path='.tools/audit_shots/r4_mobile_battery.png')

    print("Battery screenshots done!")
    browser.close()
