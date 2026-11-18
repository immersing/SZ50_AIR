# -*- coding: utf-8 -*-
"""验收：塔高/塔宽/球径；黑球与灯珠是否同尺寸"""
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
        const bx = Math.round(s.towerX * W), base = s.towerHitBox.base;
        // 量塔高：从塔基往上找连续有黑/亮像素的最大高度
        let top = null;
        for (let y = base; y > Math.round(H*0.5); y--) {
            const d2 = g.getImageData(bx, y, 1, 1).data;
            const isInk = d2[0] < 12 && d2[1] < 12 && d2[2] < 16;
            const isLamp = d2[0] > 90 && d2[0] - d2[2] > 25;
            if (!isInk && !isLamp) { top = y + 1; break; }
        }
        // 量塔身底宽：在塔基往上 6px 处横扫
        const yy = base - 6; let l = null, r = null;
        for (let x = bx - 80; x < bx + 80; x++) {
            const d2 = g.getImageData(x, yy, 1, 1).data;
            if (d2[0] < 12 && d2[1] < 12 && d2[2] < 16) { if (l === null) l = x; r = x; }
        }
        return { 塔基: base, 塔顶: top, 塔高px: top ? base - top : null, 底宽px: (l !== null) ? r - l + 1 : null,
                 合理球径px: (l !== null) ? Math.round((r - l + 1) / 2) : null };
    }""")
    R["塔尺寸"] = d
    R["灯亮/灭时球心采样"] = page.evaluate("""() => {
        const cv = document.getElementById('air-bg'); const g = cv.getContext('2d');
        const s = __airBgState(); const W = cv.width;
        const bx = Math.round(s.towerX * W), by = s.towerHitBox.base - s.towerHitBox.h;
        const row = [];
        for (let dx = -14; dx <= 14; dx += 2) {
            const d2 = g.getImageData(bx + dx, by, 1, 1).data;
            row.push([dx, d2[0]]);
        }
        return row;
    }""")
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
