# -*- coding: utf-8 -*-
"""验收：拖尾增长/收回 + 剩余玩法 + 帧率"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {}
FPS = """() => new Promise(res => { let n = 0; const t0 = performance.now();
    (function l(){ n++; if (performance.now() - t0 < 1500) requestAnimationFrame(l); else res(Math.round(n/1.5)); })(); })"""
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
    R["字段"] = page.evaluate("() => Object.keys(__airBgState())")
    R["萤火虫"] = page.evaluate("() => __airBgState().fireflies")
    page.mouse.move(700, 430)
    page.mouse.down()
    grow = []
    for k in range(5):
        page.wait_for_timeout(600)
        grow.append(page.evaluate("() => __airBgState().trailLen"))
    R["按住时 trailLen"] = grow
    page.mouse.up()
    shrink = []
    for k in range(6):
        page.wait_for_timeout(500)
        shrink.append(page.evaluate("() => __airBgState().trailLen"))
    R["松手后 trailLen"] = shrink
    page.wait_for_timeout(2500)
    R["收回完成后 trailLen"] = page.evaluate("() => __airBgState().trailLen")
    R["帧率"] = page.evaluate(FPS)
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
