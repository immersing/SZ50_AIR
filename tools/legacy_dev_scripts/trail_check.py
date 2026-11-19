# -*- coding: utf-8 -*-
"""验收星轨：① 拖尾长度随时间累积 ② 长曝光期间新进入的星也有轨迹 ③ 帧率"""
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
    page.mouse.move(720, 430)
    page.mouse.down()
    seq = []
    for k in range(6):
        page.wait_for_timeout(900)
        d = page.evaluate("() => { const s = __airBgState(); return { acc: s.arcAccMax, n: s.arcAccN, expoK: s.expoK, parts: s.particles }; }")
        seq.append({"t≈%.1fs" % (0.9*(k+1)): {"拖尾最大弧度": d["acc"], "有轨迹的星": d["n"], "总星数": d["parts"], "expoK": d["expoK"]}})
    R["序列"] = seq
    R["帧率(长曝光中)"] = page.evaluate(FPS)
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/trail2.png")
    page.mouse.up()
    page.wait_for_timeout(1200)
    R["松手后 arcAccMax"] = page.evaluate("() => __airBgState().arcAccMax")
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
