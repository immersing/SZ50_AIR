# -*- coding: utf-8 -*-
"""地平线新增元素验收：山脊上的树 / 冒炊烟的小屋（含暖窗与烟）是否画出来，以及帧率。
判据：山脊线**上方**那条带（0.86~0.93H）本来只有天空，出现暗像素就说明有树/房子的剪影；
      该带里出现偏暖像素说明小屋的窗亮着。"""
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

    // 山脊线之上的一条带：本应只有天空
    let dark = 0, warm = 0, n = 0;
    const y0 = Math.round(H * 0.855), y1 = Math.round(H * 0.93);
    for (let y = y0; y < y1; y += 2) {
        for (let x = 0; x < W; x += 2) {
            const d = g.getImageData(x, y, 1, 1).data;
            if (d[3] < 60) continue;
            n++;
            const lum = d[0] * 0.299 + d[1] * 0.587 + d[2] * 0.114;
            if (lum < 14) dark++;
            if (d[0] > 90 && d[0] - d[2] > 40) warm++;
        }
    }
    // 炊烟：中性偏亮的像素（R≈G≈B 且比夜空亮），在 0.78~0.92 之间
    let haze = 0;
    for (let y = Math.round(H * 0.78); y < Math.round(H * 0.92); y += 2) {
        for (let x = 0; x < W; x += 2) {
            const d = g.getImageData(x, y, 1, 1).data;
            if (d[3] < 60) continue;
            const lum = d[0] * 0.299 + d[1] * 0.587 + d[2] * 0.114;
            const neutral = Math.abs(d[0] - d[2]) < 16 && Math.abs(d[1] - d[2]) < 16;
            if (lum > 26 && lum < 95 && neutral) haze++;
        }
    }
    return { trees: st.trees, smokes: st.smokes, house: st.house, ridgePts: st.ridgePts,
             towerX: st.towerX, darkAboveRidge: dark, warmAboveRidge: warm, smokeHaze: haze, sampled: n };
}"""


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:130]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star")
    page.wait_for_timeout(3600)
    R["第一次"] = page.evaluate(PROBE)
    page.screenshot(path=OUT + "ground_tree_house.png")
    page.evaluate("""() => { window.__fpsOn = true; window.__fpsLog = [];
        let c = 0, t0 = performance.now();
        (function l(){ if(!window.__fpsOn) return; c++;
            const n = performance.now();
            if (n - t0 >= 400) { window.__fpsLog.push(Math.round(c*1000/(n-t0))); c = 0; t0 = n; }
            requestAnimationFrame(l); })(); }""")
    page.wait_for_timeout(2400)
    R["帧率"] = page.evaluate("() => window.__fpsLog.slice()")
    R["报错"] = errs[:3]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
