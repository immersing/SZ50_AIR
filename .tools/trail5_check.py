# -*- coding: utf-8 -*-
"""折线拖尾验收：① 路径点随曝光累积 ② 起点(最老的点)固定不动 ③ 松手后点数减少 ④ 帧率"""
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
    page.mouse.move(700, 430)
    page.mouse.down()
    page.wait_for_timeout(2700)
    seq = []
    for k in range(6):
        page.wait_for_timeout(450)
        seq.append(page.evaluate("() => __airBgState().trailPts"))
    R["按住时(点数/起点x0,y0/星点x,y)"] = seq
    ns = [q["n"] for q in seq if q]
    x0s = [(q["x0"], q["y0"]) for q in seq if q]
    R["点数是否递增"] = "是 %s" % ns if ns and ns[-1] > ns[0] else "否 %s" % ns
    R["起点是否固定"] = ("是 %s" % (x0s[0],)) if x0s and len(set(x0s)) == 1 else ("变化 %s" % x0s)
    page.mouse.up()
    page.wait_for_timeout(200)
    after = []
    for k in range(4):
        page.wait_for_timeout(350)
        d = page.evaluate("() => __airBgState().trailPts")
        after.append(d["n"] if d else 0)
    R["松手后点数"] = after
    page.wait_for_timeout(1800)
    R["收回完成后"] = page.evaluate("() => __airBgState().trailPts")
    R["帧率"] = page.evaluate(FPS)
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
