import json, subprocess, os
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18890
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

os.makedirs('.tools/button_tests', exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={'width': 1440, 'height': 900})
    page.goto(f'http://127.0.0.1:{PORT}/')
    if '/air-login' in page.url:
        page.fill('#username', U)
        page.fill('#password', P)
        page.click('.login-submit')
        page.wait_for_load_state('load')
    page.wait_for_timeout(2000)

    # 1. 浅色模式测试
    page.evaluate("document.documentElement.removeAttribute('data-theme'); localStorage.setItem('air-theme', 'light');")
    page.wait_for_timeout(500)

    # 1.1 概览页 Wi-Fi 设置按钮 hover
    page.evaluate("document.querySelector('.nav-menu a[data-section=\"dashboard\"]').click()")
    page.wait_for_timeout(1000)
    wifi_btn = page.locator('.connection-actions .btn.primary')
    wifi_btn.hover()
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/button_tests/light_overview_wifi_hover.png')
    bg_light_wifi = wifi_btn.evaluate("el => window.getComputedStyle(el).backgroundImage || window.getComputedStyle(el).backgroundColor")
    print(f"[LIGHT] Overview Wi-Fi Btn Hover BG: {bg_light_wifi}")

    # 1.2 状态监测 刷新按钮 hover
    page.evaluate("document.querySelector('.nav-menu a[data-section=\"monitor\"]').click()")
    page.wait_for_timeout(1000)
    mon_btn = page.locator('#monitor-refresh')
    mon_btn.hover()
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/button_tests/light_monitor_refresh_hover.png')

    # 1.3 Wi-Fi 设置页：探测周围信道、信道切换推荐、保存按钮 hover
    page.evaluate("document.querySelector('.nav-menu a[data-section=\"usbmodeweb\"]').click()")
    page.wait_for_timeout(1000)
    radar_btn = page.locator('#btn-scan-radar')
    radar_btn.hover()
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/button_tests/light_wifi_radar_hover.png')
    bg_light_radar = radar_btn.evaluate("el => window.getComputedStyle(el).backgroundImage || window.getComputedStyle(el).backgroundColor")
    print(f"[LIGHT] Radar Scan Btn Hover BG: {bg_light_radar}")

    # 1.4 连接设备页：清零流量、刷新按钮 hover
    page.evaluate("document.querySelector('.nav-menu a[data-section=\"devices\"]').click()")
    page.wait_for_timeout(1000)
    quiet_btn = page.locator('.quiet-button').first
    if quiet_btn.count() > 0:
        quiet_btn.hover()
        page.wait_for_timeout(300)
        page.screenshot(path='.tools/button_tests/light_devices_quiet_hover.png')

    # 1.5 流量管理页：保存设置 hover、清空统计 hover
    page.evaluate("document.querySelector('.nav-menu a[data-section=\"tfcweb\"]').click()")
    page.wait_for_timeout(1000)
    set_limit_btn = page.locator('#set-limit')
    set_limit_btn.hover()
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/button_tests/light_traffic_setlimit_hover.png')
    bg_light_setlimit = set_limit_btn.evaluate("el => window.getComputedStyle(el).backgroundImage || window.getComputedStyle(el).backgroundColor")
    print(f"[LIGHT] Traffic Set Limit Hover BG: {bg_light_setlimit}")

    clear_stats_btn = page.locator('#clear-stats')
    clear_stats_btn.hover()
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/button_tests/light_traffic_clearstats_hover.png')
    bg_light_clearstats = clear_stats_btn.evaluate("el => window.getComputedStyle(el).backgroundColor")
    print(f"[LIGHT] Traffic Clear Stats Hover BG: {bg_light_clearstats}")

    # 1.6 电池设置：保存规则 hover
    page.evaluate("document.querySelector('.nav-menu a[data-section=\"chargeweb\"]').click()")
    page.wait_for_timeout(1000)
    charge_save = page.locator('.air-charge-btn-save')
    charge_save.hover()
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/button_tests/light_battery_save_hover.png')
    bg_light_charge = charge_save.evaluate("el => window.getComputedStyle(el).backgroundImage")
    print(f"[LIGHT] Battery Save Hover BG: {bg_light_charge}")

    # 1.7 系统设置：保存密码 hover
    page.evaluate("document.querySelector('.nav-menu a[data-section=\"clashui\"]').click()")
    page.wait_for_timeout(1000)
    pwd_btn = page.locator('.pwd-save')
    pwd_btn.hover()
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/button_tests/light_system_pwdsave_hover.png')
    bg_light_pwd = pwd_btn.evaluate("el => window.getComputedStyle(el).backgroundImage")
    print(f"[LIGHT] Pwd Save Hover BG: {bg_light_pwd}")


    # 2. 深色模式测试
    page.evaluate("document.documentElement.setAttribute('data-theme', 'dark'); localStorage.setItem('air-theme', 'dark');")
    page.wait_for_timeout(1000)

    # 2.1 面包屑气泡检测
    breadcrumbs = page.locator('.breadcrumbs')
    bc_bg = breadcrumbs.evaluate("el => window.getComputedStyle(el).backgroundColor")
    print(f"[DARK] Breadcrumbs Bubble BG: {bc_bg}")
    page.screenshot(path='.tools/button_tests/dark_header_breadcrumbs.png')

    # 2.2 状态监测 刷新按钮 hover
    page.evaluate("document.querySelector('.nav-menu a[data-section=\"monitor\"]').click()")
    page.wait_for_timeout(1000)
    mon_btn = page.locator('#monitor-refresh')
    mon_btn.hover()
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/button_tests/dark_monitor_refresh_hover.png')

    # 2.3 代理设置页：保存排除名单、清空输入、节点管理按钮
    page.evaluate("document.querySelector('.nav-menu a[data-section=\"proxyweb\"]').click()")
    page.wait_for_timeout(1000)
    page.screenshot(path='.tools/button_tests/dark_proxy_overview.png')
    save_bypass = page.locator('#btn-save-bypass')
    save_bypass.hover()
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/button_tests/dark_proxy_savebypass_hover.png')
    bg_dark_savebypass = save_bypass.evaluate("el => window.getComputedStyle(el).backgroundImage || window.getComputedStyle(el).backgroundColor")
    print(f"[DARK] Proxy Save Bypass Hover BG: {bg_dark_savebypass}")

    clear_bypass = page.locator('#btn-clear-bypass')
    bg_dark_clearbypass = clear_bypass.evaluate("el => window.getComputedStyle(el).backgroundColor")
    print(f"[DARK] Proxy Clear Bypass Normal BG: {bg_dark_clearbypass}")
    clear_bypass.hover()
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/button_tests/dark_proxy_clearbypass_hover.png')

    # 2.4 流量管理：保存设置 hover、清空统计
    page.evaluate("document.querySelector('.nav-menu a[data-section=\"tfcweb\"]').click()")
    page.wait_for_timeout(1000)
    page.screenshot(path='.tools/button_tests/dark_traffic_overview.png')
    set_limit_btn = page.locator('#set-limit')
    set_limit_btn.hover()
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/button_tests/dark_traffic_setlimit_hover.png')
    clear_stats_btn = page.locator('#clear-stats')
    bg_dark_clearstats = clear_stats_btn.evaluate("el => window.getComputedStyle(el).backgroundColor")
    border_dark_clearstats = clear_stats_btn.evaluate("el => window.getComputedStyle(el).borderColor")
    print(f"[DARK] Traffic Clear Stats BG: {bg_dark_clearstats}, Border: {border_dark_clearstats}")
    clear_stats_btn.hover()
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/button_tests/dark_traffic_clearstats_hover.png')

    # 2.5 Wi-Fi设置：信道切换推荐、探测信道
    page.evaluate("document.querySelector('.nav-menu a[data-section=\"usbmodeweb\"]').click()")
    page.wait_for_timeout(1000)
    page.screenshot(path='.tools/button_tests/dark_wifi_overview.png')
    radar_btn = page.locator('#btn-scan-radar')
    radar_btn.hover()
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/button_tests/dark_wifi_radar_hover.png')
    bg_dark_radar = radar_btn.evaluate("el => window.getComputedStyle(el).backgroundImage || window.getComputedStyle(el).backgroundColor")
    print(f"[DARK] Wifi Radar Hover BG: {bg_dark_radar}")

    # 2.6 系统设置：保存密码 hover
    page.evaluate("document.querySelector('.nav-menu a[data-section=\"clashui\"]').click()")
    page.wait_for_timeout(1000)
    pwd_btn = page.locator('.pwd-save')
    pwd_btn.hover()
    page.wait_for_timeout(300)
    page.screenshot(path='.tools/button_tests/dark_system_pwdsave_hover.png')
    bg_dark_pwd = pwd_btn.evaluate("el => window.getComputedStyle(el).backgroundImage || window.getComputedStyle(el).backgroundColor")
    print(f"[DARK] Pwd Save Hover BG: {bg_dark_pwd}")

    browser.close()

print("ALL COMPREHENSIVE BUTTON TESTS FINISHED!")
