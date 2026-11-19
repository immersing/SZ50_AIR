# -*- coding: utf-8 -*-
"""「Hue」式变色端到端验证：
① 长按一颗星 → 背景是否染成该星颜色 ② 同色星星是否融进背景（亮像素减少）
③ 挖空内容是否出现（文字/剪影处画布 alpha 归零）④ 再长按同色星 → 是否退回星夜"""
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
    // 背景采样：几个大概率没有内容的位置
    const bg = [at(0.12, 0.18), at(0.88, 0.14), at(0.20, 0.62)];
    // 亮像素总数（星点）
    let bright = 0, holes = 0, n = 0;
    for (let y = 0; y < H; y += 5) {
        for (let x = 0; x < W; x += 5) {
            const d = g.getImageData(x, y, 1, 1).data;
            n++;
            if (d[3] < 20) { holes++; continue; }        // alpha≈0 = 被挖空
            const l = d[0]*0.299 + d[1]*0.587 + d[2]*0.114;
            if (l > 120) bright++;
        }
    }
    return { fade: st.fade, egg: st.egg, particles: st.particles, band: st.band,
             sample: st.sample, bg: bg, bright: bright, holes: holes, samples: n,
             huePick: (st.huePick !== undefined ? st.huePick : null), hueFade: st.hueFade };
}"""


def hold(page, x, y, ms=700):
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

    p0 = page.evaluate(PROBE)
    R["变身前"] = {"bg": p0["bg"], "bright": p0["bright"], "holes": p0["holes"], "sample0": (p0["sample"] or [{}])[0]}
    star = (p0["sample"] or [{}])[0]
    R["长按目标星"] = {"x": star.get("x"), "y": star.get("y"), "ti": star.get("ti")}

    if star.get("x"):
        hold(page, star["x"], star["y"], 700)
        page.wait_for_timeout(1400)
        p1 = page.evaluate(PROBE)
        R["变身后"] = {"bg": p1["bg"], "bright": p1["bright"], "holes": p1["holes"]}
        page.screenshot(path=OUT + "hue_on.png")

        hold(page, star["x"], star["y"], 700)          # 再长按同一颗 → 退回
        page.wait_for_timeout(1400)
        p2 = page.evaluate(PROBE)
        R["退回后"] = {"bg": p2["bg"], "bright": p2["bright"], "holes": p2["holes"], "hueFade": p2["hueFade"]}
        page.screenshot(path=OUT + "hue_off.png")

    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
