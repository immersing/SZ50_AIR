# -*- coding: utf-8 -*-
"""验收：① 塔身中部不再过鼓（≈1.05 倍）② 塔内线条数减少 ③ 电线杆仍在 ④ 帧率"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {}
FPS = """() => new Promise(res => { let n = 0; const t0 = performance.now();
    (function l(){ n++; if (performance.now() - t0 < 1500) requestAnimationFrame(l); else res(Math.round(n/1.5)); })(); })"""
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
    R["电线杆"] = page.evaluate("() => __airBgState().poles")
    d = page.evaluate("""() => {
        const cv = document.getElementById('air-bg'); const g = cv.getContext('2d');
        const W = cv.width, H = cv.height; const s = __airBgState();
        const bx = Math.round(s.towerX * W), base = s.towerHitBox.base, th = s.towerHitBox.h;
        const rows = [];
        for (const f of [0.2, 0.35, 0.46, 0.6, 0.75]) {
            const y = Math.round(base - th * f);
            let l = null, r = null;
            for (let x = bx - 60; x <= bx + 60; x++) {
                const d2 = g.getImageData(x, y, 1, 1).data;
                const ink = d2[0] < 12 && d2[1] < 12 && d2[2] < 16;
                const lamp = d2[0] > 90 && d2[0] - d2[2] > 25;
                if (ink || lamp) { if (l === null) l = x; r = x; }
            }
            rows.push({ 高度: f, 宽: (l !== null) ? r - l + 1 : 0 });
        }
        // 塔内「横向黑线」的条数（数中轴线上的黑段）
        let segs = 0, prev = false;
        for (let f = 0.08; f < 0.95; f += 0.005) {
            const y = Math.round(base - th * f);
            const d2 = g.getImageData(bx, y, 1, 1).data;
            const ink = d2[0] < 12 && d2[1] < 12;
            if (ink && !prev) segs++;
            prev = ink;
        }
        return { rows: rows, 中轴黑段数: segs };
    }""")
    R["塔身宽度"] = d["rows"]
    R["中轴黑段数(横杆+球)"] = d["中轴黑段数"]
    R["帧率"] = page.evaluate(FPS)
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
