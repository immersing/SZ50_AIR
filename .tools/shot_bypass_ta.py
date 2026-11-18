# -*- coding: utf-8 -*-
"""生成「代理排除名单」输入框在深色下的 改前(模拟) / 改后(实际) 元素级截图对照。
改前态 = 注入旧样式还原浏览器默认深灰底 + .node-textarea 的深色字。"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18933
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

OLD = """
/* 用更高的特异性压过我刚加的那条，还原改前的表现 */
html[data-theme="dark"] .air-inner textarea.node-textarea,
html[data-theme="dark"] .air-inner textarea.node-textarea:focus {
  background: rgb(59,59,59) !important;   /* 改前：浏览器 UA 默认深灰底 */
  color: #1e293b !important;             /* 改前：.node-textarea 的深色字 */
  border-color: #cbd5e1 !important;
  box-shadow: none !important;
}
html[data-theme="dark"] .air-inner textarea.node-textarea::placeholder { color: rgb(117,117,117) !important; }
"""

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1600, 'height': 1200}, extra_http_headers=HDR)
    ctx.add_init_script("localStorage.setItem('air-theme','dark');")
    pg = ctx.new_page()
    pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
    if '/air-login' in pg.url:
        pg.fill('#username', creds['username']); pg.fill('#password', creds['password'])
        pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=45000)
    pg.wait_for_timeout(2500)
    pg.evaluate("""() => { const a=document.querySelector('.nav-menu a[data-section=\\'proxyweb\\']'); if(a)a.click(); }""")
    pg.wait_for_timeout(6000)
    pg.eval_on_selector('#bypass-textarea', "el => el.scrollIntoView({block:'center'})")
    pg.wait_for_timeout(800)

    def shot(path, label):
        el = pg.query_selector('#bypass-textarea')
        el.screenshot(path=path)
        st = pg.evaluate("""() => { const el=document.getElementById('bypass-textarea');
            const cs=getComputedStyle(el); const w=el.clientWidth, h=el.clientHeight;
            // 用 canvas 统计框内像素
            return {bg: cs.backgroundColor, color: cs.color, w, h, text: (el.value||'').split('\\n')[0]}; }""")
        print(label, json.dumps(st, ensure_ascii=False))

    h = pg.add_style_tag(content=OLD)
    pg.wait_for_timeout(600)
    shot('.tools/bypass_ta_before.png', '改前(模拟)')
    pg.evaluate("(el) => el.remove()", h)
    pg.wait_for_timeout(600)
    shot('.tools/bypass_ta_after.png', '改后(实际)')
    b.close()
