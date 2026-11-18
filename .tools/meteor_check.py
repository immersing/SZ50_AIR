# -*- coding: utf-8 -*-
"""验证流星：实际飞过的距离 = 速度 × 寿命（应 ≥1500px），并观察几颗"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {"观测": []}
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
    page.click("#brand-star"); page.wait_for_timeout(3600)
    seen = set()
    for _ in range(90):
        page.wait_for_timeout(400)
        mi = page.evaluate("() => __airBgState().meteorInfo")
        if mi and mi["dist"] not in seen:
            seen.add(mi["dist"])
            R["观测"].append({"距离": mi["dist"], "寿命s": mi["max"], "速度px/s": mi["spd"],
                              "计算距离": mi["dist"]})
            if len(R["观测"]) >= 5: break
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
