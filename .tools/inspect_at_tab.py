import os, subprocess, json, base64
os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'
from pathlib import Path
adb = str(next(Path('.').glob('*/SZ*/adb.exe')))
subprocess.run([adb, 'forward', 'tcp:18891', 'tcp:18080'])
out = subprocess.run([adb, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout
c = json.loads(out)

from playwright.sync_api import sync_playwright
try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(http_credentials={'username': c['username'], 'password': c['password']}, viewport={'width': 1280, 'height': 900})
        page.goto('http://127.0.0.1:18891/?page=atweb', wait_until='networkidle')
        page.wait_for_timeout(2000)
        frame = page.frame_locator('#atweb')
        tabs = frame.locator('.el-tabs__item').all_inner_texts()
        print('Tabs found:', tabs)
        # Click the last tab or tab with text '设置'
        frame.locator('#tab-set').click()
        page.wait_for_timeout(1000)
        html = frame.locator('#pane-set').inner_html()
        print('pane-set inner_html:\n', html)
        page.screenshot(path='.tools/atweb-settings-tab.png')
        browser.close()
    print('ATWEB SETTINGS TAB INSPECTED')
finally:
    subprocess.run([adb, 'forward', '--remove', 'tcp:18891'])
