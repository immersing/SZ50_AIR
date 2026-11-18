# -*- coding: utf-8 -*-
"""重建后验收：① 银河带是「微光」不是刺眼亮带 ② 地平线暖光回来了 ③ 彩蛋整体正常"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}

PROBE = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const px = (fx, fy) => { const d = g.getImageData(Math.round(W*fx), Math.round(H*fy), 1, 1).data;
        return { l: Math.round(d[0]*0.299 + d[1]*0.587 + d[2]*0.114), r: d[0], b: d[2] }; };
    const st = __airBgState();
    const b = st.band;
    let 带内 = 0, 带外 = 0;
    if (b) {
        const ang = b.ang, ux = Math.cos(ang), uy = Math.sin(ang), nx = -uy, ny = ux;
        const cx = b.cx * W, cy = b.cy * H;
        for (let k = -2; k <= 2; k++) {
            const bx = cx + ux * k * W * 0.16, by = cy + uy * k * W * 0.16;
            const d1 = g.getImageData(Math.round(bx), Math.round(by), 1, 1).data;
            带内 += d1[0]*0.299 + d1[1]*0.587 + d1[2]*0.114;
            const d2 = g.getImageData(Math.round(bx + nx * H * 0.34), Math.round(by + ny * H * 0.34), 1, 1).data;
            带外 += d2[0]*0.299 + d2[1]*0.587 + d2[2]*0.114;
        }
    }
    // 地平线暖光：山脊上方一条带上应偏暖（R > B）
    let warm = 0;
    for (let k = 0; k < 5; k++) { const p = px(0.2 + k * 0.15, 0.78); warm += (p.r - p.b); }
    return { fade: st.fade, phase: st.phase, particles: st.particles, band: b,
             带内: Math.round(带内 / 5), 带外: Math.round(带外 / 5), 暖光_R减B: Math.round(warm / 5),
             山脊点: st.ridgePts, 树: st.trees, 塔x: st.towerX };
}"""

with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:160]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star")
    page.wait_for_timeout(4200)
    d = page.evaluate(PROBE)
    R["彩蛋态"] = {k: d[k] for k in ("fade", "phase", "particles", "山脊点", "树", "塔x")}
    R["银河带"] = {"参数": d["band"], "带内亮度": d["带内"], "带外亮度": d["带外"], "差": d["带内"] - d["带外"]}
    R["地平线暖光"] = {"R减B 平均": d["暖光_R减B"], "判据": "> 0 表示偏暖（暖光在）"}
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/rebuild_check.png")
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
