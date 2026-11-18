# -*- coding: utf-8 -*-
"""验收：① 拖尾起点 arc0 固定不变（只有终点在动）② 松手后起点向终点推进、acc 归零 ③ 帧率"""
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
    page.wait_for_timeout(2600)          # 进入长曝光
    seq = []
    for k in range(6):
        page.wait_for_timeout(500)
        d = page.evaluate("() => __airBgState().trailWho")
        seq.append(d)
    R["按住时 (起点arc0 / 累积acc / 星点xy)"] = seq
    arc0s = [round(s["arc0"], 4) for s in seq if s]
    R["起点 arc0 是否固定"] = ("是（%s）" % arc0s[0]) if arc0s and len(set(arc0s)) == 1 else ("变化了: %s" % arc0s)
    accs = [s["acc"] for s in seq if s]
    R["acc 是否在增长"] = "是 %s" % accs if accs and abs(accs[-1]) > abs(accs[0]) else "否 %s" % accs
    page.mouse.up()
    page.wait_for_timeout(300)
    seq2 = []
    for k in range(5):
        page.wait_for_timeout(350)
        seq2.append(page.evaluate("() => __airBgState().trailWho"))
    R["松手后"] = seq2
    page.wait_for_timeout(2000)
    R["收回完成后"] = page.evaluate("() => __airBgState().trailWho")
    R["帧率"] = page.evaluate(FPS)
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
