import json, subprocess, os, re
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18890
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

SECTIONS = [
    ('dashboard', '网络概览'),
    ('monitor', '状态监测'),
    ('clashweb', '网络与SIM'),
    ('usbmodeweb', 'WiFi设置'),
    ('devices', '连接设备'),
    ('tfcweb', '流量管理'),
    ('proxyweb', '代理设置'),
    ('chargeweb', '电池设置'),
    ('atweb', 'AT控制台'),
    ('terminalweb', '网页终端'),
    ('atcommand', '快捷调试'),
    ('clashui', '系统设置'),
]

SCAN_SCRIPT = r"""
() => {
    function parseColor(s) {
        if (!s || s === 'transparent' || s === 'none' || s === 'initial') return null;
        let m = /rgba?\(\s*([0-9.]+)\s*,\s*([0-9.]+)\s*,\s*([0-9.]+)(?:\s*,\s*([0-9.]+))?\s*\)/.exec(s);
        if (m) {
            return { r: parseFloat(m[1]), g: parseFloat(m[2]), b: parseFloat(m[3]), a: m[4] !== undefined ? parseFloat(m[4]) : 1.0 };
        }
        m = /color\(\s*srgb\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)(?:\s*\/\s*([0-9.]+))?\s*\)/.exec(s);
        if (m) {
            return { r: parseFloat(m[1]) * 255, g: parseFloat(m[2]) * 255, b: parseFloat(m[3]) * 255, a: m[4] !== undefined ? parseFloat(m[4]) : 1.0 };
        }
        return null;
    }

    function relLum(c) {
        const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
        return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
    }

    function blend(fg, bg) {
        return {
            r: fg.r * fg.a + bg.r * (1 - fg.a),
            g: fg.g * fg.a + bg.g * (1 - fg.a),
            b: fg.b * fg.a + bg.b * (1 - fg.a),
            a: 1.0
        };
    }

    function getEffectiveBg(el) {
        const chain = [];
        for (let n = el; n && n !== document.documentElement.parentNode; n = n.parentElement) {
            chain.push(n);
        }
        chain.reverse();
        let cur = { r: 255, g: 255, b: 255, a: 1 };
        const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
        if (isDark) {
            cur = { r: 11, g: 16, b: 27, a: 1 }; // default dark body base
        }

        for (const n of chain) {
            const cs = getComputedStyle(n);
            const bi = cs.backgroundImage;
            let applied = false;
            if (bi && bi !== 'none' && /gradient/.test(bi)) {
                // parse color tokens from gradient
                const colorTokens = [];
                const rgbRe = /rgba?\([^)]+\)/g;
                let match;
                while ((match = rgbRe.exec(bi)) !== null) {
                    const c = parseColor(match[0]);
                    if (c && c.a > 0.02) colorTokens.push(c);
                }
                const srgbRe = /color\([^)]+\)/g;
                while ((match = srgbRe.exec(bi)) !== null) {
                    const c = parseColor(match[0]);
                    if (c && c.a > 0.02) colorTokens.push(c);
                }
                if (colorTokens.length) {
                    let r = 0, g = 0, b = 0, wa = 0;
                    for (const c of colorTokens) {
                        r += c.r * c.a; g += c.g * c.a; b += c.b * c.a; wa += c.a;
                    }
                    cur = blend({ r: r / wa, g: g / wa, b: b / wa, a: wa / colorTokens.length }, cur);
                    applied = true;
                }
            }
            if (!applied) {
                const c = parseColor(cs.backgroundColor);
                if (c && c.a > 0.02) cur = blend(c, cur);
            }
        }
        return cur;
    }

    function contrastRatio(fg, bg) {
        const l1 = relLum(fg);
        const l2 = relLum(bg);
        return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
    }

    function checkSection(secId) {
        const sec = document.getElementById(secId + '-section');
        if (!sec) return { exists: false };
        const docW = document.documentElement.clientWidth;
        const overflows = [];
        const lowContrasts = [];
        const brokenControls = [];
        const emptyOrBrokenImages = [];

        // Check overflow
        sec.querySelectorAll('*').forEach(el => {
            const r = el.getBoundingClientRect();
            if (r.width > 0 && r.height > 0) {
                if (r.right > docW + 2) {
                    overflows.push({
                        tag: el.tagName.toLowerCase(),
                        id: el.id,
                        cls: (el.className || '').toString().slice(0, 30),
                        right: Math.round(r.right),
                        docW: docW
                    });
                }
            }
        });

        // Check text contrast
        sec.querySelectorAll('*').forEach(el => {
            const cs = getComputedStyle(el);
            if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) < 0.1) return;
            const r = el.getBoundingClientRect();
            if (r.width === 0 || r.height === 0) return;

            let text = '';
            for (const child of el.childNodes) {
                if (child.nodeType === 3) text += child.nodeValue;
            }
            text = text.trim();
            if (text.length > 0) {
                const fg = parseColor(cs.color);
                if (fg && fg.a > 0.1) {
                    const bg = getEffectiveBg(el);
                    const fgBlended = fg.a < 1 ? blend(fg, bg) : fg;
                    const cr = contrastRatio(fgBlended, bg);
                    // threshold: normal text < 3.0, large text < 2.5
                    const fontSize = parseFloat(cs.fontSize) || 14;
                    const isLarge = fontSize >= 18 || (fontSize >= 14 && (cs.fontWeight === 'bold' || parseInt(cs.fontWeight) >= 600));
                    const threshold = isLarge ? 2.5 : 3.0;

                    if (cr < threshold) {
                        lowContrasts.push({
                            tag: el.tagName.toLowerCase(),
                            id: el.id,
                            cls: (el.className || '').toString().slice(0, 30),
                            text: text.slice(0, 20),
                            cr: Math.round(cr * 100) / 100,
                            fg: `rgb(${Math.round(fgBlended.r)},${Math.round(fgBlended.g)},${Math.round(fgBlended.b)})`,
                            bg: `rgb(${Math.round(bg.r)},${Math.round(bg.g)},${Math.round(bg.b)})`,
                            font: fontSize
                        });
                    }
                }
            }

            // Check button / input / switch
            if (['BUTTON', 'INPUT', 'SELECT', 'TEXTAREA'].includes(el.tagName)) {
                if (el.tagName === 'BUTTON' && text) {
                    const fg = parseColor(cs.color);
                    const bg = getEffectiveBg(el);
                    if (fg && bg) {
                        const cr = contrastRatio(fg, bg);
                        if (cr < 2.2) {
                            brokenControls.push({
                                type: 'button-low-contrast',
                                id: el.id,
                                text: text.slice(0, 15),
                                cr: cr.toFixed(2)
                            });
                        }
                    }
                }
            }
        });

        return {
            exists: true,
            overflows: overflows.slice(0, 5),
            lowContrasts: lowContrasts.slice(0, 10),
            brokenControls: brokenControls.slice(0, 5)
        };
    }

    return {
        checkSection: checkSection
    };
}
"""

def run_comprehensive_audit():
    with sync_playwright() as p:
        b = p.chromium.launch()
        report = {}

        for theme in ['light', 'dark']:
            report[theme] = {}
            ctx = b.new_context(viewport={'width': 1440, 'height': 900})
            ctx.add_init_script(f"localStorage.setItem('air-theme', '{theme}');")
            pg = ctx.new_page()

            page_errors = []
            console_errors = []
            pg.on('pageerror', lambda err: page_errors.append(str(err)))
            pg.on('console', lambda msg: console_errors.append(f"[{msg.type}] {msg.text}") if msg.type == 'error' else None)

            pg.goto(f'http://127.0.0.1:{PORT}/', wait_until='load', timeout=30000)
            if '/air-login' in pg.url:
                pg.fill('#username', U)
                pg.fill('#password', P)
                pg.click('.login-submit')
                pg.wait_for_load_state('load', timeout=30000)
            pg.wait_for_timeout(2000)

            # Check if theme is correctly applied
            actual_theme = pg.evaluate("document.documentElement.getAttribute('data-theme')")
            print(f"Testing Theme: {theme} (actual DOM data-theme: {actual_theme})")

            # Evaluate Scanner
            pg.evaluate(f"window.__scanner = ({SCAN_SCRIPT})();")

            for sec_id, sec_name in SECTIONS:
                # Switch to section
                pg.evaluate(f"""(s) => {{
                    const a = document.querySelector(`.nav-menu a[data-section="${{s}}"]`);
                    if (a) a.click();
                }}""", sec_id)
                pg.wait_for_timeout(1500)

                # For atweb, switch through subtabs
                if sec_id == 'atweb':
                    tabs = pg.evaluate("() => Array.from(document.querySelectorAll('.air-atc-tab')).map(t => t.dataset.atcTab)")
                    for t in tabs:
                        pg.evaluate(f"document.querySelector('.air-atc-tab[data-atc-tab=\"{t}\"]').click()")
                        pg.wait_for_timeout(400)

                res = pg.evaluate(f"window.__scanner.checkSection('{sec_id}')")
                res['page_errors'] = list(page_errors)
                res['console_errors'] = list(console_errors)
                report[theme][sec_id] = res

            # Mobile viewport test for overflow
            mobile_ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
            mobile_ctx.add_init_script(f"localStorage.setItem('air-theme', '{theme}');")
            mpg = mobile_ctx.new_page()
            mpg.goto(f'http://127.0.0.1:{PORT}/', wait_until='load')
            if '/air-login' in mpg.url:
                mpg.fill('#username', U)
                mpg.fill('#password', P)
                mpg.click('.login-submit')
                mpg.wait_for_load_state('load')
            mpg.wait_for_timeout(2000)
            mpg.evaluate(f"window.__scanner = ({SCAN_SCRIPT})();")

            report[f"{theme}_mobile"] = {}
            for sec_id, sec_name in SECTIONS:
                mpg.evaluate(f"""(s) => {{
                    const a = document.querySelector(`.nav-menu a[data-section="${{s}}"]`);
                    if (a) a.click();
                }}""", sec_id)
                mpg.wait_for_timeout(1000)
                mres = mpg.evaluate(f"window.__scanner.checkSection('{sec_id}')")
                report[f"{theme}_mobile"][sec_id] = {
                    'overflows': mres.get('overflows', []),
                    'brokenControls': mres.get('brokenControls', [])
                }

        with open('.tools/comprehensive_audit_result.json', 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        print("Comprehensive audit finished, saved to .tools/comprehensive_audit_result.json")

if __name__ == '__main__':
    run_comprehensive_audit()
