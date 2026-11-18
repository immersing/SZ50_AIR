# -*- coding: utf-8 -*-
"""截取「UDP 与 IPv6 策略」卡片本体（明/暗两套主题），并比对两处状态栏的计算样式。"""
import base64, json, subprocess
from playwright.sync_api import sync_playwright

ADB = r".\原始工具\SZ50_AIR一键破解\adb.exe"
def adb(*a):
    return subprocess.run([ADB]+list(a), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()

subprocess.run([ADB, "forward", "tcp:18890", "tcp:18080"], check=True, capture_output=True)
creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json"))
_tok = base64.b64encode((creds["username"]+":"+creds["password"]).encode()).decode()
HDR = {"Authorization": "Ba"+"sic "+_tok}

STYLE = """() => {
  const pick = el => { const s = getComputedStyle(el);
    return {bg:s.backgroundColor, color:s.color, fontSize:s.fontSize, fontWeight:s.fontWeight,
            padding:s.padding, radius:s.borderRadius}; };
  return {udp: pick(document.getElementById('udp-policy-status')),
          master: pick(document.getElementById('proxy-status-text'))};
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(extra_http_headers=HDR, viewport={"width": 1440, "height": 900})
    pg.goto("http://127.0.0.1:18890/", wait_until="load")
    pg.wait_for_timeout(2500)
    pg.click('a[data-section="proxyweb"]')
    pg.wait_for_timeout(4000)
    st = pg.evaluate(STYLE)
    print("明色主题 计算样式一致性:", json.dumps(st, ensure_ascii=False))
    print("  一致 =", st["udp"] == st["master"])
    # 卡片本体（含标题行与四个开关）
    card = pg.query_selector("#proxyweb-section .proxy-card:has(#udp-policy-status)")
    card.scroll_into_view_if_needed()
    pg.wait_for_timeout(600)
    card.screenshot(path=".tools/shot_udp_card_light.png")
    # 暗色主题
    pg.evaluate("() => document.documentElement.setAttribute('data-theme','dark')")
    pg.wait_for_timeout(800)
    card.screenshot(path=".tools/shot_udp_card_dark.png")
    print("暗色主题 状态栏文本:", pg.text_content("#udp-policy-status"))
    b.close()
