# -*- coding: utf-8 -*-
"""逐个色槽验证 Hue 机制：长按每色的星 → 背景是否变该色、同色星是否消失、挖空内容是否出现。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
TINTS = {0: [96, 165, 250], 1: [167, 139, 250], 2: [56, 189, 248], 3: [244, 114, 182], 4: [251, 191, 36]}
NAME = {0: "蓝·开发：immersing", 1: "紫·灵感来源：Alto's Adventure & Hue", 2: "青·背景音乐：StarWish 心愿",
        3: "粉·（内容待定）", 4: "黄·少女剪影（星尘）"}

PROBE = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const st = __airBgState();
    const d = g.getImageData(0, 0, W, H).data;
    let holes = 0, bright = 0, n = 0;
    for (let i = 0; i < d.length; i += 8) {
        n++;
        if (d[i + 3] < 20) { holes++; continue; }
        const l = d[i] * 0.299 + d[i + 1] * 0.587 + d[i + 2] * 0.114;
        if (l > 120) bright++;
    }
    const px = (fx, fy) => { const p = g.getImageData(Math.round(W*fx), Math.round(H*fy), 1, 1).data; return [p[0], p[1], p[2], p[3]]; };
    return { huePick: st.huePick, hueFade: st.hueFade, slotStars: st.slotStars,
             bg: px(0.12, 0.16), bright: bright, holes: holes, samples: n };
}"""


def hold(page, x, y, ms=680):
    page.mouse.move(x, y)
    page.mouse.down()
    page.wait_for_timeout(ms)
    page.mouse.up()


R = {}
with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:140]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star")
    page.wait_for_timeout(3600)

    base = page.evaluate(PROBE)
    R["基line"] = {"bg": base["bg"], "bright": base["bright"], "holes": base["holes"]}
    stars = base["slotStars"]

    for ti in (0, 1, 2, 4, 3):
        s = stars[ti] if stars else None
        if not s:
            R[str(ti)] = {"跳过": "该色没有星"}
            continue
        hold(page, s["x"], s["y"], 680)
        page.wait_for_timeout(1500)
        d = page.evaluate(PROBE)
        page.screenshot(path=OUT + f"hue_slot{ti}.png")
        R[str(ti)] = {"期望色": TINTS[ti], "实测背景": d["bg"], "huePick": d["huePick"],
                      "亮像素": d["bright"], "挖空像素": d["holes"]}
        hold(page, s["x"], s["y"], 680)        # 退回
        page.wait_for_timeout(1400)
        back = page.evaluate(PROBE)
        R[str(ti) + "_退回"] = {"背景": back["bg"], "huePick": back["huePick"], "挖空像素": back["holes"]}

    R["注释"] = NAME
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
