# -*- coding: utf-8 -*-
"""验收：① 塔身是否纯黑剪影 ② 树是否更高 ③ 房子是否更大 ④ 帧率"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}

PROBE = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const st = __airBgState();
    const px = (x, y) => { const d = g.getImageData(Math.round(x), Math.round(y), 1, 1).data; return [d[0], d[1], d[2], d[3]]; };

    // ① 塔身：塔中心、山脊线上方一点的位置
    const ridgeAt = (xr) => {
        // 与实现一致的近似：山脊线在 0.885~0.955 H 之间
        return 0.92 * H;
    };
    const tx = st.towerX * W, ty = ridgeAt() - H * 0.03;
    const towerPx = px(tx, ty);

    // ② 山脊线以上暗像素的最高点（越高说明树/塔越高）
    let topY = H;
    for (let y = Math.round(H * 0.70); y < Math.round(H * 0.95); y += 2) {
        for (let x = 0; x < W; x += 3) {
            const d = g.getImageData(x, y, 1, 1).data;
            if (d[3] < 150) continue;
            const lum = d[0] * 0.299 + d[1] * 0.587 + d[2] * 0.114;
            if (lum < 10) { if (y < topY) { topY = y; } break; }
        }
    }
    // ③ 房子：小屋 x 附近，向上找暗像素的高度与宽度
    let housePx = null;
    if (st.house) {
        const hx = st.house.x * W;
        let hTop = H, hLeft = W, hRight = 0;
        for (let y = Math.round(H * 0.84); y < Math.round(H * 0.96); y += 2) {
            for (let x = Math.round(hx) - 60; x < Math.round(hx) + 60; x += 2) {
                if (x < 0 || x >= W) continue;
                const d = g.getImageData(x, y, 1, 1).data;
                if (d[3] < 150) continue;
                const lum = d[0] * 0.299 + d[1] * 0.587 + d[2] * 0.114;
                if (lum < 10) {
                    if (y < hTop) hTop = y;
                    if (x < hLeft) hLeft = x;
                    if (x > hRight) hRight = x;
                }
            }
        }
        housePx = { top: hTop, w: hRight - hLeft, h: Math.round(H * 0.955) - hTop };
    }
    return { towerPx: towerPx, towerX: st.towerX, topDarkY: topY, topDarkFrac: Math.round(topY / H * 1000) / 1000,
             trees: st.trees, house: st.house, housePx: housePx, smokes: st.smokes, H: H };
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
    R = page.evaluate(PROBE)
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/horizon_final.png")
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
