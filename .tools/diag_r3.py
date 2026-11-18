# -*- coding: utf-8 -*-
"""逐条测量用户这一轮反馈的元素：标题风格 / 卡片透明度 / 按钮文字溢出 / 代理非代理分隔"""
import subprocess, json

ADB = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'
subprocess.run([ADB, 'forward', 'tcp:18899', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']
BASE = 'http://127.0.0.1:18899'

PROBE = """(sel) => {
  const out = [];
  document.querySelectorAll(sel).forEach(el => {
    const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    out.push({
      t: el.tagName.toLowerCase() + '.' + String(el.className).split(' ').filter(Boolean).slice(0,2).join('.'),
      bg: cs.backgroundColor, bgImg: cs.backgroundImage.slice(0, 42),
      w: Math.round(r.width), h: Math.round(r.height),
      ovX: el.scrollWidth > el.clientWidth + 1, ovY: el.scrollHeight > el.clientHeight + 1,
      scrollW: el.scrollWidth, clientW: el.clientWidth,
      fs: cs.fontSize, fw: cs.fontWeight, color: cs.color,
      pad: cs.padding, mr: cs.margin, bd: cs.borderBottom, backdrop: cs.backdropFilter
    });
  });
  return out;
}"""

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 2560, 'height': 1300})
    pg = ctx.new_page()
    pg.goto(BASE + '/', wait_until='load', timeout=45000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P)
        pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=30000)
    pg.wait_for_timeout(3000)

    print('########## ① 标题风格：网络概览 vs 其它页 ##########')
    for s in ['#dashboard-section .page-heading', '#dashboard-section .page-heading h1',
              '#monitor-section .panel-heading h2', '#monitor-section .panel-heading p',
              '#dashboard-section .connection-banner']:
        for r in pg.evaluate(PROBE, s):
            print('  %-46s bg=%-22s %sx%s  字号=%s 字重=%s 色=%s' % (r['t'], r['bg'], r['w'], r['h'], r['fs'], r['fw'], r['color']))
            print('        margin=%s padding=%s 下边框=%s' % (r['mr'], r['pad'], r['bd'][:40]))

    print()
    print('########## ② 右边两个按钮（文字是否溢出卡片） ##########')
    for r in pg.evaluate(PROBE, '#dashboard-section .connection-actions .btn'):
        print('  %-30s bg=%-20s %sx%s 横向溢出=%s 纵向溢出=%s (scrollW %s / clientW %s)' %
              (r['t'], r['bg'], r['w'], r['h'], r['ovX'], r['ovY'], r['scrollW'], r['clientW']))
    for r in pg.evaluate(PROBE, '#dashboard-section .connection-banner'):
        print('  %-30s bg=%-20s %sx%s 横向溢出=%s' % (r['t'], r['bg'], r['w'], r['h'], r['ovX']))

    print()
    print('########## ③ 网络概览所有卡片的背景（找不透明的） ##########')
    for r in pg.evaluate(PROBE, '#dashboard-section .info-card, #dashboard-section .stat-card, #dashboard-section .cell-contract, #dashboard-section [class*=contract]'):
        print('  %-40s bg=%-24s backdrop=%-12s %sx%s' % (r['t'], r['bg'], r['backdrop'][:12], r['w'], r['h']))

    print()
    print('########## ④ 电池设置页卡片背景 ##########')
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"chargeweb\"]');a&&a.click()}")
    pg.wait_for_timeout(5000)
    for r in pg.evaluate(PROBE, '#chargeweb-section *, .charge-shell *'):
        if r['h'] > 40 and r['w'] > 200:
            print('  %-40s bg=%-24s backdrop=%-12s %sx%s' % (r['t'], r['bg'], r['backdrop'][:12], r['w'], r['h']))

    print()
    print('########## ⑤ 网络与SIM：代理 / 非代理两个子卡（中间要不要分隔线） ##########')
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"clashweb\"]');a&&a.click()}")
    pg.wait_for_timeout(5000)
    for r in pg.evaluate(PROBE, '#clashweb-section .sim-speed-subcard, #clashweb-section .sim-speed-box, #clashweb-section .sim-speed-head'):
        print('  %-42s bg=%-22s %sx%s  下边框=%s' % (r['t'], r['bg'], r['w'], r['h'], r['bd'][:60]))
    b.close()
