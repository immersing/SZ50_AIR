# -*- coding: utf-8 -*-
"""验收：塔身是否呈三角形（顶部宽度应收敛到 ~0、底部最宽）"""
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
        // 沿塔高采样：每个高度上量「黑剪影」的左右边界（塔身格构在剪影范围内）
        const rows = [];
        for (let f = 0.02; f <= 0.98; f += 0.12) {
            const y = Math.round(base - th * f);
            let l = null, r = null;
            for (let x = bx - 60; x <= bx + 60; x++) {
                const d2 = g.getImageData(x, y, 1, 1).data;
                const isInk = d2[0] < 12 && d2[1] < 12 && d2[2] < 16;
                const isLamp = d2[0] > 90 && d2[0] - d2[2] > 25;
                if (isInk || isLamp) { if (l === null) l = x; r = x; }
            }
            rows.push({ 高度比例: Math.round(f*100)/100, 宽度px: (l !== null) ? r - l + 1 : 0 });
        }
        return { rows: rows, base: base, th: th, bx: bx };
    }""")
    R["塔身各高度的宽度"] = d["rows"]
    ws = [q["宽度px"] for q in d["rows"]]
    R["顶部宽度"] = ws[-1] if ws else None
    R["底部宽度"] = ws[0] if ws else None
    R["是否三角形"] = "是（顶部明显窄于底部）" if ws and ws[-1] < ws[0] * 0.45 else "否"
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
