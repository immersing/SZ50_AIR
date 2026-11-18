# -*- coding: utf-8 -*-
"""定位「暗-亮-暗」断层都在哪里：打印断层列的 x、断层所在的 y 区间与附近亮度，
用来区分「真的悬空」和「炊烟/抗锯齿造成的误判」。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
PROBE = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const st = __airBgState();
    const info = (x, y) => {
        const d = g.getImageData(x, y, 1, 1).data;
        return { l: Math.round((d[0]*0.299 + d[1]*0.587 + d[2]*0.114) * (d[3]/255)), a: d[3], r: d[0], b: d[2] };
    };
    const found = [];
    for (let x = 2; x < W; x += 4) {
        let seenDark = false, gap = 0, gapStart = 0, bad = false;
        for (let y = H - 3; y > Math.round(H * 0.74); y -= 1) {
            const p = info(x, y);
            const dark = p.a > 150 && p.l < 10;
            if (dark) {
                if (seenDark && gap >= 3) { bad = true; found.push({ x: x, y0: gapStart, y1: y + 1, gap: gap }); break; }
                seenDark = true; gap = 0;
            } else if (seenDark) { if (gap === 0) gapStart = y; gap++; }
        }
    }
    // 抽 6 个断层样本，看断层处像素长什么样
    const samples = found.slice(0, 6).map(f => {
        const mid = Math.round((f.y0 + f.y1) / 2);
        return { x: f.x, y0: f.y0, y1: f.y1, at: info(f.x, mid), above: info(f.x, f.y1 - 2), below: info(f.x, f.y0 + 2) };
    });
    return { count: found.length, scanned: Math.ceil((W - 2) / 4), samples: samples,
             houseX: st.house ? Math.round(st.house.x * W) : null, towerX: Math.round(st.towerX * W) };
}"""

with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star")
    page.wait_for_timeout(3600)
    R = page.evaluate(PROBE)
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
