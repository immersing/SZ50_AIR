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

    # Click atweb
    page.evaluate("() => { document.querySelector('.nav-menu a[data-section=\"atweb\"]').click(); }")
    page.wait_for_timeout(1000)
    info = page.evaluate("""() => {
        const at = document.getElementById('atweb');
        const term = document.getElementById('terminalweb');
        return {
            at_src: at ? at.src : null,
            at_data_src: at ? at.dataset.src : null,
            at_dataset: at ? Object.assign({}, at.dataset) : null,
            term_src: term ? term.src : null,
            term_data_src: term ? term.dataset.src : null,
            term_dataset: term ? Object.assign({}, term.dataset) : null,
            location_origin: window.location.origin
        };
    }""")
    print('IFRAME INFO:', json.dumps(info, indent=2))
    browser.close()
