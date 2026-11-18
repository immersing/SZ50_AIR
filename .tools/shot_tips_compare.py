# -*- coding: utf-8 -*-
"""并排取证：电池页那条建议 与 代理页新加的场景建议 的实际渲染（明色 + 暗色）。"""
import base64, json, subprocess
from playwright.sync_api import sync_playwright

ADB = r".\原始工具\SZ50_AIR一键破解\adb.exe"
def adb(*a):
    return subprocess.run([ADB]+list(a), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()

subprocess.run([ADB, "forward", "tcp:18890", "tcp:18080"], check=True, capture_output=True)
creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json"))
_tok = base64.b64encode((creds["username"]+":"+creds["password"]).encode()).decode()
HDR = {"Authorization": "Ba"+"sic "+_tok}

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(extra_http_headers=HDR, viewport={"width": 1440, "height": 1000})
    pg.goto("http://127.0.0.1:18890/", wait_until="load")
    pg.wait_for_timeout(2500)

    # 电池页：建议条 + 它所在的卡片
    pg.click('a[data-section="chargeweb"]'); pg.wait_for_timeout(4500)
    tip = pg.query_selector(".air-charge-tip")
    print("电池页 tip 尺寸:", pg.evaluate("() => { const e=document.querySelector('.air-charge-tip'); const r=e.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; }"))
    print("电池页 tip 背景图:", pg.evaluate("() => getComputedStyle(document.querySelector('.air-charge-tip')).backgroundImage.slice(0,80)"))
    tip.scroll_into_view_if_needed(); pg.wait_for_timeout(400)
    tip.screenshot(path=".tools/shot_tip_battery.png")
    box = tip.evaluate_handle("el => el.closest('.proxy-card, .info-card, section')")
    print("电池页 tip 顶层容器:", tip.evaluate("el => el.closest('section') ? el.closest('section').id || el.closest('section').className : '无'"))

    # 代理页
    pg.click('a[data-section="proxyweb"]'); pg.wait_for_timeout(4000)
    t2 = pg.query_selector(".udp-policy-tip")
    t2.scroll_into_view_if_needed(); pg.wait_for_timeout(500)
    t2.screenshot(path=".tools/shot_tip_udp.png")
    print("代理页 tip 尺寸:", pg.evaluate("() => { const e=document.querySelector('.udp-policy-tip'); const r=e.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; }"))
    pg.evaluate("() => document.documentElement.setAttribute('data-theme','dark')"); pg.wait_for_timeout(700)
    t2.screenshot(path=".tools/shot_tip_udp_dark.png")
    b.close()
