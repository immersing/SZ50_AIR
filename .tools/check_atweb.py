import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
subprocess.run([ADB, 'forward', 'tcp:18899', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto('http://127.0.0.1:18899/')
    if '/air-login' in page.url:
        page.fill('#username', U)
        page.fill('#password', P)
        page.click('.login-submit')
        page.wait_for_load_state('load')
    page.wait_for_timeout(1000)

    # Click atweb button
    page.click("a[data-section='atweb']")
    page.wait_for_timeout(1500)
    info = page.evaluate("""() => {
        const atSec = document.getElementById('atweb-section');
        const at = document.getElementById('atweb');
        return {
            sec_hidden: atSec ? atSec.hidden : null,
            sec_display: atSec ? getComputedStyle(atSec).display : null,
            at_src: at ? at.src : null,
            at_dataset: at ? Object.assign({}, at.dataset) : null,
            at_offsetParent: at ? at.offsetParent !== null : null,
            at_w: at ? at.offsetWidth : null,
            at_h: at ? at.offsetHeight : null
        };
    }""")
    print('ATWEB STATE:', json.dumps(info, indent=2))
    browser.close()
