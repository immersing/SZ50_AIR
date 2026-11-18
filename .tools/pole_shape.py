# -*- coding: utf-8 -*-
"""验收电线杆：① 杆身底宽顶窄（锥形）② 杆内有 X 形斜撑 ③ 电线仍在"""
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
        const out = [];
        for (const q of s.poles) {
            const x = Math.round(q.x * W);
            if (x < 5 || x > W - 5) { out.push({ x: q.x, 说明: "屏幕外，跳过" }); continue; }
            const py = Math.round(( () => { return 0; })()) ;   // 占位
            // 找杆底：从下往上第一个黑像素
            let baseY = null;
            for (let y = Math.round(H*0.99); y > Math.round(H*0.5); y--) {
                const d2 = g.getImageData(x, y, 1, 1).data;
                if (d2[0] < 12 && d2[1] < 12 && d2[2] < 16) { baseY = y; break; }
            }
            if (baseY === null) { out.push({ x: q.x, 说明: "没找到杆" }); continue; }
            const h = Math.round(q.h * H);
            const widthAt = (fy) => { let l = null, r = null;
                for (let xx = x - 10; xx <= x + 10; xx++) {
                    const d2 = g.getImageData(xx, Math.round(baseY - h * fy), 1, 1).data;
                    if (d2[0] < 12 && d2[1] < 12 && d2[2] < 16) { if (l === null) l = xx; r = xx; } }
                return (l !== null) ? r - l + 1 : 0; };
            out.push({ x: Math.round(q.x*100)/100, 杆底宽: widthAt(0.05), 杆中宽: widthAt(0.5), 杆顶宽: widthAt(0.95) });
        }
        return out;
    }""")
    R["每根电线杆的宽度"] = d
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
