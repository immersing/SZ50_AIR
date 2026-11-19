# -*- coding: utf-8 -*-
"""四个玩法验收：① 长曝光（按住不动）② 萤火虫 ③ 接住流星 ④ 星座命名 + 帧率"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}

ST = """() => { const s = __airBgState(); return { expoK: s.expoK, fireflies: s.fireflies,
    sparks: s.sparks, caught: s.caught, constelPts: s.constelPts, constelName: s.constelName,
    meteors: s.meteors, fade: s.fade, sample: s.sample }; }"""

FPS = """() => new Promise(res => { let n = 0; const t0 = performance.now();
    (function l(){ n++; if (performance.now() - t0 < 1500) requestAnimationFrame(l); else res(Math.round(n/1.5)); })(); })"""

with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:160]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star")
    page.wait_for_timeout(4200)

    R["初始"] = {k: v for k, v in page.evaluate(ST).items() if k not in ("sample",)}

    # ① 长曝光：按住不动 3.4 秒
    page.mouse.move(720, 420)
    page.mouse.down()
    page.wait_for_timeout(3400)
    mid = page.evaluate(ST)
    R["长曝光_按住时"] = {"expoK": mid["expoK"], "期望": "> 0.5"}
    page.screenshot(path=OUT + "play_expo.png")
    page.mouse.up()
    page.wait_for_timeout(1200)
    R["长曝光_松手后"] = page.evaluate("() => __airBgState().expoK")

    # ④ 星座：单击 3 颗不同的星
    stars = page.evaluate("() => __airBgState().sample")
    picked = 0
    for s in (stars or [])[:3]:
        page.mouse.move(s["x"], s["y"])
        page.wait_for_timeout(80)
        page.mouse.down(); page.wait_for_timeout(90); page.mouse.up()
        page.wait_for_timeout(260)
        picked += 1
    st2 = page.evaluate(ST)
    R["星座"] = {"点了几颗": picked, "constelPts": st2["constelPts"], "名字": st2["constelName"]}
    page.screenshot(path=OUT + "play_constel.png")

    # ③ 接流星：等流星出现，把鼠标移到流星头上
    caught = 0
    for _ in range(60):
        page.wait_for_timeout(300)
        mm = page.evaluate("() => { const s = __airBgState(); return { n: s.meteors, caught: s.caught }; }")
        if mm["caught"] > 0:
            caught = mm["caught"]; break
        if mm["n"] > 0 and caught == 0:
            pos = page.evaluate("""() => { const s = __airBgState();
                return null; }""")
            # 直接扫画面上半部找流星亮头
            page.mouse.move(700, 300)
            page.wait_for_timeout(120)
            page.mouse.move(500, 250)
            page.wait_for_timeout(120)
            page.mouse.move(900, 350)
            page.wait_for_timeout(120)
    st3 = page.evaluate(ST)
    R["接住流星"] = {"caught": st3["caught"], "sparks": st3["sparks"]}

    R["帧率"] = {"常态": page.evaluate(FPS)}
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
