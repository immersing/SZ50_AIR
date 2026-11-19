# -*- coding: utf-8 -*-
"""探同类选中态：节点项 .node-item.is-active 的命中规则与计算样式（是否有 !important 压掉高亮）。"""
import base64, json, subprocess
from playwright.sync_api import sync_playwright

ADB = r".\原始工具\SZ50_AIR一键破解\adb.exe"
def adb(*a):
    return subprocess.run([ADB]+list(a), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()

subprocess.run([ADB, "forward", "tcp:18890", "tcp:18080"], check=True, capture_output=True)
creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json"))
_tok = base64.b64encode((creds["username"]+":"+creds["password"]).encode()).decode()
HDR = {"Authorization": "Ba"+"sic "+_tok}

JS = """() => {
  const el = document.querySelector('.node-item.is-active');
  if (!el) return {err: '.node-item.is-active 不存在'};
  const s = getComputedStyle(el);
  const hit = [];
  for (const sheet of document.styleSheets) { let rules; try { rules = sheet.cssRules; } catch(e) { continue; }
    for (const r of rules) { if (!r.selectorText) continue;
      try { if (el.matches(r.selectorText) && (r.style.background || r.style.backgroundImage || r.style.border || r.style.boxShadow)) {
        hit.push((sheet.href||'inline').split('/').pop() + ' :: ' + r.selectorText + ' {' + r.style.cssText.slice(0,110) + '}'); } } catch(e) {} } }
  return {算到的底色: s.backgroundImage.slice(0,60) || s.backgroundColor, 边框: s.borderTopColor+' '+s.borderTopWidth, 命中规则: hit};
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(extra_http_headers=HDR, viewport={"width": 1440, "height": 1000})
    pg.goto("http://127.0.0.1:18890/", wait_until="load")
    pg.wait_for_timeout(2500)
    pg.click('a[data-section="proxyweb"]')
    pg.wait_for_timeout(4000)
    print(json.dumps(pg.evaluate(JS), ensure_ascii=False, indent=1))
    b.close()
