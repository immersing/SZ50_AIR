# -*- coding: utf-8 -*-
"""重试直到匹配成功，验证：匹配后 3 秒自动补齐其余的点"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {}
def click(page, x, y):
    page.mouse.move(x, y); page.wait_for_timeout(50)
    page.mouse.down(); page.wait_for_timeout(80); page.mouse.up()
    page.wait_for_timeout(150)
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
    found = False
    for attempt in range(8):
        # 每轮先清空（点掉已选的）
        cur = page.evaluate("() => __airBgState().constelPts")
        for _ in range(cur):
            st = page.evaluate("() => __airBgState().sample")
            c = page.evaluate("() => __airBgState().constelPts")
            if c == 0: break
            # 点掉一颗已选的（用当前坐标里最靠前的几颗之一）
            click(page, st[0]["x"], st[0]["y"])
        # 连点 3~4 颗（尽量选聚在一起的，更容易匹配上）
        base_pt = page.evaluate("() => __airBgState().sample")[0]
        picked = 0
        for k in range(4):
            st = page.evaluate("() => __airBgState().sample")
            # 选离上一个点最近的，形成集中星群
            best = None; bd = 1e9
            for q in st:
                dd = (q["x"] - base_pt["x"]) ** 2 + (q["y"] - base_pt["y"]) ** 2
                if dd < bd and dd > 100: best = q; bd = dd
            if not best: break
            click(page, best["x"], best["y"])
            base_pt = best
            picked += 1
        st2 = page.evaluate("() => { const s = __airBgState(); return {pts: s.constelPts, name: s.constelName, pend: s.constelPending, auto: s.constelAuto}; }")
        R["第%d轮" % (attempt + 1)] = st2
        if st2["name"]:
            found = True
            page.wait_for_timeout(4000)
            st3 = page.evaluate("() => { const s = __airBgState(); return {pts: s.constelPts, name: s.constelName, auto: s.constelAuto, pend: s.constelPending}; }")
            R["匹配后 4 秒"] = st3
            page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/autofill2.png")
            break
    R["是否测到匹配"] = found
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
