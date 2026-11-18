# -*- coding: utf-8 -*-
"""验证「渗开」：单击一颗星后，靠近点击处的点应先变色、远处的点后变色（墨水扩散的时间顺序）。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}

COLOR_AT = """(p) => {
    const cv = document.getElementById('air-bg');
    const d = cv.getContext('2d').getImageData(Math.round(cv.width * p[0]), Math.round(cv.height * p[1]), 1, 1).data;
    return [d[0], d[1], d[2]];
}"""

with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:150]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star")
    page.wait_for_timeout(3600)

    st = page.evaluate("() => __airBgState()")
    stars = st["slotStars"]
    s0 = stars[0]
    R["点击目标"] = {"x": s0["x"], "y": s0["y"], "ti": 0}

    # 选两个采样点：一个贴近点击处、一个在画面另一角
    near = [max(0.02, (s0["x"] + 90) / 1440), max(0.02, (s0["y"] + 60) / 900)]
    far = [0.92, 0.88]
    R["采样点"] = {"近(靠点击处)": near, "远(画面另一角)": far}

    base_col = page.evaluate(COLOR_AT, far)
    page.mouse.click(s0["x"], s0["y"])
    seq = []
    for i in range(16):
        page.wait_for_timeout(85)
        seq.append({
            "t": (i + 1) * 85,
            "近": page.evaluate(COLOR_AT, near),
            "远": page.evaluate(COLOR_AT, far),
            "spread": page.evaluate("() => __airBgState().hueSpread"),
            "R": page.evaluate("() => __airBgState().hueR"),
        })
    R["扩散过程"] = seq
    R["期望色"] = [96, 165, 250]

    # 帧率（渗开期间）
    page.wait_for_timeout(1200)
    stars2 = page.evaluate("() => __airBgState().slotStars")
    page.evaluate("""() => { window.__fpsOn = true; window.__fpsLog = [];
        let c = 0, t0 = performance.now();
        (function l(){ if(!window.__fpsOn) return; c++;
            const n = performance.now();
            if (n - t0 >= 300) { window.__fpsLog.push(Math.round(c*1000/(n-t0))); c = 0; t0 = n; }
            requestAnimationFrame(l); })(); }""")
    page.mouse.click(stars2[1]["x"], stars2[1]["y"])      # 触发一次渗开
    page.wait_for_timeout(2000)
    R["渗开期间帧率"] = page.evaluate("() => window.__fpsLog.slice()")
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/hue_spread.png")
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
