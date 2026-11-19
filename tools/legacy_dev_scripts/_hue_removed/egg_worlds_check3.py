# -*- coding: utf-8 -*-
"""验收：① 各世界不再「黑漆漆」（近黑像素占比明显下降）② 剪影紧贴右边、上下居中 ③ 帧率"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}

PROBE = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const d = g.getImageData(0, 0, cv.width, cv.height).data;
    let dark = 0, n = 0, holes = 0;
    for (let i = 0; i < d.length; i += 8) {
        n++;
        if (d[i + 3] < 20) { holes++; continue; }
        const l = d[i] * 0.299 + d[i + 1] * 0.587 + d[i + 2] * 0.114;
        if (l < 12) dark++;
    }
    const st = __airBgState();
    return { darkRatio: Math.round(dark / n * 1000) / 1000, holes: holes, pick: st.huePick };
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

    R["星空态(基线)"] = page.evaluate(PROBE)
    names = {0: "蓝·月夜", 1: "紫·星尘", 2: "青·极地", 3: "粉·落樱", 4: "黄·落日"}
    for ti in (0, 1, 2, 3, 4):
        s = star(page, ti)
        if not s:
            R[names[ti]] = "无星"
            continue
        click(page, s["x"], s["y"])
        page.wait_for_timeout(2100)
        R[names[ti]] = page.evaluate(PROBE)
        page.screenshot(path=OUT + f"world3_{ti}.png")
        click(page, s["x"], s["y"])
        page.wait_for_timeout(1900)

    # ② 黄世界的剪影：右边缘应贴近画面右边、垂直居中
    s4 = star(page, 4)
    if s4:
        click(page, s4["x"], s4["y"])
        page.wait_for_timeout(2200)
        R["剪影位置"] = page.evaluate("""() => {
            const cv = document.getElementById('air-bg');
            const g = cv.getContext('2d');
            let minX = 1e9, maxX = -1, minY = 1e9, maxY = -1;
            for (let y = 0; y < cv.height; y += 3) {
                for (let x = Math.round(cv.width * 0.45); x < cv.width; x += 3) {
                    const d = g.getImageData(x, y, 1, 1).data;
                    if (d[3] < 20) {
                        if (x < minX) minX = x; if (x > maxX) maxX = x;
                        if (y < minY) minY = y; if (y > maxY) maxY = y;
                    }
                }
            }
            return { 左: Math.round(minX / cv.width * 100) / 100, 右: Math.round(maxX / cv.width * 100) / 100,
                     上: Math.round(minY / cv.height * 100) / 100, 下: Math.round(maxY / cv.height * 100) / 100,
                     垂直中心: Math.round((minY + maxY) / 2 / cv.height * 100) / 100 };
        }""")
        page.screenshot(path=OUT + "world3_girl_right.png")

    page.wait_for_timeout(600)
    R["帧率"] = page.evaluate("""() => new Promise(res => {
        let n = 0; const t0 = performance.now();
        (function l(){ n++; if (performance.now() - t0 < 1500) requestAnimationFrame(l); else res(Math.round(n/1.5)); })();
    })""")
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
