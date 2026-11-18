# -*- coding: utf-8 -*-
"""验证重做结果：有色按钮保留色相、文字对比度达标；登录页按钮白字可见"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18982
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}


def parse(c):
    c = c.strip()
    if c.startswith('rgb('):
        v = [int(x) for x in c[4:-1].split(',')]
        return v[0], v[1], v[2], 1.0
    v = [float(x) for x in c[c.index('(') + 1:-1].split(',')]
    return int(v[0]), int(v[1]), int(v[2]), (v[3] if len(v) > 3 else 1.0)


def over(fg, a, bg=(238, 242, 248)):
    """把半透明前景合成到页面底色上，得到实际观感色"""
    return tuple(int(fg[i] * a + bg[i] * (1 - a)) for i in range(3))


def lum(c):
    def f(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])


def contrast(c1, c2):
    l1, l2 = lum(c1), lum(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


CHECK = [
    ('devices', ['.save-button', '.delete-button', '.kick-button', 'input']),
    ('proxyweb', ['.primary-button', '.secondary-button', '.action-button']),
    ('monitor', ['#monitor-refresh']),
    ('proxyweb', ['.latency-tag', '.mode-tag']),
]

JS = """(sel) => {
  const el = document.querySelector(sel);
  if (!el) return {missing: true};
  const cs = getComputedStyle(el);
  return {bg: cs.backgroundColor, color: cs.color, radius: cs.borderTopLeftRadius,
          text: (el.textContent || '').trim().slice(0, 14)};
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1500, 'height': 1000}, extra_http_headers=HDR)
    ctx.add_init_script("localStorage.setItem('air-theme','light');")
    pg = ctx.new_page()
    pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
    pg.wait_for_timeout(2500)
    for sec, sels in CHECK:
        pg.evaluate("() => { const a=document.querySelector('.nav-menu a[data-section=\"%s\"]'); if(a) a.click(); }" % sec)
        pg.wait_for_timeout(3200)
        for sel in sels:
            r = pg.evaluate(JS, sel)
            if r.get('missing'):
                print('  %-20s (没有此元素)' % sel)
                continue
            fg = parse(r['color'])
            bgc = parse(r['bg'])
            eff = over(bgc[:3], bgc[3])
            cr = contrast(fg[:3], eff)
            flag = 'OK' if cr >= 3.0 else '!! 对比度偏低'
            print('  [%-9s] %-18s 底=%-22s 字=%-18s 合成底=%-16s 对比度=%.2f  r=%-5s %s'
                  % (sec, sel, r['bg'], r['color'], 'rgb%s' % (eff,), cr, r['radius'], flag))
    ctx.close()
    # 登录页
    ctx2 = b.new_context(viewport={'width': 1280, 'height': 900})
    pg2 = ctx2.new_page()
    pg2.goto('http://127.0.0.1:%d/air-login' % PORT, wait_until='load', timeout=45000)
    pg2.wait_for_timeout(2200)
    r = pg2.evaluate(JS, '.login-submit')
    fg, bgc = parse(r['color']), parse(r['bg'])
    eff = over(bgc[:3], bgc[3])
    print('  [%-9s] %-18s 底=%-22s 字=%-18s 合成底=%-16s 对比度=%.2f  r=%-5s %s'
          % ('登录页', '.login-submit', r['bg'], r['color'], 'rgb%s' % (eff,),
             contrast(fg[:3], eff), r['radius'],
             'OK' if contrast(fg[:3], eff) >= 3.0 else '!! 偏低'))
    b.close()
