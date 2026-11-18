# -*- coding: utf-8 -*-
"""专测接住流星：瞄准流星头移动鼠标，看 caught / sparks"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {}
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
    hits = 0
    for _ in range(120):
        page.wait_for_timeout(150)
        mh = page.evaluate("() => __airBgState().meteorHead")
        if mh and -60 < mh["x"] < 1500 and -60 < mh["y"] < 960:
            page.mouse.move(mh["x"], mh["y"])
        c = page.evaluate("() => __airBgState().caught")
        if c > 0:
            hits = c
            R["接住时 sparks"] = page.evaluate("() => __airBgState().sparks")
            break
    R["接住流星次数"] = hits
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/play_catch.png")
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
