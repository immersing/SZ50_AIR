# -*- coding: utf-8 -*-
"""验收：① 星座库数量 ② 匹配后星星是否真的挪到星座形状 ③ 星轨进入长曝光是否记录起始角"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}


def click(page, x, y):
    page.mouse.move(x, y)
    page.wait_for_timeout(50)
    page.mouse.down()
    page.wait_for_timeout(80)
    page.mouse.up()
    page.wait_for_timeout(180)


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:160]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star")
    page.wait_for_timeout(4200)

    R["星座库数量"] = page.evaluate("() => __airBgState().constelTplCount")

    # ② 点 4 颗星 → 匹配 → 看是否设了形变目标 + 位置是否在移动
    for k in range(4):
        st = page.evaluate("() => __airBgState().sample")
        click(page, st[k]["x"], st[k]["y"])
    a = page.evaluate("() => __airBgState()")
    R["匹配结果"] = {"pts": a["constelPts"], "name": a["constelName"], "目标": a["constelPtsPos"]}
    page.wait_for_timeout(2200)                       # 等形变趋近完成
    b = page.evaluate("() => __airBgState()")
    R["2.2秒后位置"] = b["constelPtsPos"]
    moved = 0
    for p0, p1 in zip(a["constelPtsPos"], b["constelPtsPos"]):
        moved += ((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2) ** 0.5
    R["总位移(px)"] = round(moved, 1)
    page.screenshot(path=OUT + "constel_form.png")

    # ③ 星轨：按住不动 3.2 秒
    page.mouse.move(700, 420)
    page.mouse.down()
    page.wait_for_timeout(3200)
    c = page.evaluate("() => { const s = __airBgState(); return { expoOn: s.expoOn, expoK: s.expoK }; }")
    R["长曝光"] = c
    page.screenshot(path=OUT + "expo_trail.png")
    page.mouse.up()

    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
