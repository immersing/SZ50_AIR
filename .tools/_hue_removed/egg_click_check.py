# -*- coding: utf-8 -*-
"""验收本轮三项：① 单击（不用长按）即刻切换背景 ② 剪影位置下移 ③ 背景音乐不循环。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}


def click(page, x, y):
    page.mouse.move(x, y)
    page.wait_for_timeout(60)
    page.mouse.click(x, y)


def bg(page):
    return page.evaluate("""() => {
        const cv = document.getElementById('air-bg');
        const d = cv.getContext('2d').getImageData(Math.round(cv.width*0.50), Math.round(cv.height*0.20), 1, 1).data;
        return [d[0], d[1], d[2]];
    }""")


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
    R["剪影位置"] = {"脚在y": st.get("girlFootY"), "水平中心x": st.get("girlCenterX")}

    # ① 单击一颗星（不等待长按）→ 应立刻进入该色
    s0 = stars[0]
    click(page, s0["x"], s0["y"])
    page.wait_for_timeout(1100)
    R["单击一次"] = {"huePick": page.evaluate("() => __airBgState().huePick"), "bg": bg(page)}

    # 单击另一颗（换色）
    s1 = stars[1]
    click(page, s1["x"], s1["y"])
    page.wait_for_timeout(1100)
    R["单击换色"] = {"huePick": page.evaluate("() => __airBgState().huePick"), "bg": bg(page), "期望": [167, 139, 250]}

    # 单击空白 → 不应改变
    bp = st["blankPoint"]
    click(page, bp["x"], bp["y"])
    page.wait_for_timeout(800)
    R["单击空白"] = {"huePick": page.evaluate("() => __airBgState().huePick"), "bg": bg(page)}

    # 单击同色 → 退回
    click(page, s1["x"], s1["y"])
    page.wait_for_timeout(1800)
    R["再单击同色"] = {"huePick": page.evaluate("() => __airBgState().huePick"), "bg": bg(page)}

    # ③ 音乐是否 loop
    R["音乐loop"] = page.evaluate("""() => { const a = document.getElementById('air-egg-audio'); return a ? a.loop : null; }""")

    # ④ 黄色槽：剪影的脚位置（像素核对）
    stars2 = page.evaluate("() => __airBgState().slotStars")
    if stars2 and stars2[4]:
        click(page, stars2[4]["x"], stars2[4]["y"])
        page.wait_for_timeout(1500)
        R["黄槽剪影最低点"] = page.evaluate("""() => {
            const cv = document.getElementById('air-bg');
            const g = cv.getContext('2d');
            for (let y = cv.height - 2; y > cv.height * 0.3; y -= 1) {
                for (let x = Math.round(cv.width * 0.35); x < Math.round(cv.width * 0.95); x += 2) {
                    const d = g.getImageData(x, y, 1, 1).data;
                    if (d[3] < 20) { return Math.round(y / cv.height * 1000) / 1000; }
                }
            }
            return null;
        }""")
        page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/hue_girl_lower.png")

    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
