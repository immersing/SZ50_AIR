# -*- coding: utf-8 -*-
"""全屏扫描：银河带内 / 带外的「星点密度」应当基本一致 —— 证明没有再往带里加密星点。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"

SCAN = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const bd = __airBgState().band;
    if (!bd) return { err: 'no band' };
    const d = g.getImageData(0, 0, W, H).data;
    const sig = bd.w * Math.max(W, H) / 3;
    const ux = Math.cos(bd.ang), uy = Math.sin(bd.ang);
    const nx = Math.cos(bd.ang + Math.PI / 2), ny = Math.sin(bd.ang + Math.PI / 2);
    let inN = 0, inS = 0, outN = 0, outS = 0;
    for (let y = 0; y < H; y += 3) {
        for (let x = 0; x < W; x += 3) {
            const i = (y * W + x) * 4;
            const a = d[i + 3];
            if (!a) { continue; }
            const lum = (d[i] * 0.299 + d[i+1] * 0.587 + d[i+2] * 0.114) * (a / 255);
            const dx = x - bd.cx * W, dy = y - bd.cy * H;
            const dd = Math.abs(dx * nx + dy * ny);
            const isStar = lum > 55;
            if (dd < sig) { inN++; if (isStar) { inS++; } }
            else { outN++; if (isStar) { outS++; } }
        }
    }
    const dIn = inS / Math.max(1, inN), dOut = outS / Math.max(1, outN);
    return { inS: inS, inN: inN, outS: outS, outN: outN,
             densityIn: Math.round(dIn * 10000) / 10000, densityOut: Math.round(dOut * 10000) / 10000,
             ratio: dOut > 0 ? Math.round(dIn / dOut * 100) / 100 : null };
}"""

R = {}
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
    page.wait_for_timeout(3400)
    R["第一次"] = page.evaluate(SCAN)
    page.click("#brand-star")
    page.wait_for_timeout(3000)
    page.click("#brand-star")          # 再进一次（银河带随机换方向）复核
    page.wait_for_timeout(3400)
    R["第二次"] = page.evaluate(SCAN)
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
