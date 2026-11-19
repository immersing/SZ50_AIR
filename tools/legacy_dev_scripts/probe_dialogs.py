# -*- coding: utf-8 -*-
"""诊断：系统设置的确认框（#confirmation）实际长什么样 vs WiFi 页的提示框（#wifi-toast）"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18995
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

DUMP = """(sel) => {
  const el = document.querySelector(sel);
  if (!el) return {missing: true};
  const cs = getComputedStyle(el);
  const box = el.getBoundingClientRect();
  const out = {sel, tag: el.tagName, cls: el.className, text: (el.textContent||'').trim().slice(0,60),
    display: cs.display, position: cs.position, zIndex: cs.zIndex,
    background: cs.backgroundColor, bgImage: cs.backgroundImage.slice(0,60),
    border: cs.border, borderRadius: cs.borderRadius, boxShadow: cs.boxShadow.slice(0,60),
    padding: cs.padding, backdrop: cs.backdropFilter,
    rect: [Math.round(box.width), Math.round(box.height), Math.round(box.x), Math.round(box.y)]};
  return out;
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1500, 'height': 1100}, extra_http_headers=HDR)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
    if '/air-login' in pg.url:
        pg.fill('#username', creds['username']); pg.fill('#password', creds['password'])
        pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=45000)
    pg.wait_for_timeout(2500)

    # 1) 系统设置页：点「重启系统」让确认框出现（只弹框、不点确认，不会真的重启）
    pg.evaluate("""() => { const a=document.querySelector('.nav-menu a[data-section=\\'clashui\\']'); if(a) a.click(); }""")
    pg.wait_for_timeout(3000)
    info = pg.evaluate("""() => {
      const btns = Array.from(document.querySelectorAll('#clashui-section button, .air-system-shell button'))
        .map(b => ({id: b.id, cls: b.className, text: (b.textContent||'').trim().slice(0,24)}));
      return btns.slice(0, 14);
    }""")
    print('系统设置页按钮:', json.dumps(info, ensure_ascii=False, indent=1))
    # 找重启按钮并点击（只显示弹框）
    clicked = pg.evaluate("""() => {
      const b = Array.from(document.querySelectorAll('button')).find(x => (x.textContent||'').includes('重启'));
      if (b) { b.click(); return b.id || b.className || 'clicked'; }
      return 'not-found';
    }""")
    print('点重启 ->', clicked)
    pg.wait_for_timeout(1200)
    print('\n[确认框遮罩 .confirmation]', json.dumps(pg.evaluate(DUMP, '.confirmation'), ensure_ascii=False))
    print('\n[确认框卡片 .dialog]', json.dumps(pg.evaluate(DUMP, '#confirmation .dialog'), ensure_ascii=False))
    print('\n[确认按钮 .dialog-confirm]', json.dumps(pg.evaluate(DUMP, '#confirmation .dialog-confirm'), ensure_ascii=False))
    print('\n[取消按钮 .dialog-cancel]', json.dumps(pg.evaluate(DUMP, '#confirmation .dialog-cancel'), ensure_ascii=False))
    print('\n[ #confirmation 是否有 .air-inner 祖先 ]',
          pg.evaluate("() => { const e=document.getElementById('confirmation'); return !!(e && e.closest('.air-inner')); }"))
    print('[ #confirmation 结构 ]', pg.evaluate("() => { const e=document.getElementById('confirmation'); return e ? e.outerHTML.slice(0,400) : null; }"))
    pg.screenshot(path='.tools/sys_confirm.png', full_page=False)

    # 2) WiFi 页：触发一个提示（不填网络名点应用 → 走 showToast，不会发请求）
    pg.evaluate("""() => { const a=document.querySelector('.nav-menu a[data-section=\\'usbmodeweb\\']'); if(a) a.click(); }""")
    pg.wait_for_timeout(4000)
    pg.evaluate("""() => { const i=document.getElementById('ssid-input'); if(i) i.value=''; const b=document.getElementById('apply-settings'); if(b) b.click(); }""")
    pg.wait_for_timeout(1200)
    print('\n[WiFi 页提示 #wifi-toast]', json.dumps(pg.evaluate(DUMP, '#wifi-toast'), ensure_ascii=False))
    print('[提示文字]', pg.evaluate("() => (document.getElementById('wifi-toast-text')||{}).textContent"))
    pg.screenshot(path='.tools/wifi_toast.png', full_page=False)
    print('\nJS 报错:', errs if errs else '无')
    b.close()
