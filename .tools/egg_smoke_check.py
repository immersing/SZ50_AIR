# -*- coding: utf-8 -*-
"""精确核对：① 树的数量 ② 小屋烟囱正上方是否真的有炊烟（局部采样）
③ 小屋的窗是否发暖光 ④ 帧率"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}

PROBE = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const st = __airBgState();
    const bd = st.band;
    // 小屋位置 → 烟囱附近局部采样（烟应在其上方）
    const hx = st.house ? st.house.x * W : null;
    let plume = null, nearby = null;
    if (hx) {
        const hy = Math.round(H * 0.90);                 // 山脊线附近
        const sample = (x0, y0, w, h) => {
            let s = 0, n = 0, warm = 0;
            for (let y = y0; y < y0 + h; y += 2) {
                for (let x = x0; x < x0 + w; x += 2) {
                    if (x < 0 || y < 0 || x >= W || y >= H) continue;
                    const d = g.getImageData(x, y, 1, 1).data;
                    if (d[3] < 40) continue;
                    const lum = d[0] * 0.299 + d[1] * 0.587 + d[2] * 0.114;
                    s += lum; n++;
                    if (d[0] - d[2] > 30) warm++;
                }
            }
            return n ? { lum: Math.round(s / n * 10) / 10, warm: warm, n: n } : null;
        };
        plume = sample(Math.round(hx) - 14, hy - 90, 28, 80);     // 烟囱上方
        nearby = sample(Math.round(hx) + 120, hy - 90, 28, 80);   // 旁边的同高度空气（对照）
    }
    return { trees: st.trees, house: st.house, smokes: st.smokes, towerX: st.towerX,
             plume: plume, nearby: nearby };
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
