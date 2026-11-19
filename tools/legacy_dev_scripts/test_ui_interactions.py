import json, subprocess
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18890
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

def test_interactions():
    res = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 1440, 'height': 900})
        pg = ctx.new_page()

        pg.goto(f'http://127.0.0.1:{PORT}/')
        if '/air-login' in pg.url:
            pg.fill('#username', U)
            pg.fill('#password', P)
            pg.click('.login-submit')
            pg.wait_for_load_state('load')
        pg.wait_for_timeout(1000)

        # 1. 测试彩蛋未满足条件时的提示
        # 默认是浅色且窗口模式
        pg.click('#brand-star')
        pg.wait_for_timeout(300)
        hint1 = pg.evaluate('''() => {
            const h = document.getElementById('air-egg-hint');
            return h ? { text: h.textContent.trim(), opacity: getComputedStyle(h).opacity, visible: h.offsetWidth > 0 } : null;
        }''')
        res['egg_hint_window_light'] = hint1

        # 2. 测试 Wi-Fi 设置信道下拉框选项
        pg.evaluate("showSection('usbmodeweb')")
        pg.wait_for_timeout(1500)
        wifi_info = pg.evaluate('''() => {
            const sel = document.getElementById('wifiChannelSelect');
            const options = sel ? Array.from(sel.options).map(o => ({ val: o.value, text: o.textContent.trim() })) : [];
            const modeActive = document.querySelector('#wifi-mode-setting .mode-active-setting');
            const modeInactive = document.querySelector('#wifi-mode-setting .mode-inactive-setting');
            return {
                optCount: options.length,
                hasDFS: options.some(o => ['52', '56', '60', '64'].includes(o.val)),
                modeActiveText: modeActive ? modeActive.textContent.trim() : null,
                modeInactiveText: modeInactive ? modeInactive.textContent.trim() : null,
                modeActiveColor: modeActive ? getComputedStyle(modeActive).color : null
            };
        }''')
        res['wifi_info'] = wifi_info

        # 3. 测试连接设备页按钮与确认框
        pg.evaluate("showSection('devices')")
        pg.wait_for_timeout(1500)
        dev_info = pg.evaluate('''() => {
            const cleanBtn = document.getElementById('clean-unnoted');
            const refreshBtn = document.getElementById('refresh-devices');
            const csClean = cleanBtn ? getComputedStyle(cleanBtn) : null;
            const csRefresh = refreshBtn ? getComputedStyle(refreshBtn) : null;
            return {
                hasCleanBtn: !!cleanBtn,
                cleanBtnDisplay: csClean ? csClean.display : null,
                cleanBtnText: cleanBtn ? cleanBtn.textContent.trim() : null,
                refreshBtnText: refreshBtn ? refreshBtn.textContent.trim() : null
            };
        }''')
        res['devices_buttons'] = dev_info

        # 4. 测试系统设置中确认框与卡片
        pg.evaluate("showSection('clashui')")
        pg.wait_for_timeout(1500)
        sys_info = pg.evaluate('''() => {
            const rebootBtn = document.getElementById('reboot');
            const poweroffBtn = document.getElementById('poweroff');
            const sfpCard = document.getElementById('sfp-status-text');
            const pwdCard = document.getElementById('pwd-current');
            const logoutBtn = document.getElementById('air-logout-btn');
            return {
                hasReboot: !!rebootBtn,
                hasPoweroff: !!poweroffBtn,
                hasSfpCard: !!sfpCard,
                hasPwdCard: !!pwdCard,
                hasLogoutBtn: !!logoutBtn
            };
        }''')
        res['system_info'] = sys_info

        # 5. 测试切换深色模式
        pg.click('#theme-toggle-btn')
        pg.wait_for_timeout(600)
        theme_after = pg.evaluate('''() => {
            return {
                theme: document.documentElement.getAttribute('data-theme'),
                fadingClass: document.documentElement.classList.contains('air-theme-fading')
            };
        }''')
        res['theme_toggle'] = theme_after

    print(json.dumps(res, indent=2, ensure_ascii=False))

if __name__ == '__main__':
    test_interactions()
