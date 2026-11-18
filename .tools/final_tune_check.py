# -*- coding: utf-8 -*-
"""终检：① 暖光强度 ② 银河带中轴 vs 两侧（应不再有「中间亮线」）"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {}
S = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const st = __airBgState();
    const b = st.band;
    const ang = b.ang, ux = Math.cos(ang), uy = Math.sin(ang), nx = -uy, ny = ux;
    const cx = b.cx * W, cy = b.cy * H;
    const lum = (x, y) => { const d = g.getImageData(Math.round(x), Math.round(y), 1, 1).data;
        return Math.round(d[0]*0.299 + d[1]*0.587 + d[2]*0.114); };
    // 沿带的中轴取点（t = -1..1），以及各点垂直方向 ±半宽处的亮度
    const 中轴 = [], 侧 = [];
    for (let k = -2; k <= 2; k++) {
        const bx = cx + ux * k * W * 0.16, by = cy + uy * k * W * 0.16;
        中轴.push(lum(bx, by));
        const off = b.w * Math.max(W, H) * 0.55;
        侧.push(lum(bx + nx * off, by + ny * off));
    }
    let warm = 0, warm2 = 0;
    for (let k = 0; k < 5; k++) {
        const d = g.getImageData(Math.round(W*(0.2+k*0.15)), Math.round(H*0.78), 1, 1).data;
        warm += (d[0] - d[2]);
        const d2 = g.getImageData(Math.round(W*(0.2+k*0.15)), Math.round(H*0.84), 1, 1).data;
        warm2 += (d2[0] - d2[2]);
    }
    const avg = a => Math.round(a.reduce((x, y) => x + y, 0) / a.length);
    return { 中轴平均: avg(中轴), 中轴各点: 中轴, 侧翼平均: avg(侧), 暖光_R减B_078H: Math.round(warm/5), 暖光_R减B_084H: Math.round(warm2/5), fade: st.fade };
}"""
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
    page.click("#brand-star"); page.wait_for_timeout(4200)
    R = page.evaluate(S)
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/final_tune.png")
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
