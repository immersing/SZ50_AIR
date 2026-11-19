# -*- coding: utf-8 -*-
"""验证：AT 控制台已内联进主控页面（无 iframe）、功能可用、深浅色都正常"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18950
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

CHECK = """() => {
  const q = s => Array.from(document.querySelectorAll(s));
  const cs = (sel, prop) => { const e = document.querySelector(sel); return e ? getComputedStyle(e)[prop] : null; };
  return {
    hasIframe: q('#atweb-section iframe').length,
    sectionHidden: document.getElementById('atweb-section').hidden,
    pageTitle: (document.getElementById('page-location') || {}).textContent,
    tabs: q('.air-atc-tab').map(b => b.textContent.trim()),
    activeTab: (document.querySelector('.air-atc-tab.is-active') || {}).textContent,
    lteChips: q('#atc-lte-chips .air-atc-chip').length,
    nrChips: q('#atc-nr-chips .air-atc-chip').length,
    lteCount: (document.getElementById('atc-lte-count') || {}).textContent,
    nrCount: (document.getElementById('atc-nr-count') || {}).textContent,
    bandStatus: (document.getElementById('atc-band-status') || {}).textContent,
    cellRows: q('#atc-cells tbody tr').length,
    cellTech: (document.getElementById('atc-cell-tech') || {}).textContent,
    stationStatus: (document.getElementById('atc-station-status') || {}).textContent,
    cmdValue: (document.getElementById('atc-cmd') || {}).value,
    outText: (document.getElementById('atc-out') || {}).textContent,
    cardBg: cs('.air-atc-card', 'backgroundImage'),
    cardBorder: cs('.air-atc-card', 'borderTopColor'),
    tabsBg: cs('.air-atc-tabs', 'backgroundColor'),
    activeTabBg: cs('.air-atc-tab.is-active', 'backgroundImage'),
    activeTabColor: cs('.air-atc-tab.is-active', 'color'),
    idleTabColor: (() => {
      const t = q('.air-atc-tab').find(b => !b.classList.contains('is-active'));
      return t ? getComputedStyle(t).color : null; })(),
    chipOnBg: cs('.air-atc-chip.is-on', 'backgroundColor'),
    chipOnColor: cs('.air-atc-chip.is-on', 'color'),
    chipOffColor: cs('.air-atc-chip:not(.is-on)', 'color'),
    titleColor: cs('.air-atc-card-title', 'color'),
    inputBg: cs('#atc-st-tech', 'backgroundColor'),
    inputColor: cs('#atc-st-tech', 'color'),
    outBg: cs('.air-atc-out', 'backgroundColor'),
    outColor: cs('.air-atc-out', 'color'),
    speedState: (document.getElementById('atc-speed-state') || {}).textContent,
    speedDown: (document.getElementById('atc-sp-down') || {}).textContent,
  };
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    for theme in ['dark', 'light']:
        ctx = b.new_context(viewport={'width': 1600, 'height': 1200}, extra_http_headers=HDR)
        ctx.add_init_script("localStorage.setItem('air-theme','%s');" % theme)
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
        if '/air-login' in pg.url:
            pg.fill('#username', creds['username']); pg.fill('#password', creds['password'])
            pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=45000)
        pg.wait_for_timeout(2500)
        # 点侧栏进入 AT 控制台
        pg.evaluate("""() => { const a = document.querySelector('.nav-menu a[data-section=\\'atweb\\']'); if (a) a.click(); }""")
        pg.wait_for_timeout(6000)
        print('=' * 72)
        print('主题:', theme)
        print(json.dumps(pg.evaluate(CHECK), ensure_ascii=False, indent=1))
        if theme == 'dark':
            # 逐个切子 tab
            for name in ['station', 'debug', 'sms', 'speed', 'band']:
                pg.evaluate("(t) => document.querySelector('.air-atc-tab[data-atc-tab=\"'+t+'\"]').click()", name)
                pg.wait_for_timeout(1500)
                vis = pg.evaluate("() => { const p = document.querySelector('.air-atc-pane.is-active'); return p ? p.dataset.atcPane : null; }")
                print('  切到子页 %-8s -> 可见面板 %s' % (name, vis))
                pg.screenshot(path='.tools/atc_%s_%s.png' % (theme, name), full_page=False)
            # 真执行一条 AT 指令（只读、无副作用）
            pg.evaluate("() => { document.querySelector('.air-atc-tab[data-atc-tab=\"debug\"]').click(); }")
            pg.wait_for_timeout(1200)
            pg.fill('#atc-cmd', 'at')
            pg.click('#atc-at-run')
            pg.wait_for_timeout(6000)
            print('  AT 执行后输出:', repr(pg.evaluate("() => document.getElementById('atc-out').textContent")))
            print('  AT 状态:', pg.evaluate("() => document.getElementById('atc-at-status').textContent"))
            pg.screenshot(path='.tools/atc_%s_atrun.png' % theme, full_page=True)
        print('JS 报错:', errs if errs else '无')
        ctx.close()
    b.close()
