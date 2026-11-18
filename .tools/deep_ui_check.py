import json, subprocess, os
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18890
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

def deep_check():
    results = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        
        # 1. 登录页检查
        pg = b.new_page(viewport={'width': 1440, 'height': 900})
        pg.goto(f'http://127.0.0.1:{PORT}/air-login')
        pg.wait_for_load_state('load')
        pg.wait_for_timeout(1000)
        
        login_check = pg.evaluate('''() => {
            const card = document.querySelector('.login-card');
            const cs = getComputedStyle(card);
            const visitorBtn = document.querySelector('button[value="visitor"]');
            const submitBtn = document.querySelector('.login-submit');
            const canvas = document.getElementById('air-bg');
            return {
                cardBg: cs.backgroundImage,
                cardBackdrop: cs.backdropFilter,
                hasVisitorBtn: !!visitorBtn,
                visitorBtnText: visitorBtn ? visitorBtn.textContent.trim() : null,
                hasCanvas: !!canvas
            };
        }''')
        results['login_page'] = login_check

        # 登录为管理员
        pg.fill('#username', U)
        pg.fill('#password', P)
        pg.click('.login-submit')
        pg.wait_for_load_state('load')
        pg.wait_for_timeout(2000)

        # 2. 检查顶栏与彩蛋入口
        topbar_check = pg.evaluate('''() => {
            const moonIcon = document.querySelector('#brand-star svg use');
            const fullBtn = document.getElementById('fullscreen-toggle-btn');
            const themeBtn = document.getElementById('theme-toggle-btn');
            const identityBtn = document.getElementById('identity-btn');
            const audio = document.getElementById('air-egg-audio');
            return {
                moonIconHref: moonIcon ? moonIcon.getAttribute('href') : null,
                hasFullBtn: !!fullBtn,
                hasThemeBtn: !!themeBtn,
                hasIdentityBtn: !!identityBtn,
                hasAudio: !!audio,
                audioSrc: audio ? audio.getAttribute('src') : null,
                eggReady: document.documentElement.classList.contains('air-egg-ready')
            };
        }''')
        results['topbar_and_egg'] = topbar_check

        # 3. 检查移动端溢出（重点关注 dashboard 的 table.network-table）
        mpg = b.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        mpg.goto(f'http://127.0.0.1:{PORT}/')
        mpg.wait_for_load_state('load')
        mpg.wait_for_timeout(1500)
        
        mobile_overflow = mpg.evaluate('''() => {
            const docW = document.documentElement.clientWidth;
            const items = [];
            document.querySelectorAll('#dashboard-section *').forEach(el => {
                const r = el.getBoundingClientRect();
                if (r.right > docW + 2) {
                    items.push({
                        tag: el.tagName,
                        cls: el.className,
                        id: el.id,
                        right: Math.round(r.right),
                        width: Math.round(r.width),
                        docW: docW
                    });
                }
            });
            return items;
        }''')
        results['mobile_overflow_dashboard'] = mobile_overflow

        # 4. 检查各子页面折线图与 SVG 渲染
        charts_check = {}
        for sec in ['monitor', 'clashweb', 'devices', 'tfcweb', 'usbmodeweb']:
            pg.evaluate("s => showSection(s)", sec)
            pg.wait_for_timeout(1800)
            c_res = pg.evaluate('''s => {
                const secEl = document.getElementById(s + '-section');
                if (!secEl) return { exists: false };
                const svgs = secEl.querySelectorAll('svg');
                const canvases = secEl.querySelectorAll('canvas');
                const tooltips = secEl.querySelectorAll('.tooltip, .radar-tooltip, .trend-popover');
                return {
                    exists: true,
                    svgCount: svgs.length,
                    canvasCount: canvases.length,
                    hasTooltipDom: tooltips.length
                };
            }''', sec)
            charts_check[sec] = c_res
        results['charts_check'] = charts_check

        # 5. 检查 AT 控制台 (atweb)
        pg.evaluate("showSection('atweb')")
        pg.wait_for_timeout(1500)
        atweb_check = pg.evaluate('''() => {
            const tabs = Array.from(document.querySelectorAll('.air-atc-tab')).map(t => ({ id: t.dataset.atcTab, text: t.textContent.trim(), active: t.classList.contains('is-active') }));
            const bandCheckboxes = Array.from(document.querySelectorAll('input[data-band]')).map(cb => ({ band: cb.dataset.band, checked: cb.checked, disabled: cb.disabled }));
            const disabledBands = bandCheckboxes.filter(b => b.disabled).map(b => b.band);
            const speedCard = document.querySelector('.air-atc-speed-card');
            return {
                tabs: tabs,
                totalBands: bandCheckboxes.length,
                disabledBands: disabledBands,
                hasSpeedCard: !!speedCard
            };
        }''')
        results['atweb_check'] = atweb_check

        # 6. 检查代理设置页面 (proxyweb)
        pg.evaluate("showSection('proxyweb')")
        pg.wait_for_timeout(1500)
        proxy_check = pg.evaluate('''() => {
            const switches = Array.from(document.querySelectorAll('#proxyweb-section input[type="checkbox"]')).map(cb => ({
                id: cb.id,
                checked: cb.checked,
                disabled: cb.disabled
            }));
            const textarea = document.getElementById('bypass-textarea');
            const textareaStyle = textarea ? {
                color: getComputedStyle(textarea).color,
                bg: getComputedStyle(textarea).backgroundColor
            } : null;
            return {
                switches: switches,
                textareaStyle: textareaStyle
            };
        }''')
        results['proxy_check'] = proxy_check

        # 7. 检查访客模式行为
        vctx = b.new_context(viewport={'width': 1440, 'height': 900})
        vpg = vctx.new_page()
        vpg.goto(f'http://127.0.0.1:{PORT}/air-login')
        vpg.wait_for_load_state('load')
        # 点击访客身份浏览
        vpg.click('button[value="visitor"]')
        vpg.wait_for_load_state('load')
        vpg.wait_for_timeout(1500)
        visitor_check = vpg.evaluate('''() => {
            const role = document.documentElement.getAttribute('data-role');
            const visibleLinks = Array.from(document.querySelectorAll('.nav-menu a')).filter(a => {
                const li = a.closest('li');
                return li && getComputedStyle(li).display !== 'none';
            }).map(a => a.dataset.section);
            const identityAvatar = document.querySelector('#identity-btn span');
            return {
                htmlRole: role,
                visibleLinks: visibleLinks,
                avatarText: identityAvatar ? identityAvatar.textContent.trim() : null
            };
        }''')
        results['visitor_check'] = visitor_check

    with open('.tools/deep_check_results.json', 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print("Deep check completed, saved to .tools/deep_check_results.json")

if __name__ == '__main__':
    deep_check()
