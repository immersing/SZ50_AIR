# -*- coding: utf-8 -*-
"""干净帧率：只测「单色世界稳定后」的帧率，不做任何全屏扫描。"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
FPS = """() => new Promise(res => { let n = 0; const t0 = performance.now();
    (function l(){ n++; if (performance.now() - t0 < 2000) requestAnimationFrame(l); else res(Math.round(n/2)); })(); })"""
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
    R["进入前(星空)"] = page.evaluate(FPS)
    page.click("#brand-star"); page.wait_for_timeout(4000)
    R["彩蛋·星空态"] = page.evaluate(FPS)
    for ti in (0, 2, 4, 3, 1):
        st = page.evaluate("() => __airBgState().slotStars")
        s = st[ti]
        if not s: continue
        page.mouse.click(s["x"], s["y"])
        page.wait_for_timeout(2400)
        pick = page.evaluate("() => __airBgState().huePick")
        R["色槽%d 稳定态" % ti] = {"pick": pick, "fps": page.evaluate(FPS)}
        page.mouse.click(s["x"], s["y"])
        page.wait_for_timeout(2200)
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
