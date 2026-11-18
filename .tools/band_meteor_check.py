# -*- coding: utf-8 -*-
"""验证：① 银河带是否看得见（带内 vs 带外亮度差）② 流星寿命与在屏时间占比"""
import json, time
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}

PROBE = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const lum = (x, y) => { const d = g.getImageData(Math.round(x), Math.round(y), 1, 1).data;
        return Math.round(d[0]*0.299 + d[1]*0.587 + d[2]*0.114); };
    const st = __airBgState();
    const b = st.band;
    // 沿银河带中线取 5 个点，取与它们垂直偏移 0.35H 的带外点做对照
    const ang = b.ang, ux = Math.cos(ang), uy = Math.sin(ang), nx = -uy, ny = ux;
    const cx = b.cx * W, cy = b.cy * H;
    let inSum = 0, outSum = 0;
    for (let k = -2; k <= 2; k++) {
        const bx = cx + ux * k * W * 0.18, by = cy + uy * k * W * 0.18;
        inSum += lum(bx, by);
        outSum += lum(bx + nx * H * 0.38, by + ny * H * 0.38);
    }
    return { band: { ang: b.ang, cx: b.cx, cy: b.cy, w: b.w },
             带内平均: Math.round(inSum / 5), 带外平均: Math.round(outSum / 5),
             meteors: st.meteors };
}"""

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
    page.wait_for_timeout(4200)
    d = page.evaluate(PROBE)
    R["银河带"] = {"参数": d["band"], "带内平均亮度": d["带内平均"], "带外平均亮度": d["带外平均"],
                   "差": d["带内平均"] - d["带外平均"]}
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/band_check.png")

    # 采样 12 秒内「屏上有流星」的时间占比（寿命越长占比越高）
    hits = 0
    for _ in range(24):
        page.wait_for_timeout(500)
        n = page.evaluate("() => __airBgState().meteors")
        if n > 0:
            hits += 1
    R["流星在屏占比"] = "%d/24 次采样（%.0f%%）" % (hits, hits / 24 * 100)
    R["报错"] = errs[:3]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
