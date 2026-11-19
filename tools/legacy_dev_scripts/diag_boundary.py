# -*- coding: utf-8 -*-
"""根因验证：① body 高度不足视口 → html 背景透出（分界线）② 图表容器尺寸/是否画出来"""
import subprocess, json

ADB = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'
subprocess.run([ADB, 'forward', 'tcp:18899', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']
BASE = 'http://127.0.0.1:18899'

PROBE = """() => {
  const g = el => el ? getComputedStyle(el) : null;
  const b = document.body, h = document.documentElement;
  const br = b.getBoundingClientRect();
  const out = {
    vh: innerHeight, vw: innerWidth,
    htmlBg: g(h).backgroundColor, bodyBg: g(b).backgroundColor,
    bodyH: Math.round(br.height), bodyBottom: Math.round(br.bottom),
    docH: h.scrollHeight,
    bodyMinH: g(b).minHeight,
    gapBelowBody: Math.round(innerHeight - br.bottom)   // >0 就是露出 html 背景的高度
  };
  // 图表容器（不过滤尺寸）
  out.charts = [];
  document.querySelectorAll('svg,canvas').forEach(el => {
    const r = el.getBoundingClientRect();
    if (el.id === 'air-bg') return;
    out.charts.push({tag: el.tagName, w: Math.round(r.width), h: Math.round(r.height),
                     kids: el.tagName === 'svg' ? el.querySelectorAll('*').length : -1,
                     cls: (el.getAttribute('class') || '').slice(0, 30)});
  });
  // 折线图容器本身
  out.containers = [];
  ['proxy-chart-container', 'direct-chart-container', 'speed-chart-container'].forEach(id => {
    const el = document.getElementById(id);
    if (el) { const r = el.getBoundingClientRect();
      out.containers.push(id + ' ' + Math.round(r.width) + 'x' + Math.round(r.height) + ' 子=' + el.children.length); }
  });
  return out;
}"""

from playwright.sync_api import sync_playwright

# 用户的屏：内屏 1920x1080@165 / 外接 HKC 2K（主）。浏览器满屏视口高约 1300
VPS = [(1440, 900), (2560, 1300)]
SECS = [('dashboard', '网络概览'), ('chargeweb', '电池设置'), ('clashui', '系统设置'),
        ('clashweb', '网络与SIM'), ('tfcweb', '流量管理'), ('usbmodeweb', 'WiFi设置')]

with sync_playwright() as p:
    b = p.chromium.launch()
    for vw, vh in VPS:
        ctx = b.new_context(viewport={'width': vw, 'height': vh})
        pg = ctx.new_page()
        pg.goto(BASE + '/', wait_until='load', timeout=45000)
        if '/air-login' in pg.url:
            pg.fill('#username', U); pg.fill('#password', P)
            pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=30000)
        pg.wait_for_timeout(2500)
        print('\n########## 视口 %sx%s ##########' % (vw, vh))
        for sec, name in SECS:
            pg.evaluate("(s)=>{const a=document.querySelector('a[data-section=\"'+s+'\"]');if(a)a.click()}", sec)
            pg.wait_for_timeout(3000)
            d = pg.evaluate(PROBE)
            flag = '  <<< 分界线！露出 %.0fpx ' % d['gapBelowBody'] if d['gapBelowBody'] > 2 else ''
            print('\n-- %s [%s]%s' % (name, sec, flag))
            print('   html背景=%s  body背景=%s  body高=%s 视口高=%s min-height=%s' %
                  (d['htmlBg'], d['bodyBg'], d['bodyH'], d['vh'], d['bodyMinH']))
            print('   图表: %s' % (d['charts'] if d['charts'] else '无'))
            if d['containers']: print('   折线容器: %s' % d['containers'])
            if d['gapBelowBody'] > 2:
                pg.screenshot(path='.tools/gap_%s_%s.png' % (vh, sec))
        ctx.close()
    b.close()
print('\n截图: .tools/gap_<视口高>_<页>.png')
