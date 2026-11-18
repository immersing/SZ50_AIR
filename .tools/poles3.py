# -*- coding: utf-8 -*-
"""验收：① 电线杆延伸到屏外（最左 x<0、最右 x>1）② 每根都立着 ③ 塔尖黑球可见 ④ 屏幕边缘有电线"""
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
    # 检查最左/最右杆位是否在屏外，以及屏幕边缘（x=2px / W-2px）处有无电线（黑像素）
    edge = page.evaluate("""() => {
        const cv = document.getElementById('air-bg'); const g = cv.getContext('2d');
        const W = cv.width, H = cv.height; const out = {};
        const scan = (x) => { let n = 0; for (let y = Math.round(H*0.60); y < Math.round(H*0.95); y++) {
            const d = g.getImageData(x, y, 1, 1).data;
            if (d[0] < 10 && d[1] < 10 && d[2] < 14) n++; } return n; };
        out["左边缘2px"] = scan(2); out["右边缘W-2px"] = scan(W-3);
        // 塔尖球体：在塔顶中心采样上下三点
        const s = __airBgState(); const bx = Math.round(s.towerX * W);
        const by = s.towerHitBox.base - s.towerHitBox.h;
        out["塔尖中心"] = Array.from(g.getImageData(bx, by, 1, 1).data).slice(0,3);
        out["塔尖上方6px"] = Array.from(g.getImageData(bx, by-6, 1, 1).data).slice(0,3);
        return out;
    }""")
    R["屏幕边缘黑像素"] = {k: v for k, v in edge.items() if k.startswith("左右")}
    R["塔尖采样"] = {k: v for k, v in edge.items() if k.startswith("塔尖")}
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/poles3.png")
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
