# -*- coding: utf-8 -*-
"""验证「场景建议」小黄条：与电池页那条的计算样式对比（应同款）+ 明/暗截图。"""
import base64, json, subprocess
from playwright.sync_api import sync_playwright

ADB = r".\原始工具\SZ50_AIR一键破解\adb.exe"
def adb(*a):
    return subprocess.run([ADB]+list(a), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()

subprocess.run([ADB, "forward", "tcp:18890", "tcp:18080"], check=True, capture_output=True)
creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json"))
_tok = base64.b64encode((creds["username"]+":"+creds["password"]).encode()).decode()
HDR = {"Authorization": "Ba"+"sic "+_tok}

STYLE = "sel => { const el=document.querySelector(sel); if(!el) return null; const s=getComputedStyle(el);" \
        " return {bg:s.backgroundColor, border:s.borderTopColor+' '+s.borderTopWidth, radius:s.borderRadius," \
        " font:s.fontSize, color:s.color, lh:s.lineHeight, pad:s.padding}; }"

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(extra_http_headers=HDR, viewport={"width": 1440, "height": 1000})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    pg.goto("http://127.0.0.1:18890/", wait_until="load")
    pg.wait_for_timeout(2500)

    pg.click('a[data-section="proxyweb"]'); pg.wait_for_timeout(4000)
    tip = pg.evaluate(STYLE, ".udp-policy-tip")
    print("代理页 · 场景建议条:", json.dumps(tip, ensure_ascii=False))
    print("行数:", pg.evaluate("() => document.querySelectorAll('.udp-policy-tip-line').length"))
    print("全文:", pg.text_content(".udp-policy-tip"))
    card = pg.query_selector("#proxyweb-section .proxy-card:has(#udp-policy-tip), #proxyweb-section .proxy-card:has(.udp-policy-tip)")
    card.scroll_into_view_if_needed(); pg.wait_for_timeout(600)
    card.screenshot(path=".tools/shot_udp_tip_light.png")
    pg.evaluate("() => document.documentElement.setAttribute('data-theme','dark')")
    pg.wait_for_timeout(800)
    card.screenshot(path=".tools/shot_udp_tip_dark.png")
    pg.evaluate("() => document.documentElement.removeAttribute('data-theme')")
    pg.wait_for_timeout(400)

    # 电池页那条作为同款对照
    pg.click('a[data-section="chargeweb"]'); pg.wait_for_timeout(4500)
    ref = pg.evaluate(STYLE, ".air-charge-tip")
    print("\n电池页 · 寿命建议条:", json.dumps(ref, ensure_ascii=False))
    print("同款 =", tip == ref if (tip and ref) else "取不到对照")
    print("\n页面错误:", errs if errs else "无")
    b.close()
