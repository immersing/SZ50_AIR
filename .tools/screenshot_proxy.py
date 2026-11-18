import os, subprocess, pathlib, json, base64

adb = str(next(pathlib.Path('.').glob('*/SZ*/adb.exe')))
os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'

subprocess.run([adb, 'forward', 'tcp:18892', 'tcp:18080'])
try:
    out = subprocess.run([adb, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout
    c = json.loads(out)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        # Desktop
        page = browser.new_page(http_credentials={'username': c['username'], 'password': c['password']}, viewport={'width': 1280, 'height': 900})
        page.goto('http://127.0.0.1:18892/html/proxy.html', wait_until='networkidle')
        page.screenshot(path='.tools/proxy-bypass-desktop.png', full_page=True)

        # Mobile
        page_m = browser.new_page(http_credentials={'username': c['username'], 'password': c['password']}, viewport={'width': 390, 'height': 844})
        page_m.goto('http://127.0.0.1:18892/html/proxy.html', wait_until='networkidle')
        page_m.screenshot(path='.tools/proxy-bypass-mobile.png', full_page=True)

        browser.close()
    print("Screenshots taken successfully!")
finally:
    subprocess.run([adb, 'forward', '--remove', 'tcp:18892'])
