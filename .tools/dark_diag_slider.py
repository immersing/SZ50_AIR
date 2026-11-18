# -*- coding: utf-8 -*-
"""诊断：#switch-mode 的滑块轨道到底被哪些规则命中（含 checked 切换前后）。只读。"""
import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18901
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

JS = r"""
(force) => {
  const mi = document.querySelector('#switch-mode input');
  const ms = mi.nextElementSibling;
  if (force === 'off') mi.checked = false;
  if (force === 'on') mi.checked = true;
  const hits = [];
  for (const sheet of document.styleSheets) {
    let rs; try { rs = sheet.cssRules; } catch (e) { continue; }
    const walk = list => { for (const r of list) {
      if (r.cssRules) { walk(r.cssRules); continue; }
      if (!r.selectorText || !r.style) continue;
      let ok = false; try { ok = ms.matches(r.selectorText); } catch (e) { continue; }
      if (!ok) continue;
      const bg = r.style.background || r.style.backgroundColor || '';
      if (!bg) continue;
      hits.push({sel: r.selectorText.replace(/\s+/g,' ').slice(0,80), bg,
                 imp: r.style.getPropertyPriority('background') || r.style.getPropertyPriority('background-color') || ''});
    }};
    walk(rs);
  }
  return {checked: mi.checked, el: ms.tagName.toLowerCase() + '.' + ms.className,
          inline: ms.getAttribute('style') || '(none)',
          computed: getComputedStyle(ms).backgroundColor,
          parentInline: mi.getAttribute('style') || '(none)',
          parentOpacity: getComputedStyle(mi.closest('.toggle-switch, .switch') || mi.parentElement).opacity,
          hits};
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
    for force, label in [('on', '当前/ON'), ('off', '强制 unchecked (2.4G 态)')]:
        r = pg.evaluate(JS, force)
        print(f"\n===== {label} =====  checked={r['checked']}  computed={r['computed']}")
        print(f"  元素={r['el']}  自身 inline={r['inline']}  父级 inline={r['parentInline']}  父级 opacity={r['parentOpacity']}")
        for h in r['hits']:
            print(f"   rule> {h['sel']:<78} {h['bg']} {'!'+h['imp'] if h['imp'] else ''}")
    b.close()
