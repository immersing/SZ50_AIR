# -*- coding: utf-8 -*-
"""关键验证：① 文字挖空在稳定态持续可见（不再被明暗层盖住）
② 五个世界共用的地平线是否都在 ③ 粉色是否有明暗层次 ④ 帧率"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}

FPS = """() => new Promise(res => { let n = 0; const t0 = performance.now();
    (function l(){ n++; if (performance.now() - t0 < 1500) requestAnimationFrame(l); else res(Math.round(n/1.5)); })(); })"""

S = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const d = g.getImageData(0, 0, W, H).data;
    let holes = 0;
    for (let i = 3; i < d.length; i += 8) { if (d[i] < 20) holes++; }
    const px = (fx, fy) => { const p = g.getImageData(Math.round(W*fx), Math.round(H*fy), 1, 1).data;
        return Math.round(p[0]*0.299 + p[1]*0.587 + p[2]*0.114); };
    return { holes: holes, pick: __airBgState().huePick, spread: __airBgState().hueSpread,
             sky: px(0.5, 0.25), far: px(0.35, 0.86), near: px(0.5, 0.94),
             bright: px(0.32, 0.30), dark: px(0.92, 0.88) };
}"""


def star(page, ti):
    st = page.evaluate("() => __airBgState().slotStars")
    return st[ti] if st else None


def back(page):
    cur = page.evaluate("() => __airBgState().huePick")
    if cur >= 0:
        s = star(page, cur)
        if s:
            page.mouse.click(s["x"], s["y"])
            page.wait_for_timeout(2400)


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
    page.wait_for_timeout(4000)

    # ① 文字槽（蓝 0）：渗开后连续采样，看挖空是否持续存在
    s0 = star(page, 0)
    page.mouse.click(s0["x"], s0["y"])
    page.wait_for_timeout(1600)
    series = []
    for k in range(5):
        page.wait_for_timeout(1200)
        d = page.evaluate(S)
        series.append({"t": round(1.6 + (k + 1) * 1.2, 1), "holes": d["holes"], "spread": d["spread"]})
    R["文字挖空时序_蓝"] = series
    page.screenshot(path=OUT + "fix_text.png")
    back(page)

    # ②③ 逐色槽
    named = {0: "海蓝", 1: "紫", 2: "天蓝", 3: "粉", 4: "黄"}
    for ti in (0, 1, 2, 3, 4):
        s = star(page, ti)
        page.mouse.click(s["x"], s["y"])
        page.wait_for_timeout(2300)
        if page.evaluate("() => __airBgState().huePick") != ti:
            s = star(page, ti)
            page.mouse.click(s["x"], s["y"])
            page.wait_for_timeout(2300)
        d = page.evaluate(S)
        R[named[ti]] = {"天空": d["sky"], "远山": d["far"], "近地": d["near"],
                        "亮区": d["bright"], "暗角": d["dark"], "挖空": d["holes"],
                        "帧率": page.evaluate(FPS)}
        page.screenshot(path=OUT + "redesign_%d.png" % ti)
        back(page)

    R["报错"] = errs[:3]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
