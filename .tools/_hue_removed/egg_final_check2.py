# -*- coding: utf-8 -*-
"""最终验收（修正状态管理版）：逐个色槽进入，检查黑剪影元素与帧率，并按实际色槽退回。"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
FPS = """() => new Promise(res => { let n = 0; const t0 = performance.now();
    (function l(){ n++; if (performance.now() - t0 < 1800) requestAnimationFrame(l); else res(Math.round(n/1.8)); })(); })"""
INK = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const d = g.getImageData(0, 0, cv.width, cv.height).data;
    const W = cv.width, H = cv.height;
    let ink = 0, n = 0;
    const colHit = new Array(60).fill(0);
    for (let y = 0; y < H; y += 3) {
        for (let x = 0; x < W; x += 3) {
            const i = (y * W + x) * 4; n++;
            if (d[i + 3] < 20) continue;
            const l = d[i] * 0.299 + d[i+1] * 0.587 + d[i+2] * 0.114;
            if (l < 14) { ink++; colHit[Math.min(59, (x / W * 60) | 0)] = 1; }
        }
    }
    let cols = 0; for (let k = 0; k < 60; k++) if (colHit[k]) cols++;
    return { inkRatio: Math.round(ink / n * 10000) / 100, cols: cols, pick: __airBgState().huePick };
}"""
R = {}
def star(page, ti):
    st = page.evaluate("() => __airBgState().slotStars")
    return st[ti] if st else None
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
    named = {0: "蓝·海鸥", 1: "紫·星尘", 2: "青·雪花", 3: "粉·樱花", 4: "黄·枫叶"}
    for ti in (0, 1, 2, 3, 4):
        s = star(page, ti)
        if not s: R[named[ti]] = "无星"; continue
        page.mouse.click(s["x"], s["y"])
        page.wait_for_timeout(2400)
        pick = page.evaluate("() => __airBgState().huePick")
        if pick != ti:                       # 可能因粒子漂移点到别的星，再点一次
            s = star(page, ti)
            page.mouse.click(s["x"], s["y"])
            page.wait_for_timeout(2400)
            pick = page.evaluate("() => __airBgState().huePick")
        d = page.evaluate(INK)
        R[named[ti]] = {"实际色槽": pick, "剪影占比%": d["inkRatio"], "横跨列/60": d["cols"], "帧率": page.evaluate(FPS)}
        page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/f2_%d.png" % ti)
        cur = page.evaluate("() => __airBgState().huePick")     # 按实际色槽退回
        if cur >= 0:
            s2 = star(page, cur)
            if s2:
                page.mouse.click(s2["x"], s2["y"])
                page.wait_for_timeout(2200)
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
