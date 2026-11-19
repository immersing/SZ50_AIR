# -*- coding: utf-8 -*-
"""验收：① 长按空白不改背景 ② 背景有淡出感（中心浓、角落淡）③ 剪影在高度中间靠右 ④ 可爱中文字体可用"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}


def hold(page, x, y, ms=660):
    page.mouse.move(x, y)
    page.mouse.down()
    page.wait_for_timeout(ms)
    page.mouse.up()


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

    st = page.evaluate("() => __airBgState()")
    R["字体可用性"] = st.get("fonts")
    R["剪影设定"] = {"脚在y": st.get("girlFootY"), "水平中心x": st.get("girlCenterX")}

    # ② 长按空白 → 不应改变背景
    bp = st["blankPoint"]
    before = page.evaluate("() => __airBgState().huePick")
    if bp:
        hold(page, bp["x"], bp["y"], 700)
        page.wait_for_timeout(1200)
    after = page.evaluate("() => __airBgState().huePick")
    R["长按空白"] = {"前": before, "后": after, "应保持不变": before == after}

    # ③ 长按一颗星 → 检查淡出感（月亮附近 vs 右下角 的亮度差）
    stars = page.evaluate("() => __airBgState().slotStars")
    s0 = stars[0]
    hold(page, s0["x"], s0["y"], 660)
    page.wait_for_timeout(1500)
    R["变色后"] = page.evaluate("() => __airBgState().huePick")
    lum = page.evaluate("""() => {
        const cv = document.getElementById('air-bg');
        const g = cv.getContext('2d');
        const f = (fx, fy) => { const d = g.getImageData(Math.round(cv.width*fx), Math.round(cv.height*fy), 1, 1).data;
            return Math.round(d[0]*0.299 + d[1]*0.587 + d[2]*0.114); };
        return { 月亮附近: f(0.10, 0.10), 画面中心: f(0.50, 0.45), 右下角: f(0.92, 0.92), 左下角: f(0.08, 0.92) };
    }""")
    R["淡出感_各点亮度"] = lum
    page.screenshot(path=OUT + "hue_fadeout.png")

    # ④ 蓝/紫/青 文字槽的样子（顺便看看字体效果）
    stars2 = page.evaluate("() => __airBgState().slotStars")
    if stars2 and stars2[1]:
        hold(page, stars2[1]["x"], stars2[1]["y"], 660)
        page.wait_for_timeout(1600)
        page.screenshot(path=OUT + "hue_font_purple.png")
    if stars2 and stars2[4]:
        hold(page, stars2[4]["x"], stars2[4]["y"], 660)
        page.wait_for_timeout(1600)
        page.screenshot(path=OUT + "hue_girl_right.png")

    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
