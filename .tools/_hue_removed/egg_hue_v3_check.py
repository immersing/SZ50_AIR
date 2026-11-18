# -*- coding: utf-8 -*-
"""三件事复验（干净版）：
① 蓝→紫 换色是否平滑插值 ② 长按空白处是否退回星空 ③ 少女剪影是否站在山脊线最高点"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}

PROBE = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const st = __airBgState();
    const at = (fx, fy) => { const d = g.getImageData(Math.round(W*fx), Math.round(H*fy), 1, 1).data; return [d[0], d[1], d[2], d[3]]; };
    // 剪影最低点（画面中部横扫，找最靠下的「被挖空」像素）
    let footY = null;
    for (let y = Math.round(H * 0.99); y > Math.round(H * 0.55); y -= 1) {
        let hit = false;
        for (let x = Math.round(W * 0.22); x < Math.round(W * 0.78); x += 2) {
            const d = g.getImageData(x, y, 1, 1).data;
            if (d[3] < 20) { hit = true; break; }
        }
        if (hit) { footY = y; break; }
    }
    return { huePick: st.huePick, bg: at(0.12, 0.16), slotStars: st.slotStars, blankPoint: st.blankPoint,
             ridgeY: st.ridgeY, footY: footY };
}"""


def hold(page, x, y, ms=660):
    page.mouse.move(x, y)
    page.mouse.down()
    page.wait_for_timeout(ms)
    page.mouse.up()


def bg(page):
    return page.evaluate("""() => {
        const cv = document.getElementById('air-bg');
        const d = cv.getContext('2d').getImageData(Math.round(cv.width*0.12), Math.round(cv.height*0.16), 1, 1).data;
        return [d[0], d[1], d[2]];
    }""")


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

    st = page.evaluate(PROBE)
    stars = st["slotStars"]
    R["空白点"] = st["blankPoint"]
    R["山脊最高点y"] = min(st["ridgeY"]) * 900

    # ① 蓝
    hold(page, stars[0]["x"], stars[0]["y"])
    page.wait_for_timeout(1500)
    R["蓝稳定"] = {"bg": page.evaluate("() => __airBgState().huePick"), "色": bg(page)}

    # ② 蓝→紫 过渡采样
    page.mouse.move(stars[1]["x"], stars[1]["y"])
    page.mouse.down()
    page.wait_for_timeout(640)
    page.mouse.up()
    seq = []
    for _ in range(9):
        page.wait_for_timeout(85)
        seq.append(bg(page))
    R["蓝→紫过渡"] = seq
    page.wait_for_timeout(900)
    R["紫稳定"] = {"huePick": page.evaluate("() => __airBgState().huePick"), "色": bg(page)}
    R["期望紫"] = [167, 139, 250]

    # ③ 长按空白 → 退回
    bp = st["blankPoint"]
    if bp:
        hold(page, bp["x"], bp["y"])
        page.wait_for_timeout(1600)
        s3 = page.evaluate(PROBE)
        R["长按空白后"] = {"huePick": s3["huePick"], "bg": s3["bg"]}
        page.screenshot(path=OUT + "hue_after_blank.png")

    # ④ 黄槽剪影位置
    stars2 = page.evaluate("() => __airBgState().slotStars")
    if stars2 and stars2[4]:
        hold(page, stars2[4]["x"], stars2[4]["y"])
        page.wait_for_timeout(1700)
        s4 = page.evaluate(PROBE)
        top = min(s4["ridgeY"]) * 900
        R["黄槽剪影"] = {"huePick": s4["huePick"], "山脊最高点y": round(top),
                          "剪影最低点y": s4["footY"], "差(px)": (round(s4["footY"] - top) if s4["footY"] else None)}
        page.screenshot(path=OUT + "hue_girl_top.png")

    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
