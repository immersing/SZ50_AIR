# -*- coding: utf-8 -*-
"""地平线层次验收：远山（较亮的暗层）/ 近山（最暗）/ 树丛剪影 / 零星灯火（暖色亮点）是否都在位。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}

PROBE = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const rows = [];
    for (let f = 0.78; f <= 1.0; f += 0.02) {
        const y = Math.min(H - 1, Math.round(H * f));
        let r = 0, gg = 0, b = 0, a = 0, n = 0;
        for (let x = 0; x < W; x += 16) {
            const d = g.getImageData(x, y, 1, 1).data;
            r += d[0]; gg += d[1]; b += d[2]; a += d[3]; n++;
        }
        rows.push({ f: Math.round(f * 100) / 100, r: Math.round(r/n), g: Math.round(gg/n), b: Math.round(b/n), a: Math.round(a/n) });
    }
    // 灯火：地平线一带的暖色亮点（R 明显高于 B 且足够亮）
    let lamps = 0;
    for (let y = Math.round(H * 0.82); y < Math.round(H * 0.97); y += 2) {
        for (let x = 0; x < W; x += 2) {
            const d = g.getImageData(x, y, 1, 1).data;
            if (d[3] > 120 && d[0] > 110 && d[0] - d[2] > 45) { lamps++; }
        }
    }
    const st = __airBgState();
    const icon = document.querySelector('.brand-mark .icon');
    const mark = document.querySelector('.brand-mark');
    return { rows: rows, lampPixels: lamps, band: st.band, farRidgePts: st.farRidgePts,
             trees: st.trees, villageLights: st.villageLights, ridgePts: st.ridgePts,
             iconT: getComputedStyle(icon).transform, markT: getComputedStyle(mark).transform };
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
    page.wait_for_timeout(3400)
    d = page.evaluate(PROBE)
    R = {k: d[k] for k in ("band", "farRidgePts", "trees", "villageLights", "ridgePts", "lampPixels")}
    R["逐行像素"] = d["rows"]
    R["月亮"] = {"icon": d["iconT"], "mark": d["markT"]}
    page.screenshot(path=OUT + "ground_egg.png")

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
