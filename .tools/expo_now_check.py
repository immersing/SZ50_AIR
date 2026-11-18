# -*- coding: utf-8 -*-
"""验收：按下后是否立刻起曝光（不再需要等 2.4 秒）"""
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
    page.mouse.move(700, 430)
    page.mouse.down()
    seq = []
    for k in range(8):
        page.wait_for_timeout(120)
        d = page.evaluate("() => { const s = __airBgState(); return [s.expoK, s.trailWho ? s.trailWho.acc : 0]; }")
        seq.append({"t≈%.2fs" % (0.12 * (k + 1)): {"expoK": d[0], "acc": d[1]}})
    R["按下后前 1 秒"] = seq
    page.wait_for_timeout(2500)
    R["按满 3.5 秒时"] = page.evaluate("() => { const s = __airBgState(); return {expoK: s.expoK, acc: s.trailWho ? s.trailWho.acc : 0}; }")
    page.mouse.up()
    page.wait_for_timeout(1500)
    R["松手 1.5 秒后 acc"] = page.evaluate("() => { const s = __airBgState(); return s.trailWho ? s.trailWho.acc : 0; }")
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
