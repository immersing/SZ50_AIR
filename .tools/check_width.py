# -*- coding: utf-8 -*-
"""对比各页「内容容器实际宽度」——找出三个原厂页为什么会显得窄"""
import subprocess, json

ADB = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'
subprocess.run([ADB, 'forward', 'tcp:18899', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']
BASE = 'http://127.0.0.1:18899'

PROBE = """() => {
  const mc = document.querySelector('.main-content');
  const mcR = mc ? mc.getBoundingClientRect() : null;
  // 找主内容区里最外层的"内容容器"：shell / container
  const shell = document.querySelector('.main-content .monitor-shell, .main-content .devices-shell, .main-content .proxy-shell, .main-content .charge-shell, .main-content .sim-shell, .main-content .wifi-shell, .main-content .liuliang-shell, .main-content .air-system-shell, .main-content .container');
  let s = null;
  if (shell) {
    const r = shell.getBoundingClientRect(), cs = getComputedStyle(shell);
    s = {cls: shell.className.split(' ')[0], w: Math.round(r.width),
         maxW: cs.maxWidth, ml: cs.marginLeft, pl: cs.paddingLeft, gap: Math.round(r.left - (mcR ? mcR.left : 0))};
  }
  // 主内容区里第一张"大卡片"的宽度
  let cardW = null, cardCls = null;
  const cards = document.querySelectorAll('[class*=stats-box],[class*=setting-group],[class*=info-card],[class*=stat-card],[class*=setting-card],[class*=chart-section]');
  for (const c of cards) {
    const r = c.getBoundingClientRect();
    if (r.width > 100 && r.height > 60) { cardW = Math.round(r.width); cardCls = c.className.split(' ')[0]; break; }
  }
  return {vw: innerWidth, mainW: mcR ? Math.round(mcR.width) : null, mainLeft: mcR ? Math.round(mcR.left) : null,
          shell: s, card: cardCls + ' ' + cardW};
}"""

from playwright.sync_api import sync_playwright

PAGES = [('dashboard', '网络概览'), ('monitor', '状态监测'), ('devices', '连接设备'),
         ('proxyweb', '代理设置'), ('chargeweb', '电池设置'), ('clashui', '系统设置'),
         ('clashweb', '网络与SIM'), ('usbmodeweb', 'WiFi设置'), ('tfcweb', '流量管理')]

with sync_playwright() as p:
    b = p.chromium.launch()
    for vw, vh in [(1440, 900), (2560, 1300)]:
        ctx = b.new_context(viewport={'width': vw, 'height': vh})
        pg = ctx.new_page()
        pg.goto(BASE + '/', wait_until='load', timeout=45000)
        if '/air-login' in pg.url:
            pg.fill('#username', U); pg.fill('#password', P)
            pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=30000)
        pg.wait_for_timeout(2500)
        print('\n########## 视口 %s（主内容区应铺满） ##########' % vw)
        print('%-12s %-8s %-30s %-10s %s' % ('页面', '主区宽', '内容容器', 'max-width', '首张大卡片'))
        for sec, name in PAGES:
            pg.evaluate("(s)=>{const a=document.querySelector('a[data-section=\"'+s+'\"]');if(a)a.click()}", sec)
            pg.wait_for_timeout(2600)
            d = pg.evaluate(PROBE)
            sh = d['shell'] or {}
            print('%-12s %-8s %-30s %-10s %s' % (
                name, d['mainW'],
                '%s w=%s 左边距=%s' % (sh.get('cls', '?'), sh.get('w'), sh.get('gap')),
                sh.get('maxW'), d['card']))
        ctx.close()

    # 顺便：WiFi 页里"信道雷达/频域图谱"这几个卡片各自占多宽
    ctx = b.new_context(viewport={'width': 2560, 'height': 1300})
    pg = ctx.new_page()
    pg.goto(BASE + '/', wait_until='load', timeout=45000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P)
        pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=30000)
    pg.wait_for_timeout(2000)
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"usbmodeweb\"]');a&&a.click()}")
    pg.wait_for_timeout(4000)
    print('\n########## WiFi 设置页里的图表区块 ##########')
    print(pg.evaluate("""() => {
      const out = [];
      document.querySelectorAll('.radar-chart-container,.wifi-radar-card,[class*=chart],[class*=spectrum],svg').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width < 60 && r.height < 60) return;
        out.push((el.className || el.tagName) + '  ' + Math.round(r.width) + 'x' + Math.round(r.height));
      });
      return out.slice(0, 14);
    }"""))
    print('\n########## 全站出现「频谱 / 频域」字样的地方 ##########')
    print(pg.evaluate("""() => {
      const hits = [];
      document.querySelectorAll('*').forEach(el => {
        if (el.children.length) return;
        const t = (el.textContent || '').trim();
        if (/频谱|频域|图谱/.test(t)) hits.push(t.slice(0, 24) + '  [' + el.className + ']');
      });
      return hits;
    }"""))
    b.close()
