# -*- coding: utf-8 -*-
"""诊断：① 电池页四行对齐/间距 ② 速率与配额下方空白 ③ 全站按钮与滑块的圆角/配色 ④ 网络概览卡片底色差异"""
import subprocess, json

ADB = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'
subprocess.run([ADB, 'forward', 'tcp:18899', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 2560, 'height': 1300})
    pg = ctx.new_page()
    pg.goto('http://127.0.0.1:18899/', wait_until='load', timeout=45000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P)
        pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=30000)
    pg.wait_for_timeout(2500)

    print('########## ① 电池页四行：结构与对齐 ##########')
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"chargeweb\"]');a&&a.click()}")
    pg.wait_for_timeout(5000)
    d1 = pg.evaluate("""() => {
      const rows = [...document.querySelectorAll('.air-charge-card .air-charge-field-row, .air-charge-card .air-charge-switch-row, .air-charge-card > *')];
      const out = [];
      rows.forEach(r => {
        const rr = r.getBoundingClientRect();
        if (rr.height < 20) return;
        const kids = [...r.children].map(k => { const kk = k.getBoundingClientRect();
          return {cls: String(k.className).split(' ')[0] || k.tagName, left: Math.round(kk.left), top: Math.round(kk.top),
                  w: Math.round(kk.width), h: Math.round(kk.height),
                  txt: (k.textContent||'').trim().slice(0, 16), align: getComputedStyle(k).textAlign,
                  just: getComputedStyle(k).justifyContent}; });
        out.push({cls: String(r.className).split(' ').slice(0,2).join('.'), top: Math.round(rr.top), h: Math.round(rr.height),
                  pad: getComputedStyle(r).padding, mb: getComputedStyle(r).marginBottom, kids: kids});
      });
      return out.slice(0, 8);
    }""")
    for r in d1:
        print('  %-40s top=%-5s h=%-4s pad=%-14s' % (r['cls'], r['top'], r['h'], r['pad']))
        for k in r['kids']:
            print('        %-22s left=%-5s w=%-5s align=%-7s just=%-14s %s' %
                  (k['cls'][:22], k['left'], k['w'], k['align'], k['just'][:14], k['txt']))

    print()
    print('########## ② 速率与配额卡片下方空白 ##########')
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"devices\"]');a&&a.click()}")
    pg.wait_for_timeout(5000)
    print(json.dumps(pg.evaluate("""() => {
      const p = document.querySelector('#devices-section .limits-panel');
      if (!p) return 'none';
      const c = p.closest('.info-card, .devices-shell > *') || p.parentElement;
      const cs = getComputedStyle(p);
      let after = p.nextElementSibling;
      return {panel: {pad: cs.padding, margin: cs.margin, h: Math.round(p.getBoundingClientRect().height)},
              父: String(c.className).slice(0,40),
              卡片底部留白: (() => { const pr = p.getBoundingClientRect(), cr = c.getBoundingClientRect();
                              return Math.round(cr.bottom - pr.bottom); })(),
              父后面还有: after ? String(after.className).slice(0,40) : '无'};
    }"""), ensure_ascii=False, indent=2))

    print()
    print('########## ③ 全站按钮 / 滑块的圆角与配色（去重） ##########')
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"dashboard\"]');a&&a.click()}")
    pg.wait_for_timeout(2500)
    for sec in ['dashboard', 'monitor', 'devices', 'clashweb', 'usbmodeweb', 'tfcweb', 'chargeweb', 'clashui']:
        pg.evaluate("(s)=>{const a=document.querySelector('a[data-section=\"'+s+'\"]');if(a)a.click()}", sec)
        pg.wait_for_timeout(3200)
        r3 = pg.evaluate("""(s) => {
          const set = {};
          document.querySelectorAll('#' + s + '-section .btn, #' + s + '-section button:not(.btn), #' + s + '-section .toggle-switch, #' + s + '-section .slider, #' + s + '-section .toggle-slider').forEach(e => {
            const c = getComputedStyle(e);
            if (e.getBoundingClientRect().width < 8) return;
            const key = e.tagName.toLowerCase() + '|' + c.borderRadius + '|' + c.backgroundColor + '|' + c.color;
            set[key] = (set[key] || 0) + 1;
          });
          return Object.entries(set).map(([k, v]) => v + '×  ' + k);
        }""", sec)
        print('  --- %s (%d 种)' % (sec, len(r3)))
        for x in sorted(r3, reverse=True)[:7]:
            print('      %s' % x)

    print()
    print('########## ④ 网络概览卡片底色差异 ##########')
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"dashboard\"]');a&&a.click()}")
    pg.wait_for_timeout(3500)
    print(json.dumps(pg.evaluate("""() => {
      return [...document.querySelectorAll('#dashboard-section .info-card, #dashboard-section .stat-card, #dashboard-section .wifi-identity, #dashboard-section [class*=wifi]')]
        .map(e => { const c = getComputedStyle(e), r = e.getBoundingClientRect();
          return {cls: String(e.className).split(' ').slice(0,2).join('.'), w: Math.round(r.width), h: Math.round(r.height),
                  bg: (c.backgroundImage !== 'none' ? c.backgroundImage.slice(0,58) : c.backgroundColor),
                  bd: c.borderColor, sh: c.boxShadow.slice(0, 40)};
        });
    }"""), ensure_ascii=False, indent=2))
    b.close()
