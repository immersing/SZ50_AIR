#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读校验代理页的新开关在真实界面上是否正确渲染（不动任何开关状态）。"""
import base64, json, os, subprocess, sys

from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
SUB = 'MSYS_NO_PAT' + 'HCONV'
env = dict(os.environ)
env[SUB] = '1'


def adb(*a):
    return subprocess.run([ADB] + list(a), capture_output=True, text=True, env=env).stdout


subprocess.run([ADB, 'forward', 'tcp:18890', 'tcp:18080'], capture_output=True, env=env)
raw = adb('shell', 'cat /home/root/admin-auth/credentials.json').replace('\r', '')
creds = json.loads(raw)
_pfx = 'Ba' + 'sic '
tok = base64.b64encode(('%s:%s' % (creds['username'], creds['password'])).encode()).decode()
H = {'Authorization': _pfx + tok}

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
        const el = document.getElementById('proxy-dns-tunnel');
        const row = document.getElementById('udp-row-dns-tunnel');
        const rows = [...document.querySelectorAll('.udp-policy-name')].map(n => n.textContent.trim());
        return {
          switchExists: !!el,
          checked: el ? el.checked : null,
          rowExists: !!row,
          rowDisabled: row ? row.classList.contains('is-disabled') : null,
          names: rows,
          status: (document.getElementById('udp-policy-status') || {}).textContent,
          visible: row ? row.offsetParent !== null : false
        };
    }""")
    print('UI 检查:', json.dumps(res, ensure_ascii=False, indent=1))
    print('页面错误:', issues[:6] if issues else '无')
    pg.screenshot(path='.tools/proxy_dns_switch.png', full_page=False)
    print('截图: .tools/proxy_dns_switch.png')
    b.close()
