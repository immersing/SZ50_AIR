# -*- coding: utf-8 -*-
"""验证：访客入口 / 访客只读收敛 / 顶栏身份切换 / 切换信道只弹一次框 / 登录页卡片透明"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18996
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
ADMIN_HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

NAV_JS = """() => Array.from(document.querySelectorAll('.nav-menu a[data-section]'))
    .map(a => a.dataset.section)"""

TOPBAR_JS = """() => {
  const btn = document.getElementById('identity-btn');
  return {
    role: document.documentElement.getAttribute('data-role'),
    initial: btn ? (btn.querySelector('b') || {}).textContent : null,
    label: btn ? (btn.querySelector('span') || {}).textContent : null,
    menuItems: Array.from(document.querySelectorAll('#identity-menu button')).map(b => b.textContent),
    note: (document.querySelector('.identity-note') || {}).textContent || null,
  };
}"""

with sync_playwright() as p:
    b = p.chromium.launch()

    # ---------- 阶段 1：登录页（未登录）----------
    ctx = b.new_context(viewport={'width': 1500, 'height': 1000})
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
    print('登录页 URL:', pg.url)
    print('访客入口存在:', pg.evaluate("() => !!document.querySelector('.visitor-enter')"))
    print('访客入口文案:', pg.evaluate("() => (document.querySelector('.visitor-enter')||{}).textContent"))
    print('卡片背景:', pg.evaluate("() => getComputedStyle(document.querySelector('.login-card')).backgroundImage"))
    print('卡片 blur:', pg.evaluate("() => getComputedStyle(document.querySelector('.login-card')).backdropFilter"))
    pg.screenshot(path='.tools/login_visitor_entry.png', full_page=False)

    # ---------- 阶段 2：点「以访客身份浏览」 ----------
    pg.click('.visitor-enter')
    pg.wait_for_load_state('load', timeout=45000)
    pg.wait_for_timeout(3500)
    print('\n进入后台 URL:', pg.url)
    print('顶栏:', json.dumps(pg.evaluate(TOPBAR_JS), ensure_ascii=False))
    print('可见分页:', pg.evaluate(NAV_JS))
    print('受限分页是否还在:', pg.evaluate("() => ['proxyweb','atweb','terminalweb','atcommand','clashui'].filter(s => !!document.querySelector('.nav-menu a[data-section=\"'+s+'\"]'))"))
    api = pg.evaluate("""async () => {
        const post = await fetch('/air-api/wifi/channel', {method:'POST', headers:{'Content-Type':'application/json'}, body:'{}'});
        const proxy = await fetch('/air-api/proxy/nodes');
        const native = await fetch('/api/get/network');
        const mon = await fetch('/air-api/monitor');
        const who = await fetch('/air-api/whoami');
        return {post: post.status, proxy: proxy.status, native: native.status, monitor: mon.status, whoami: who.status, whoBody: await who.text()};
    }""")
    print('访客 API 实测:', json.dumps(api, ensure_ascii=False))
    # 深链接到受限分页应被拉回
    pg.evaluate("() => { window.location.hash = '#atweb'; }")
    pg.wait_for_timeout(1200)
    print('深链接 #atweb 后停在:', pg.evaluate("() => window.location.hash"))
    pg.screenshot(path='.tools/visitor_home.png', full_page=False)
    print('访客态 JS 报错:', errs if errs else '无')
    ctx.close()

    # ---------- 阶段 3：管理员 + 切换信道弹框次数 ----------
    ctx2 = b.new_context(viewport={'width': 1500, 'height': 1100}, extra_http_headers=ADMIN_HDR)
    pg2 = ctx2.new_page()
    errs2, dialogs = [], []
    pg2.on('pageerror', lambda e: errs2.append(str(e)))
    pg2.on('dialog', lambda d: (dialogs.append(d.message), d.dismiss()))
    pg2.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
    pg2.wait_for_timeout(3000)
    print('\n[管理员] 顶栏:', json.dumps(pg2.evaluate(TOPBAR_JS), ensure_ascii=False))
    print('[管理员] 可见分页数:', pg2.evaluate("() => document.querySelectorAll('.nav-menu a[data-section]').length"))
    # 切到 WiFi 页，点「应用」信道按钮，数确认框
    pg2.evaluate("""() => { const a=document.querySelector('.nav-menu a[data-section=\\'usbmodeweb\\']'); if(a) a.click(); }""")
    pg2.wait_for_timeout(5000)
    dialogs.clear()
    clicked = pg2.evaluate("""() => {
        const b = document.getElementById('apply-channel');
        if (!b) return 'missing';
        if (b.disabled) return 'disabled';
        b.click();
        return 'clicked';
    }""")
    pg2.wait_for_timeout(1800)
    print('[管理员] 点「应用」信道 ->', clicked, '| 确认框弹出次数:', len(dialogs))
    for m in dialogs:
        print('   dialog:', m[:60])
    print('[管理员] JS 报错:', errs2 if errs2 else '无')
    pg2.screenshot(path='.tools/admin_identity.png', full_page=False)
    ctx2.close()
    b.close()
