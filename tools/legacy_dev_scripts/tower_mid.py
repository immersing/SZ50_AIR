# -*- coding: utf-8 -*-
"""验收：塔身轮廓（底→中变宽→尖顶），且塔基附近没有超宽凸块"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {}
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
    d = page.evaluate("""() => {
        const cv = document.getElementById('air-bg'); const g = cv.getContext('2d');
        const W = cv.width, H = cv.height; const s = __airBgState();
        const bx = Math.round(s.towerX * W), base = s.towerHitBox.base, th = s.towerHitBox.h;
        const rows = [];
        for (const f of [0.0, 0.1, 0.25, 0.4, 0.5, 0.7, 0.9]) {
            const y = Math.min(H - 1, Math.round(base - th * f));
            let l = null, r = null;
            for (let x = bx - 70; x <= bx + 70; x++) {
                const d2 = g.getImageData(x, y, 1, 1).data;
                const ink = d2[0] < 12 && d2[1] < 12 && d2[2] < 16;
                const lamp = d2[0] > 90 && d2[0] - d2[2] > 25;
                if (ink || lamp) { if (l === null) l = x; r = x; }
            }
            rows.push({ 高度: f, 宽: (l !== null) ? r - l + 1 : 0 });
        }
        return { rows: rows, bx: bx, base: base, th: th };
    }""")
    R["塔身各高度宽度"] = d["rows"]
    ws = [q["宽"] for q in d["rows"]]
    R["判据(应 底<中、中>上)"] = {"底": ws[0], "中": max(ws[2:5]) if len(ws) > 4 else None, "上": ws[-1]}
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
