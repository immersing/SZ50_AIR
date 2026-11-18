# -*- coding: utf-8 -*-
import base64, json, subprocess
from playwright.sync_api import sync_playwright
ADB = r".\原始工具\SZ50_AIR一键破解\adb.exe"
def adb(*a):
    return subprocess.run([ADB]+list(a), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()
subprocess.run([ADB, "forward", "tcp:18890", "tcp:18080"], check=True, capture_output=True)
creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json"))
_tok = base64.b64encode((creds["username"]+":"+creds["password"]).encode()).decode()
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(extra_http_headers={"Authorization": "Ba"+"sic "+_tok}, viewport={"width":1440,"height":1000})
    pg.goto("http://127.0.0.1:18890/", wait_until="load"); pg.wait_for_timeout(2500)
    pg.click('a[data-section="proxyweb"]'); pg.wait_for_timeout(4000)
    pg.evaluate("() => document.documentElement.setAttribute('data-theme','dark')"); pg.wait_for_timeout(900)
    print(json.dumps(pg.evaluate("""() => { const e=document.querySelector('.udp-policy-tip'); const s=getComputedStyle(e);
      const r=e.getBoundingClientRect();
      return {主题: document.documentElement.getAttribute('data-theme'), 背景图: s.backgroundImage.slice(0,72),
              边框: s.borderTopColor, 字色: s.color, 圆角: s.borderRadius}; }"""), ensure_ascii=False, indent=1))
    b.close()
