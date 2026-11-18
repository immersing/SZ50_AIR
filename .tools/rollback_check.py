# -*- coding: utf-8 -*-
"""回退验收：① 彩蛋仍正常进入（无报错）② 点星星不再改变背景 ③ 原有的星空元素都在"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}

S = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const px = (fx, fy) => { const p = g.getImageData(Math.round(W*fx), Math.round(H*fy), 1, 1).data;
        return [p[0], p[1], p[2]]; };
    const st = __airBgState();
    return { fade: st.fade, phase: st.phase, particles: st.particles, eggStars: st.eggStars,
             band: st.band ? Math.round(st.band.w * 100) : null, ridgePts: st.ridgePts,
             trees: st.trees, smokes: st.smokes, towerX: st.towerX,
             天顶色: px(0.5, 0.15), 中部色: px(0.30, 0.55), 底部色: px(0.5, 0.96),
             keys: Object.keys(st) };
}"""

with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:180]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star")
    page.wait_for_timeout(4200)
    a = page.evaluate(S)
    R["彩蛋态"] = {k: v for k, v in a.items() if k != "keys"}
    R["状态字段清单"] = a["keys"]
    page.screenshot(path=OUT + "rollback_egg.png")

    # 点几颗星 → 背景不应改变
    stars = page.evaluate("() => __airBgState().sample")
    for s in (stars or [])[:3]:
        page.mouse.click(s["x"], s["y"])
        page.wait_for_timeout(700)
    b = page.evaluate(S)
    R["点星之后"] = {"天顶色": b["天顶色"], "中部色": b["中部色"], "底部色": b["底部色"]}
    R["背景是否未变"] = (a["天顶色"] == b["天顶色"] and a["中部色"] == b["中部色"])
    page.screenshot(path=OUT + "rollback_after_click.png")

    # 退出彩蛋
    page.evaluate("() => document.getElementById('brand-star').click()")
    page.wait_for_timeout(3000)
    c = page.evaluate("() => __airBgState().phase")
    R["退出后 phase"] = c
    R["报错"] = errs[:5]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
