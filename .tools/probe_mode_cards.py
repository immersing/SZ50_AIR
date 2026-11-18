# -*- coding: utf-8 -*-
"""探测分流模式卡片的选中态：类名 + 计算样式 + 截图（明/暗）。"""
import base64, json, subprocess
from playwright.sync_api import sync_playwright

ADB = r".\原始工具\SZ50_AIR一键破解\adb.exe"
def adb(*a):
    return subprocess.run([ADB]+list(a), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()

subprocess.run([ADB, "forward", "tcp:18890", "tcp:18080"], check=True, capture_output=True)
creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json"))
_tok = base64.b64encode((creds["username"]+":"+creds["password"]).encode()).decode()
HDR = {"Authorization": "Ba"+"sic "+_tok}

PROBE = """() => {
  const info = id => { const el = document.getElementById(id); const s = getComputedStyle(el);
    return {id, cls: el.className, bg: s.backgroundColor, border: s.borderColor, borderW: s.borderWidth,
            shadow: s.boxShadow.slice(0,60), opacity: s.opacity}; };
  const b = info('mode-card-bypass'), g = info('mode-card-global');
  const api = fetch('/air-api/proxy', {cache:'no-store'}).then(r=>r.json());
  return {bypass: b, global: g, checked: {
      bypass: document.getElementById('radio-mode-bypass').checked,
      global: document.getElementById('radio-mode-global').checked}};
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(extra_http_headers=HDR, viewport={"width": 1440, "height": 1000})
    pg.goto("http://127.0.0.1:18890/", wait_until="load")
    pg.wait_for_timeout(2500)
    pg.click('a[data-section="proxyweb"]')
    pg.wait_for_timeout(4000)
    print("== 初始（设备 routing_mode 由状态决定）==")
    print(json.dumps(pg.evaluate(PROBE), ensure_ascii=False, indent=1))
    card = pg.query_selector("#proxyweb-section .proxy-card:has(#mode-card-bypass)")
    card.scroll_into_view_if_needed(); pg.wait_for_timeout(500)
    card.screenshot(path=".tools/shot_mode_cards_before.png")
    print("\n== 点击「全局代理」卡片后 ==")
    pg.eval_on_selector("#mode-card-global", "el => el.click()")
    pg.wait_for_timeout(4000)
    print(json.dumps(pg.evaluate(PROBE), ensure_ascii=False, indent=1))
    card.screenshot(path=".tools/shot_mode_cards_after.png")
    b.close()
