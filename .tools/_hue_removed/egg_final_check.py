# -*- coding: utf-8 -*-
"""最终验收：各世界的黑剪影元素（近黑像素应分散、不成大块）+ 干净帧率。"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
FPS = """() => new Promise(res => { let n = 0; const t0 = performance.now();
    (function l(){ n++; if (performance.now() - t0 < 2000) requestAnimationFrame(l); else res(Math.round(n/2)); })(); })"""
INK = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const d = g.getImageData(0, 0, cv.width, cv.height).data;
    let ink = 0, n = 0, cols = 0, colHas = 0;
    const W = cv.width, H = cv.height;
    const colHit = new Array(60).fill(0);
    for (let y = 0; y < H; y += 3) {
        for (let x = 0; x < W; x += 3) {
            const i = (y * W + x) * 4;
            n++;
            if (d[i + 3] < 20) continue;
            const l = d[i] * 0.299 + d[i+1] * 0.587 + d[i+2] * 0.114;
            if (l < 14) { ink++; colHit[Math.min(59, (x / W * 60) | 0)] = 1; }
        }
    }
    for (let k = 0; k < 60; k++) if (colHit[k]) cols++;
    return { inkRatio: Math.round(ink / n * 10000) / 100, spreadCols: cols, pick: __airBgState().huePick };
}"""
R = {}
with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:150]))
    page.goto(BASE, wait_until="load"); page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn"); page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star"); page.wait_for_timeout(4000)
    R["彩蛋·星空态 帧率"] = page.evaluate(FPS)
    named = {0: "蓝·海鸥", 1: "紫·星尘", 2: "青·雪花", 3: "粉·樱花", 4: "黄·枫叶+落日"}
    for ti in (0, 2, 3, 4, 1):
        st = page.evaluate("() => __airBgState().slotStars")
        s = st[ti]
        if not s: continue
        page.mouse.click(s["x"], s["y"])
        page.wait_for_timeout(2500)
        d = page.evaluate(INK)
        fps = page.evaluate(FPS)
        R[named[ti]] = {"剪影像素占比%": d["inkRatio"], "横向覆盖列(共60)": d["spreadCols"],
                        "huePick": d["pick"], "帧率": fps}
        page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/final_%d.png" % ti)
        page.mouse.click(s["x"], s["y"])
        page.wait_for_timeout(2100)
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
