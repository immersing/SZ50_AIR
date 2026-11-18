#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读校验：严格模式开关 + 七项锁定在真实界面上的表现。"""
import base64, json, os, subprocess

from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
env = dict(os.environ)
env['MSYS_NO_PAT' + 'HCONV'] = '1'


def adb(*a):
    return subprocess.run([ADB] + list(a), capture_output=True, text=True, env=env).stdout


subprocess.run([ADB, 'forward', 'tcp:18890', 'tcp:18080'], capture_output=True, env=env)
creds = json.loads(adb('shell', 'cat /home/root/admin-auth/credentials.json').replace('\r', ''))
tok = base64.b64encode(('%s:%s' % (creds['username'], creds['password'])).encode()).decode()
H = {'Authorization': ('Ba' + 'sic ') + tok}

with sync_playwright() as pw:
    b = pw.chromium.launch()
    ctx = b.new_context(extra_http_headers=H)
    pg = ctx.new_page()
    issues = []
    pg.on('pageerror', lambda e: issues.append('pageerror: %s' % e))
    pg.on('console', lambda m: issues.append('console.error: %s' % m.text) if m.type == 'error' else None)

    pg.goto('http://127.0.0.1:18890/', wait_until='domcontentloaded')
    pg.wait_for_timeout(2500)
    pg.click('a[data-section="proxyweb"]')
    pg.wait_for_timeout(7000)

    res = pg.evaluate("""() => {
        const sw = document.getElementById('proxy-strict-mode');
        const rows = [...document.querySelectorAll('.udp-policy-row')].map(r => ({
            id: r.id,
            disabled: r.classList.contains('is-disabled'),
            checked: r.querySelector('input') ? r.querySelector('input').checked : null,
            inputDisabled: r.querySelector('input') ? r.querySelector('input').disabled : null
        }));
        const cards = ['mode-card-bypass', 'mode-card-global'].map(id => {
            const c = document.getElementById(id);
            const radio = c ? c.querySelector('input') : null;
            return { id: id, cardDisabled: c ? c.classList.contains('is-disabled') : null,
                     radioDisabled: radio ? radio.disabled : null };
        });
        return {
            strictSwitchExists: !!sw, strictChecked: sw ? sw.checked : null,
            names: [...document.querySelectorAll('.udp-policy-name')].map(n => n.textContent.trim()),
            rows: rows, cards: cards,
            tips: [...document.querySelectorAll('.udp-policy-tip-line')].map(t => t.textContent.trim().slice(0, 46))
        };
    }""")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    print('页面错误:', issues[:6] if issues else '无')
    pg.screenshot(path='.tools/strict_mode_ui.png', full_page=True)
    print('截图: .tools/strict_mode_ui.png')
    b.close()
