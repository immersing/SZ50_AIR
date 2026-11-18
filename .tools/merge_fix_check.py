# -*- coding: utf-8 -*-
"""验收：① 配对不再重复（4 颗星的目标位置应两两分开、不融合）② 不像时是否还会强行命名"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {}
def click(page, x, y):
    page.mouse.move(x, y); page.wait_for_timeout(50)
    page.mouse.down(); page.wait_for_timeout(80); page.mouse.up()
    page.wait_for_timeout(180)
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
    for k in range(5):
        st = page.evaluate("() => __airBgState().sample")
        if k >= len(st): break
        click(page, st[k]["x"], st[k]["y"])
    page.wait_for_timeout(2500)
    d = page.evaluate("() => __airBgState()")
    R["点数"] = d["constelPts"]; R["名字"] = d["constelName"]
    pos = d["constelPtsPos"]
    R["每颗(当前位置/目标)"] = pos
    # 目标位置两两最小距离（若融合会趋近 0）
    tgt = [(p[2], p[3]) for p in pos if p[2] > 0]
    mind = 99999
    for i in range(len(tgt)):
        for j in range(i + 1, len(tgt)):
            dd = ((tgt[i][0]-tgt[j][0])**2 + (tgt[i][1]-tgt[j][1])**2) ** 0.5
            mind = min(mind, dd)
    R["目标两两最小距离"] = round(mind, 1) if tgt else None
    R["会否融合"] = "否（目标互不重合）" if mind > 4 else "是（有目标重合）"
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/merge_fix.png")
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
