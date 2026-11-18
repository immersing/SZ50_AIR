# -*- coding: utf-8 -*-
"""验收：① 帧率回到 60 ② 五个世界的挖空内容量 ③ 退回时颜色「收回」到那颗星（半径递减）
注意：每次点击前重新读星星位置（粒子一直在漂，用旧坐标会点到别的星）。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}

PROBE = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const d = g.getImageData(0, 0, cv.width, cv.height).data;
    let holes = 0;
    for (let i = 3; i < d.length; i += 8) { if (d[i] < 20) holes++; }
    const st = __airBgState();
    return { holes: holes, spread: st.hueSpread, R: st.hueR, pick: st.huePick, C: st.hueC };
}"""


def star(page, ti):
    st = page.evaluate("() => __airBgState().slotStars")
    return st[ti] if st else None


def click(page, x, y):
    page.mouse.move(x, y)
    page.wait_for_timeout(40)
    page.mouse.click(x, y)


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

    names = {0: "蓝·月夜", 1: "紫·星尘", 2: "青·极地", 3: "粉·落樱", 4: "黄·落日"}
    for ti in (0, 1, 2, 3, 4):
        s = star(page, ti)
        if not s:
            R[names[ti]] = "无星"
            continue
        click(page, s["x"], s["y"])
        page.wait_for_timeout(2100)
        d = page.evaluate(PROBE)
        R[names[ti]] = {"挖空像素": d["holes"], "huePick": d["pick"]}
        page.screenshot(path=OUT + f"world2_{ti}.png")
        click(page, s["x"], s["y"])            # 用同一坐标退回（粒子的漂移很小）
        page.wait_for_timeout(2000)
        R[names[ti] + "_退回后"] = page.evaluate("() => __airBgState().huePick")

    # ③ 「收回」过程
    s0 = star(page, 0)
    click(page, s0["x"], s0["y"])
    page.wait_for_timeout(2300)
    before = page.evaluate(PROBE)
    R["收回前"] = {"R": before["R"], "holes": before["holes"]}
    click(page, s0["x"], s0["y"])               # 触发退回 → 颜色应收回到那颗星
    seq = []
    for _ in range(13):
        page.wait_for_timeout(120)
        d = page.evaluate(PROBE)
        seq.append({"R": d["R"], "spread": d["spread"], "holes": d["holes"], "pick": d["pick"]})
    R["收回过程"] = seq

    page.wait_for_timeout(800)
    R["帧率"] = page.evaluate("""() => new Promise(res => {
        let n = 0; const t0 = performance.now();
        (function l(){ n++; if (performance.now() - t0 < 1600) requestAnimationFrame(l); else res(Math.round(n/1.6)); })();
    })""")
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
