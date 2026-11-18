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
    page.wait_for_timeout(2500)
    
    # 切换到深色模式
    page.evaluate("document.documentElement.setAttribute('data-theme', 'dark'); localStorage.setItem('air-theme', 'dark');")
    page.wait_for_timeout(1000)
    
    sections = ['dashboard', 'clashweb', 'devices', 'tfcweb', 'proxyweb', 'chargeweb', 'atweb', 'clashui']
    for sec in sections:
        page.evaluate(f"document.querySelector('.nav-menu a[data-section=\"{sec}\"]').click()")
        page.wait_for_timeout(1200)
        page.screenshot(path=f'.tools/_snap_dark_{sec}.png')

    # 测试深色模式下的 hover 效果（例如普通按钮和危险按钮）
    # 导航到系统设置，对退出登录和关闭设备进行 hover 测试
    page.evaluate("document.querySelector('.nav-menu a[data-section=\"clashui\"]').click()")
    page.wait_for_timeout(1000)
    page.hover('.logout-btn')
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/_snap_dark_hover_logout.png')

    # 测试设备页按钮 hover
    page.evaluate("document.querySelector('.nav-menu a[data-section=\"devices\"]').click()")
    page.wait_for_timeout(1000)
    page.hover('.refresh-button')
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/_snap_dark_hover_refresh.png')

    browser.close()
print('All dark mode screenshots and hover tests saved!')
