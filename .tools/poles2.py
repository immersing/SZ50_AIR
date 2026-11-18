# -*- coding: utf-8 -*-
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
    R["电线杆"] = page.evaluate("() => __airBgState().poles")
    R["塔位置"] = page.evaluate("() => __airBgState().towerX")
    # 在每根杆的位置检查是否有黑剪影向上突出
    prof = page.evaluate("""() => {
        const cv = document.getElementById('air-bg'); const g = cv.getContext('2d');
        const W = cv.width, H = cv.height; const s = __airBgState(); const out = [];
        for (const q of s.poles) {
            const x = Math.round(q.x * W); let top = null;
            for (let y = Math.round(H*0.60); y < Math.round(H*0.95); y++) {
                const d = g.getImageData(x, y, 1, 1).data;
                if (d[0] < 8 && d[1] < 8 && d[2] < 12) { top = Math.round(y/H*1000)/1000; break; }
            }
            out.push({ x: q.x, 顶端: top });
        }
        return out;
    }""")
    R["每根杆位的最顶端黑像素"] = prof
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
