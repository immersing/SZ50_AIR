# -*- coding: utf-8 -*-
"""专测「再次点击取消选择」：每次都现读该星的坐标再点"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {}
def click(page, x, y):
    page.mouse.move(x, y); page.wait_for_timeout(50)
    page.mouse.down(); page.wait_for_timeout(80); page.mouse.up()
    page.wait_for_timeout(200)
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
    seq = []
    # 点第 0 颗 → 读点数
    for step in range(4):
        st = page.evaluate("() => __airBgState().sample")
        s = st[step]
        click(page, s["x"], s["y"])
        seq.append({"步骤": "点第%d颗" % step, "pts": page.evaluate("() => __airBgState().constelPts"),
                    "name": page.evaluate("() => __airBgState().constelName")})
    # 现读第 1 颗星的最新坐标，点击它 → 应取消
    st2 = page.evaluate("() => __airBgState().sample")
    s1 = st2[1]
    click(page, s1["x"], s1["y"])
    seq.append({"步骤": "再点第1颗(现读坐标)", "pts": page.evaluate("() => __airBgState().constelPts"),
                "name": page.evaluate("() => __airBgState().constelName")})
    st3 = page.evaluate("() => __airBgState().sample")
    s1b = st3[1]
    click(page, s1b["x"], s1b["y"])
    seq.append({"步骤": "第三次点第1颗(取消后再点=重新加入)", "pts": page.evaluate("() => __airBgState().constelPts"),
                "name": page.evaluate("() => __airBgState().constelName")})
    R["序列"] = seq
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
