# -*- coding: utf-8 -*-
"""验收：萤火虫的高度与大小（读实际绘制位置/半径）"""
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
        const W = cv.width, H = cv.height;
        // 在地平线以上那条带里找暖黄光点（R 高、B 低）
        const hits = [];
        for (let y = Math.round(H*0.70); y < Math.round(H*0.97); y += 2) {
            for (let x = 0; x < W; x += 2) {
                const d2 = g.getImageData(x, y, 1, 1).data;
                if (d2[0] > 200 && d2[1] > 170 && d2[2] < 190 && d2[0] - d2[2] > 45) { hits.push([x, y]); }
            }
        }
        const ys = hits.map(h => h[1]);
        return { n: hits.length, yMin: ys.length ? Math.round(Math.min(...ys)/H*1000)/1000 : null,
                 yMax: ys.length ? Math.round(Math.max(...ys)/H*1000)/1000 : null,
                 fireflies: __airBgState().fireflies };
    }""")
    R["暖黄光点像素数"] = d["n"]
    R["纵向范围(占屏高)"] = [d["yMin"], d["yMax"]]
    R["萤火虫数量"] = d["fireflies"]
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/firefly.png")
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
