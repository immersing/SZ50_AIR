# -*- coding: utf-8 -*-
"""诊断这一轮：① 三页容器宽度与其它页的差异 ② 网速两子卡的间距 ③ 流量管理结构 ④ 各页内部不透明白块"""
import subprocess, json

ADB = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'
subprocess.run([ADB, 'forward', 'tcp:18899', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

from playwright.sync_api import sync_playwright

OPAQUE = """(root) => {
  const out = [];
  document.querySelectorAll(root + ' *').forEach(el => {
    const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    if (r.width < 120 || r.height < 30) return;
    const bi = cs.backgroundImage, bc = cs.backgroundColor;
    const hasImg = bi && bi !== 'none';
    let opaque = false, why = '';
    if (!hasImg) {
      const m = bc.match(/rgba?\\(([^)]+)\\)/);
      if (m) { const p = m[1].split(',').map(s => parseFloat(s)); opaque = p.length < 4 || p[3] > 0.9; why = bc; }
    } else if (!/rgba\\(/.test(bi)) {
      opaque = true; why = '渐变(无 alpha)';
    }
    if (opaque) out.push({t: el.tagName.toLowerCase() + '.' + String(el.className).split(' ').filter(Boolean).slice(0,2).join('.'),
                          why: why, w: Math.round(r.width), h: Math.round(r.height)});
  });
  return out.slice(0, 12);
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 2560, 'height': 1300})
    pg = ctx.new_page()
    pg.goto('http://127.0.0.1:18899/', wait_until='load', timeout=45000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P)
        pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=30000)
    pg.wait_for_timeout(2500)

    print('########## ① 各页「内容区」左右边界对比（2K 屏） ##########')
    for sec, name in [('monitor', '状态监测(参照)'), ('clashui', '系统设置(参照)'),
                      ('clashweb', '网络与SIM'), ('usbmodeweb', 'WiFi设置'), ('tfcweb', '流量管理')]:
        pg.evaluate("(s)=>{const a=document.querySelector('a[data-section=\"'+s+'\"]');if(a)a.click()}", sec)
        pg.wait_for_timeout(2600)
        d = pg.evaluate("""(s) => {
          const sec = document.getElementById(s + '-section');
          // 找该页最外层内容容器
          const cand = sec.querySelector('.container, .content-wrapper, .monitor-shell, .devices-shell, .air-system-shell, .charge-shell, .proxy-shell');
          if (!cand) return null;
          const r = cand.getBoundingClientRect();
          const c = getComputedStyle(cand);
          return {cls: cand.className.split(' ').slice(0,2).join('.'), left: Math.round(r.left), right: Math.round(r.right),
                  w: Math.round(r.width), maxW: c.maxWidth, cols: c.gridTemplateColumns.slice(0, 46)};
        }""", sec)
        print('  %-16s %s' % (name, d))

    print()
    print('########## ② 网速卡两个子卡的间距 ##########')
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"clashweb\"]');a&&a.click()}")
    pg.wait_for_timeout(4000)
    r2 = pg.evaluate("""() => {
      const box = document.querySelector('#clashweb-section .stats-box.sim-speed-box');
      const subs = [...box.querySelectorAll('.sim-speed-subcard')];
      const c = getComputedStyle(box);
      const rects = subs.map(e => { const r = e.getBoundingClientRect();
        return {left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width)}; });
      return {容器: Math.round(box.getBoundingClientRect().width), display: c.display,
              gap: c.gap, columnGap: c.columnGap, cols: c.gridTemplateColumns,
              子卡: rects, 子卡间距: rects.length > 1 ? rects[1].left - rects[0].right : null};
    }""")
    for k, v in r2.items():
        print('  %-10s %s' % (k, v))

    print()
    print('########## ③ 流量管理页结构（从上到下） ##########')
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"tfcweb\"]');a&&a.click()}")
    pg.wait_for_timeout(4500)
    r3 = pg.evaluate("""() => {
      const cont = document.querySelector('#tfcweb-section .container');
      return [...cont.children].map(e => {
        const r = e.getBoundingClientRect(), c = getComputedStyle(e);
        const kids = [...e.children].map(k => k.className.split(' ').slice(0,2).join('.') + '(' +
             Math.round(k.getBoundingClientRect().width) + 'x' + Math.round(k.getBoundingClientRect().height) + ')');
        return {cls: e.className.split(' ').slice(0,2).join('.'), top: Math.round(r.top),
                w: Math.round(r.width), h: Math.round(r.height), gridCol: c.gridColumn, kids: kids.slice(0, 6)};
      });
    }""")
    for x in r3:
        print('  %-34s top=%-5s %sx%s  grid-column=%s' % (x['cls'], x['top'], x['w'], x['h'], x['gridCol']))
        for k in x['kids']:
            print('         · %s' % k)

    print()
    print('########## ④ 内部「不透明白块」（周围透明、只有字的位置是白的） ##########')
    print('  --- 流量管理 ---')
    for x in pg.evaluate(OPAQUE, '#tfcweb-section'):
        print('     %-38s %-16s %sx%s' % (x['t'], x['why'][:16], x['w'], x['h']))
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"chargeweb\"]');a&&a.click()}")
    pg.wait_for_timeout(4500)
    print('  --- 电池设置 ---')
    for x in pg.evaluate(OPAQUE, '#chargeweb-section'):
        print('     %-38s %-16s %sx%s' % (x['t'], x['why'][:16], x['w'], x['h']))
    b.close()
