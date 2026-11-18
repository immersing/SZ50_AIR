# -*- coding: utf-8 -*-
"""最终核对：塔身是否为干净的黑色剪影（用「最暗像素」判据，不受塔顶光晕干扰）。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
PROBE = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const st = __airBgState();
    const cx = Math.round(st.towerX * W);
    // 塔身范围：塔中心 ±12px 列、从 0.80H 到 0.95H
    let minLum = 255, darkPx = 0, n = 0, minAt = null;
    for (let y = Math.round(H * 0.79); y < Math.round(H * 0.95); y += 1) {
        for (let x = cx - 12; x <= cx + 12; x += 1) {
            if (x < 0 || x >= W) continue;
            const d = g.getImageData(x, y, 1, 1).data;
            if (d[3] < 150) continue;
            const lum = (d[0] * 0.299 + d[1] * 0.587 + d[2] * 0.114) * (d[3] / 255);
            n++;
            if (lum < minLum) { minLum = lum; minAt = [x, y]; }
            if (lum < 12) darkPx++;
        }
    }
    // 对照：同一高度、远离塔与树的空气
    let refLum = 0, refN = 0;
    for (let y = Math.round(H * 0.80); y < Math.round(H * 0.86); y += 2) {
        for (let x = Math.round(W * 0.05); x < Math.round(W * 0.12); x += 2) {
            const d = g.getImageData(x, y, 1, 1).data;
            if (d[3] < 150) continue;
            refLum += (d[0] * 0.299 + d[1] * 0.587 + d[2] * 0.114) * (d[3] / 255); refN++;
        }
    }
    return { towerX: st.towerX, minLum: Math.round(minLum * 10) / 10, minAt: minAt,
             darkPx: darkPx, boxSamples: n,
             refAirLum: refN ? Math.round(refLum / refN * 10) / 10 : null,
             trees: st.trees, house: st.house };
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
