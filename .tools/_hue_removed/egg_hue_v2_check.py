# -*- coding: utf-8 -*-
"""验证三件事：
① 换色有过渡（蓝→紫 之间应采到「既不是纯蓝也不是纯紫」的中间色）
② 长按空白处 → 退回星空
③ 少女剪影的脚是否落在山脊线最高点上"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}

PROBE = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const st = __airBgState();
    const at = (fx, fy) => { const d = g.getImageData(Math.round(W*fx), Math.round(H*fy), 1, 1).data; return [d[0], d[1], d[2], d[3]]; };
    // 山脊线最高点
    let topY = H, topX = 0.5;
    if (st.ridgeY) { st.ridgeY.forEach((y, i) => { if (y * H < topY) { topY = y * H; topX = i / (st.ridgeY.length - 1); } }); }
    // 剪影的最低点：在画面中部横向扫，找最靠下的 alpha≈0（被挖空）像素
    let footY = null;
    for (let y = Math.round(H * 0.99); y > Math.round(H * 0.55); y -= 1) {
        let hit = false;
        for (let x = Math.round(W * 0.22); x < Math.round(W * 0.78); x += 2) {
            const d = g.getImageData(x, y, 1, 1).data;
            if (d[3] < 20) { hit = true; break; }
        }
        if (hit) { footY = y; break; }
    }
    return { huePick: st.huePick, hueMix: null, bg: at(0.12, 0.16), slotStars: st.slotStars,
             ridgeY: st.ridgeY, ridgeTopY: Math.round(topY), ridgeTopX: Math.round(topX * 100) / 100,
             footY: footY };
}"""


def hold(page, x, y, ms=680):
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

    st0 = page.evaluate(PROBE)
    stars = st0["slotStars"]
    R["山脊最高点"] = {"y": st0["ridgeTopY"], "x_ratio": st0["ridgeTopX"]}

    # ① 长按蓝星
    s0 = stars[0]
    hold(page, s0["x"], s0["y"], 680)
    page.wait_for_timeout(1500)
    a = page.evaluate(PROBE)
    R["蓝槽稳定"] = {"背景": a["bg"], "huePick": a["huePick"]}

    # ② 紧接着长按紫星，立刻连续采样背景色看是否有中间色
    s1 = stars[1]
    page.mouse.move(s1["x"], s1["y"])
    page.mouse.down()
    page.wait_for_timeout(660)                 # 触发换色
    page.mouse.up()
    seq = []
    for _ in range(10):
        page.wait_for_timeout(90)
        seq.append(page.evaluate("""() => {
            const cv = document.getElementById('air-bg');
            const g = cv.getContext('2d');
            const d = g.getImageData(Math.round(cv.width*0.12), Math.round(cv.height*0.16), 1, 1).data;
            return [d[0], d[1], d[2]];
        }"""))
    R["蓝→紫 过渡采样"] = seq
    page.wait_for_timeout(900)
    b = page.evaluate(PROBE)
    R["紫槽稳定"] = {"背景": b["bg"], "huePick": b["huePick"]}

    # ③ 长按空白处 → 退回
    bp = c.get("blankPoint") if isinstance((c := page.evaluate(PROBE)), dict) else None
    bp = bp or page.evaluate(PROBE)["blankPoint"]
    R["空白点"] = bp
    if bp:
        hold(page, bp["x"], bp["y"], 680)      # 长按一片确实没有星的空白
    page.wait_for_timeout(1400)
    c = page.evaluate(PROBE)
    R["长按空白后"] = {"背景": c["bg"], "huePick": c["huePick"]}

    # ④ 黄槽：剪影的脚 vs 山脊最高点
    stars2 = page.evaluate("() => __airBgState().slotStars")
    if stars2 and stars2[4]:
        hold(page, stars2[4]["x"], stars2[4]["y"], 680)
        page.wait_for_timeout(1600)
        e = page.evaluate(PROBE)
        R["黄槽_剪影"] = {"huePick": e["huePick"], "山脊最高点y": e["ridgeTopY"],
                           "剪影脚y": e["footY"], "脚-最高点差(px)": (e["footY"] - e["ridgeTopY"]) if e["footY"] else None}
        page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/hue_girl_top.png")

    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
