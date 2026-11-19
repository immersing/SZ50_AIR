# -*- coding: utf-8 -*-
"""验收：① 五个颜色世界都新增了场景元素（挖空像素数应明显增加）
② 退出时颜色「收回到那颗星」（半径递减、圆外先回到星空）③ 帧率"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}

HOLES = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const d = g.getImageData(0, 0, cv.width, cv.height).data;
    let holes = 0;
    for (let i = 3; i < d.length; i += 8) { if (d[i] < 20) holes++; }
    const st = __airBgState();
    return { holes: holes, hueSpread: st.hueSpread, hueR: st.hueR, hueC: st.hueC, huePick: st.huePick };
}"""


def click(page, x, y):
    page.mouse.move(x, y)
    page.wait_for_timeout(50)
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

    stars = page.evaluate("() => __airBgState().slotStars")
    names = {0: "蓝·月夜(云带+满月)", 1: "紫·星尘(碎点带+星座)", 2: "青·极地(针叶林+雾+极光)",
             3: "粉·落樱(飘落花瓣)", 4: "黄·落日(太阳+飞鸟+芦苇+少女)"}
    for ti in (0, 1, 2, 4, 3):
        s = stars[ti]
        if not s:
            R[names[ti]] = "该色无星"
            continue
        click(page, s["x"], s["y"])
        page.wait_for_timeout(2200)
        d = page.evaluate(HOLES)
        R[names[ti]] = {"挖空像素": d["holes"], "huePick": d["huePick"]}
        page.screenshot(path=OUT + f"world_{ti}.png")
        click(page, s["x"], s["y"])          # 退回
        page.wait_for_timeout(1900)

    # ② 退回时「收回」过程：半径应递减
    s0 = stars[0]
    click(page, s0["x"], s0["y"])
    page.wait_for_timeout(2200)
    click(page, s0["x"], s0["y"])            # 触发收回
    seq = []
    for _ in range(12):
        page.wait_for_timeout(130)
        d = page.evaluate(HOLES)
        seq.append({"R": d["hueR"], "spread": d["hueSpread"], "holes": d["holes"]})
    R["收回过程"] = seq

    page.wait_for_timeout(600)
    R["最终"] = page.evaluate(HOLES)
    R["帧率"] = page.evaluate("""() => new Promise(res => {
        let n = 0; const t0 = performance.now();
        (function l(){ n++; if (performance.now() - t0 < 1500) requestAnimationFrame(l); else res(Math.round(n/1.5)); })();
    })""")
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
