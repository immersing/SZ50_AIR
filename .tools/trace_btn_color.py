# -*- coding: utf-8 -*-
"""定位：深色下到底是哪条 CSS 规则决定了 #clean-unnoted 的颜色"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18990
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

FIND = """() => {
  const el = document.getElementById('clean-unnoted');
  if (!el) return {missing: true};
  const hits = [];
  const walk = (rules, href) => {
    for (const r of rules) {
      if (r.cssRules) { walk(r.cssRules, href); continue; }
      if (!r.selectorText || !r.style || !r.style.color) continue;
      let m = false;
      try { m = el.matches(r.selectorText); } catch (e) { m = false; }
      if (m) hits.push({
        sel: r.selectorText.slice(0, 90),
        color: r.style.color,
        imp: r.style.getPropertyPriority('color') || '',
        file: (href || '').split('/').pop() + ':' + (r.parentRule ? '(media)' : ''),
      });
    }
  };
  for (const s of document.styleSheets) {
    let rules; try { rules = s.cssRules; } catch (e) { continue; }
    walk(rules, s.href);
  }
  return {computed: getComputedStyle(el).color, theme: document.documentElement.getAttribute('data-theme'), hits};
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    for theme in ['light', 'dark']:
        ctx = b.new_context(viewport={'width': 1500, 'height': 1000}, extra_http_headers=HDR)
        ctx.add_init_script("localStorage.setItem('air-theme','%s');" % theme)
        pg = ctx.new_page()
        pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
        pg.wait_for_timeout(2500)
        pg.evaluate("""() => { const a=document.querySelector('.nav-menu a[data-section=\\'devices\\']'); if(a) a.click(); }""")
        pg.wait_for_timeout(4000)
        r = pg.evaluate(FIND)
        print('=== %s === 计算值 %s (theme=%s)' % (theme, r.get('computed'), r.get('theme')))
        for h in r.get('hits', []):
            print('   %-60s color=%-18s imp=%s  [%s]' % (h['sel'], h['color'], h['imp'], h['file']))
        ctx.close()
    b.close()
