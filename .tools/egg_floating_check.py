# -*- coding: utf-8 -*-
"""验收用户报的三个问题是否解决：
① 「树悬空 / 房子一半悬空」→ 逐列扫描地平线，看是否存在「暗-亮-暗」断层（断层 = 有东西悬空）
② 房子比例与门窗 ③ 塔是否更高"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}

PROBE = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const st = __airBgState();
    const lumAt = (x, y) => {
        const d = g.getImageData(x, y, 1, 1).data;
        return { l: (d[0]*0.299 + d[1]*0.587 + d[2]*0.114) * (d[3]/255), a: d[3], r: d[0], b: d[2] };
    };

    // ① 逐列扫断层：从屏幕底部往上，暗像素之间不应再出现亮像素
    let gapCols = 0, scanned = 0;
    for (let x = 2; x < W; x += 4) {
        let seenDark = false, gap = 0, bad = false;
        for (let y = H - 3; y > Math.round(H * 0.74); y -= 1) {
            const p = lumAt(x, y);
            const dark = p.a > 150 && p.l < 10;
            if (dark) {
                if (seenDark && gap >= 3) { bad = true; break; }
                seenDark = true; gap = 0;
            } else if (seenDark) { gap++; }
        }
        scanned++;
        if (bad) gapCols++;
    }

    // ② 房子一带的暖光（门 + 窗）：分上/下两段统计，应各有暖色块
    let doorWarm = 0, winWarm = 0;
    if (st.house) {
        const hx = Math.round(st.house.x * W), base = st.houseDrawY || 0;
        const hh = st.house.h * H;
        for (let y = Math.round(base - hh); y < Math.round(base); y += 1) {
            for (let x = hx - 40; x < hx + 40; x += 1) {
                if (x < 0 || x >= W) continue;
                const p = lumAt(x, y);
                if (p.r > 60 && p.r - p.b > 25) {
                    if (y < base - hh * 0.55) winWarm++; else doorWarm++;
                }
            }
        }
    }

    // ③ 塔顶：塔中心列上，最暗像素能到多高
    const tx = Math.round(st.towerX * W);
    let towerTopY = H;
    for (let y = Math.round(H * 0.70); y < Math.round(H * 0.95); y += 1) {
        let darkRun = 0;
        for (let dy = 0; dy < 26; dy++) {
            const p = lumAt(tx, y + dy);
            if (p.a > 150 && p.l < 10) darkRun++; else break;
        }
        if (darkRun >= 20) { towerTopY = y; break; }
    }

    return { houseBaseY: st.houseBaseY, houseDrawY: st.houseDrawY, house: st.house,
             trees: st.trees, smokes: st.smokes, towerX: st.towerX,
             gapCols: gapCols, scannedCols: scanned,
             doorWarm: doorWarm, winWarm: winWarm,
             towerTopY: towerTopY, towerTopFrac: Math.round(towerTopY / H * 1000) / 1000, H: H };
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
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/horizon_v2.png")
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
