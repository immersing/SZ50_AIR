# -*- coding: utf-8 -*-
"""实测：用户报「全都没修好」的 5 项，到底在浏览器里是什么样"""
import subprocess, json, os

ADB = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'
subprocess.run([ADB, 'forward', 'tcp:18899', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']
BASE = 'http://127.0.0.1:18899'

PROBE = """() => {
  const g = el => el ? getComputedStyle(el) : null;
  const b = document.body, h = document.documentElement;
  const mc = document.querySelector('.main-content');
  const mcR = mc ? mc.getBoundingClientRect() : null;
  // 大面积元素里背景色与 body 不同的（= 用户看到的「分界线/色块」嫌疑）
  const su = [];
  document.querySelectorAll('.main-content *, body > *').forEach(el => {
    const s = g(el), r = el.getBoundingClientRect();
    if (!r.width || !r.height) return;
    const area = r.width * r.height;
    if (area < 6000) return;
    const bg = s.backgroundColor;
    if (bg === 'rgba(0, 0, 0, 0)' || bg === 'transparent') return;
    su.push({t: el.tagName + '.' + (el.className || '').toString().split(' ')[0],
             bg: bg, w: Math.round(r.width), h: Math.round(r.height),
             top: Math.round(r.top), bottom: Math.round(r.bottom), a: Math.round(area)});
  });
  su.sort((x, y) => y.a - x.a);
  // 卡片宽度取样
  const cards = [];
  document.querySelectorAll('[class*=card],[class*=panel-],[class*=box]').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.width > 60 && r.height > 30 && el.children.length)
      cards.push(Math.round(r.width) + 'x' + Math.round(r.height));
  });
  // 图表：svg / canvas 有没有内容
  const charts = [];
  document.querySelectorAll('svg,canvas').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.width < 80 || r.height < 40) return;
    const kids = el.tagName === 'svg' ? el.querySelectorAll('*').length : -1;
    charts.push({tag: el.tagName, w: Math.round(r.width), h: Math.round(r.height),
                 kids: kids, id: (el.id || '').slice(0, 26)});
  });
  return {
    bodyBg: g(b).backgroundColor, htmlBg: g(h).backgroundColor,
    bodyImg: (g(b).backgroundImage || '').slice(0, 90),
    htmlImg: (g(h).backgroundImage || '').slice(0, 90),
    vh: innerHeight, vw: innerWidth,
    docH: h.scrollHeight,
    mcBg: mc ? g(mc).backgroundColor : null,
    mc: mcR ? {w: Math.round(mcR.width), h: Math.round(mcR.height), top: Math.round(mcR.top), bottom: Math.round(mcR.bottom)} : null,
    suspects: su.slice(0, 8),
    cards: cards.slice(0, 14),
    charts: charts.slice(0, 12)
  };
}"""

from playwright.sync_api import sync_playwright

SECTIONS = [
    ('dashboard', '网络概览'), ('monitor', '状态监测'), ('devices', '连接设备'),
    ('proxyweb', '代理设置'), ('chargeweb', '电池设置'), ('clashweb', '网络与SIM'),
    ('tfcweb', '流量管理'), ('usbmodeweb', 'WiFi设置'), ('clashui', '系统设置'),
    ('atcommand', '快捷调试'), ('terminal', '网页终端'),
]

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1440, 'height': 900})
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)[:160]))
    pg.goto(BASE + '/', wait_until='load', timeout=45000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P)
        pg.click('.login-submit')
        pg.wait_for_load_state('load', timeout=30000)
    pg.wait_for_timeout(2500)
    print('登录后 URL:', pg.url)

    for sec, name in SECTIONS:
        ok = pg.evaluate("(s)=>{const a=document.querySelector('a[data-section=\"'+s+'\"]');if(!a)return false;a.click();return true}", sec)
        if not ok:
            print('\n===== %s (%s) 无导航项，跳过' % (name, sec)); continue
        pg.wait_for_timeout(3200)
        try:
            d = pg.evaluate(PROBE)
        except Exception as e:
            print('\n===== %s (%s) 采集失败 %s' % (name, sec, e)); continue
        print('\n===== %s [%s]' % (name, sec))
        print('  body背景  %s   html背景 %s' % (d['bodyBg'], d['htmlBg']))
        print('  视口 %sx%s doc高 %s | main-content %s bg=%s' % (d['vw'], d['vh'], d['docH'], d['mc'], d['mcBg']))
        if d['bodyImg']: print('  body背景图: %s' % d['bodyImg'])
        if d['htmlImg']: print('  html背景图: %s' % d['htmlImg'])
        print('  大面积色块(与body可能不同):')
        for s in d['suspects']:
            print('    %-40s bg=%-22s %sx%s top=%s bottom=%s' % (s['t'][:40], s['bg'], s['w'], s['h'], s['top'], s['bottom']))
        print('  卡片宽度: %s' % d['cards'])
        print('  图表(svg/canvas): %s' % d['charts'])
        pg.screenshot(path='.tools/now_%s.png' % sec, full_page=True)

    print('\n=== JS 报错 (%d 条) ===' % len(errs))
    for e in errs[:12]: print('  ', e)
    b.close()
