# -*- coding: utf-8 -*-
"""精准验证「渗开」的时间顺序：同一水平线上，近点先变色、远点后变色。"""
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
    page.click("#brand-star"); page.wait_for_timeout(3600)
    st = page.evaluate("() => __airBgState()")
    stars = st["slotStars"]
    # 找一颗画面中部的星做点击目标，采样点同一条水平线、都在上方（避开山体）
    target = None
    for s in stars:
        if s and 300 < s["x"] < 900 and 150 < s["y"] < 520:
            target = s; break
    target = target or stars[0]
    cx, cy = target["x"], target["y"]
    sy = max(60, cy - 170)
    p_near = [ (cx + 90) / 1440, sy / 900 ]
    p_far  = [ min(1420, cx + 620) / 1440, sy / 900 ]
    R["点击目标"] = [cx, cy]
    R["采样点(距点击处)"] = {"近": [round(cx+90), round(sy), "约90px"], "远": [round(min(1420, cx+620)), round(sy), "约620px"]}
    PAGE_EVAL = """(p) => { const cv = document.getElementById('air-bg');
        const d = cv.getContext('2d').getImageData(Math.round(cv.width*p[0]), Math.round(cv.height*p[1]), 1, 1).data;
        return [d[0], d[1], d[2]]; }"""
    page.mouse.click(cx, cy)
    seq = []
    for i in range(18):
        page.wait_for_timeout(70)
        seq.append({"t": (i+1)*70, "近": page.evaluate(PAGE_EVAL, p_near), "远": page.evaluate(PAGE_EVAL, p_far),
                    "spread": page.evaluate("() => __airBgState().hueSpread")})
    R["过程"] = seq
    R["报错"] = errs[:4]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
