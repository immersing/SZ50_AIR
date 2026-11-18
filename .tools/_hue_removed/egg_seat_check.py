# -*- coding: utf-8 -*-
"""逐棵核查：每个树/房子底部与它下方的像素之间，是否还夹着「天空/暖光」的缝隙。
判据：从落座点继续往下扫 26px，若中间出现亮度 > 22 的像素 → 说明底部没有真正落在地面上（悬空）。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
PROBE = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const st = __airBgState();
    const lum = (x, y) => {
        const d = g.getImageData(x, y, 1, 1).data;
        return { l: (d[0]*0.299 + d[1]*0.587 + d[2]*0.114) * (d[3]/255), a: d[3] };
    };
    const bad = [];
    (st.treeList || []).forEach((t, i) => {
        let gap = 0;
        for (let dy = 2; dy <= 26; dy++) {
            const p = lum(t.x, t.y + dy);
            if (p.a > 150 && p.l > 22) { gap++; }
        }
        if (gap > 0) bad.push({ i: i, x: t.x, y: t.y, gapPx: gap });
    });
    let houseBad = null;
    if (st.house) {
        let gap = 0;
        const hx = Math.round(st.house.x * W);
        for (let dy = 2; dy <= 26; dy++) {
            const p = lum(hx, st.houseDrawY + dy);
            if (p.a > 150 && p.l > 22) gap++;
        }
        houseBad = { gapPx: gap };
    }
    // 全画面再数一次「暗-亮-暗」断层（改用更严格的阈值：暗<10、亮>22 且连续 ≥4px）
    let cols = 0, scanned = 0;
    for (let x = 2; x < W; x += 3) {
        let seenDark = false, gap = 0, bad2 = false;
        for (let y = H - 3; y > Math.round(H * 0.70); y -= 1) {
            const p = lum(x, y);
            const dark = p.a > 150 && p.l < 10;
            if (dark) { if (seenDark && gap >= 4) { bad2 = true; break; } seenDark = true; gap = 0; }
            else if (seenDark) { gap++; }
        }
        scanned++;
        if (bad2) cols++;
    }
    return { trees: st.trees, house: st.house, houseDrawY: st.houseDrawY,
             badTrees: bad, houseBad: houseBad, gapCols: cols, scanned: scanned };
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
