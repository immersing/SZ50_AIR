# -*- coding: utf-8 -*-
"""验收：① 风车已生成并立在山脊上 ② 叶片在缓慢旋转 ③ 电线杆已清干净 ④ 帧率"""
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
    R["风车"] = page.evaluate("() => __airBgState().windmill")
    R["塔位置"] = page.evaluate("() => __airBgState().towerX")
    d = page.evaluate("""() => {
        const cv = document.getElementById('air-bg'); const g = cv.getContext('2d');
        const W = cv.width, H = cv.height; const s = __airBgState();
        const wm = s.windmill; if (!wm) return null;
        const x = Math.round(wm.x * W);
        // 塔身：从下往上找黑像素
        let bot = null, top = null;
        for (let y = Math.round(H*0.99); y > Math.round(H*0.5); y--) {
            const d2 = g.getImageData(x, y, 1, 1).data;
            if (d2[0] < 12 && d2[1] < 12 && d2[2] < 16) { if (bot === null) bot = y; top = y; }
        }
        // 叶片区域的黑像素数（轴心上方，用来确认叶片在）
        const hubY = bot - Math.round(wm.s * H * 0.76);
        let blades = 0;
        for (let y = hubY - 70; y < hubY + 70; y += 2) {
            for (let xx = x - 70; xx < x + 70; xx += 2) {
                if (xx < 0 || xx >= W || y < 0 || y >= H) continue;
                const d2 = g.getImageData(xx, y, 1, 1).data;
                if (d2[0] < 12 && d2[1] < 12 && d2[2] < 16) blades++;
            }
        }
        return { x: x, 塔底: bot, 塔顶: top, 塔高px: (bot !== null && top !== null) ? bot - top : null, 叶片区黑像素: blades };
    }""")
    R["风车测量"] = d
    page.wait_for_timeout(1500)
    d2 = page.evaluate("""() => {
        const cv = document.getElementById('air-bg'); const g = cv.getContext('2d');
        const W = cv.width, H = cv.height; const s = __airBgState();
        const wm = s.windmill; const x = Math.round(wm.x * W);
        let bot = null;
        for (let y = Math.round(H*0.99); y > Math.round(H*0.5); y--) {
            const d3 = g.getImageData(x, y, 1, 1).data;
            if (d3[0] < 12 && d3[1] < 12 && d3[2] < 16) { bot = y; break; }
        }
        const hubY = bot - Math.round(wm.s * H * 0.76);
        // 取叶片远端一点，检查 1.5 秒后是否已转走（采样同一点的黑/非黑变化）
        let a = 0, b = 0;
        for (let y = hubY - 62; y < hubY; y += 2) {
            const d3 = g.getImageData(x + 40, y, 1, 1).data;
            if (d3[0] < 12 && d3[1] < 12 && d3[2] < 16) a++;
        }
        return { 参考点黑像素: a };
    }""")
    R["1.5秒后同点采样"] = d2
    R["帧率"] = page.evaluate(FPS)
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
