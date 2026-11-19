# -*- coding: utf-8 -*-
"""直接列出所有含 toggle-slider 的规则 + 伪类匹配布尔值。只读。"""
import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18902
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

JS = r"""
() => {
  const mi = document.querySelector('#switch-mode input');
  const ms = mi.nextElementSibling;
  const all = [];
  let sheets = 0, rules = 0, errs = [];
  for (const sheet of document.styleSheets) {
    sheets++;
    let rs; try { rs = sheet.cssRules; } catch (e) { errs.push(sheet.href + ' :: ' + e.name); continue; }
    for (const r of rs) { rules++;
      if (!r.selectorText) continue;
      const s = r.selectorText;
      if (!/toggle-slider|\.slider|toggle-switch/.test(s)) continue;
      all.push({sheet: (sheet.href||'inline').split('/').pop(),
                sel: s.replace(/\s+/g,' ').slice(0,96),
                bg: r.style.background || r.style.backgroundColor || '',
                imp: r.style.getPropertyPriority('background') || r.style.getPropertyPriority('background-color') || ''});
    }
  }
  return {sheets, rules, errs,
    probe: {
      is_checked: mi.checked,
      matches_checked_sibling: ms.matches('input:checked + .toggle-slider'),
      matches_dark_class: ms.matches('html[data-theme="dark"] .toggle-slider'),
      computed: getComputedStyle(ms).backgroundColor
    },
    all};
}
"""
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1600, 'height': 1000})
    ctx.add_init_script("localStorage.setItem('air-theme','dark');")
    pg = ctx.new_page()
    pg.goto(f'http://127.0.0.1:{PORT}/', wait_until='load', timeout=40000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P); pg.click('.login-submit')
        pg.wait_for_load_state('load', timeout=40000)
    pg.wait_for_timeout(2500)
    pg.evaluate("""()=>{const a=document.querySelector('.nav-menu a[data-section="usbmodeweb"]'); if(a) a.click();}""")
    pg.wait_for_timeout(3000)
    r = pg.evaluate(JS)
    print('样式表数:', r['sheets'], ' 规则总数:', r['rules'], ' 读取失败:', r['errs'])
    print('探针:', json.dumps(r['probe'], ensure_ascii=False))
    print('--- 含 slider 的规则 ---')
    for it in r['all']:
        print(f"  [{it['sheet']:<22}] {it['sel']:<70} {it['bg']} {'!'+it['imp'] if it['imp'] else ''}")
    b.close()
