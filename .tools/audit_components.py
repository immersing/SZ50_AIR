# -*- coding: utf-8 -*-
"""全站组件审计：遍历所有分页，抓每个可见组件的背景/圆角，找出
   (a) 背景不透明（实底）的组件  (b) 圆角偏离主流的组件"""
import subprocess, json, base64
from collections import Counter
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18986
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

SECTIONS = ['dashboard', 'monitor', 'devices', 'proxyweb', 'chargeweb',
            'clashweb', 'usbmodeweb', 'tfcweb', 'atweb', 'clashui']

COLLECT = """() => {
  const out = [];
  const seen = new Set();
  const nodes = document.querySelectorAll(
    'button, input:not([type=hidden]), select, textarea, [class*="card"], [class*="panel"], .btn, [class*="tag"], [class*="badge"], [class*="chip"]');
  for (const el of nodes) {
    const r = el.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) continue;                  // 不可见
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || cs.opacity === '0') continue;
    const key = el.tagName + '|' + el.className + '|' + cs.backgroundColor + '|' + cs.borderTopLeftRadius;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push({
      tag: el.tagName, cls: (typeof el.className === 'string' ? el.className : '').slice(0, 44),
      bg: cs.backgroundColor, radius: cs.borderTopLeftRadius,
      bw: cs.borderTopWidth, bs: cs.borderTopStyle, h: Math.round(r.height), w: Math.round(r.width),
    });
  }
  return out;
}"""

def solid(bg):
    """判断实底：rgb(...) 不透明，或 rgba(...,1)"""
    if not bg or bg == 'transparent': return False
    if bg.startswith('rgb('): return True
    if bg.startswith('rgba('):
        try:
            a = float(bg.rstrip(')').split(',')[-1])
            return a >= 0.995
        except Exception:
            return False
    return False

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1500, 'height': 1000}, extra_http_headers=HDR)
    ctx.add_init_script("localStorage.setItem('air-theme','light');")
    pg = ctx.new_page()
    pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
    pg.wait_for_timeout(2500)
    solid_list, radius_counter = [], Counter()
    for sec in SECTIONS:
        pg.evaluate("() => { const a=document.querySelector('.nav-menu a[data-section=\\'%s\\']'); if(a) a.click(); }" % sec)
        pg.wait_for_timeout(3200)
        items = pg.evaluate(COLLECT)
        for it in items:
            radius_counter[it['radius']] += 1
            if solid(it['bg']):
                it['page'] = sec
                solid_list.append(it)
    print('=== 圆角分布（全站，按出现次数）===')
    for r, n in radius_counter.most_common(12):
        print('  %-10s %d' % (r, n))
    print()
    print('=== 实底（不透明）组件：共 %d 个 ===' % len(solid_list))
    for it in solid_list:
        print('  [%-9s] %-8s %-42s bg=%-24s r=%-8s %dx%d' %
              (it['page'], it['tag'], it['cls'], it['bg'], it['radius'], it['w'], it['h']))
    b.close()
