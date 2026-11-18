# -*- coding: utf-8 -*-
"""验收：① 3 秒无动作后自动补齐该星座其余的点 ② 松手后轨迹长度收回（arcAcc 递减到 0）"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {}
def click(page, x, y):
    page.mouse.move(x, y); page.wait_for_timeout(50)
    page.mouse.down(); page.wait_for_timeout(80); page.mouse.up()
    page.wait_for_timeout(160)
with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:150]))
    page.goto(BASE, wait_until="load"); page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn"); page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star"); page.wait_for_timeout(4200)

    # ① 点 3~5 颗，然后等 4 秒看 auto 是否补齐
    for k in range(5):
        st = page.evaluate("() => __airBgState().sample")
        if k >= len(st): break
        click(page, st[k]["x"], st[k]["y"])
    a = page.evaluate("() => { const s = __airBgState(); return {pts: s.constelPts, name: s.constelName, auto: s.constelAuto, pend: s.constelPending}; }")
    R["点完立刻"] = a
    page.wait_for_timeout(4000)
    b = page.evaluate("() => { const s = __airBgState(); return {pts: s.constelPts, name: s.constelName, auto: s.constelAuto, pend: s.constelPending}; }")
    R["4秒后(应已自动补齐)"] = b
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/autofill.png")

    # ② 松手后轨迹收回
    page.mouse.move(700, 430); page.mouse.down(); page.wait_for_timeout(4000)
    R["曝光中 arcAccMax"] = page.evaluate("() => __airBgState().arcAccMax")
    page.mouse.up()
    seq = []
    for k in range(6):
        page.wait_for_timeout(250)
        seq.append(page.evaluate("() => { const s = __airBgState(); return [s.expoK, s.arcAccMax, s.expoRetract]; }"))
    R["松手后序列 [expoK, arcAccMax, retract]"] = seq
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
