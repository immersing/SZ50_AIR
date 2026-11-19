# -*- coding: utf-8 -*-
"""验收：① 彩蛋态月亮是否已挪到画面上方偏中（实测中心点 vs 设定 36%/23%）
② 地平线是否已恢复原样（只有天际暖光 + 山脊，没有远山/灯火/树）③ 帧率与报错"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}

PROBE = """() => {
    const mark = document.querySelector('.brand-mark');
    const r = mark.getBoundingClientRect();
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    return {
        pos: [Math.round(cx), Math.round(cy)],
        size: [Math.round(r.width), Math.round(r.height)],
        expect: [Math.round(window.innerWidth * 0.36), Math.round(window.innerHeight * 0.23)],
        vw: window.innerWidth, vh: window.innerHeight,
        position: getComputedStyle(mark).position,
        markT: getComputedStyle(mark).transform,
        state: (() => { const s = __airBgState(); return {
            ridgePts: s.ridgePts, farRidge: s.farRidgePts, lights: s.villageLights, trees: s.trees,
            band: s.band, particles: s.particles }; })()
    };
}"""


def rows(page):
    return page.evaluate("""() => {
        const cv = document.getElementById('air-bg');
        const g = cv.getContext('2d');
        const W = cv.width, H = cv.height;
        const out = [];
        for (let f = 0.80; f <= 1.0; f += 0.03) {
            const y = Math.min(H - 1, Math.round(H * f));
            let r = 0, gg = 0, b = 0, a = 0, n = 0;
            for (let x = 0; x < W; x += 16) { const d = g.getImageData(x, y, 1, 1).data; r += d[0]; gg += d[1]; b += d[2]; a += d[3]; n++; }
            out.push({ f: Math.round(f * 100) / 100, lum: Math.round((r/n)*0.299 + (gg/n)*0.587 + (b/n)*0.114) });
        }
        return out;
    }""")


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
    R["进彩蛋前_位置"] = page.evaluate("() => { const r = document.querySelector('.brand-mark').getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top)]; }")

    page.click("#brand-star")
    page.wait_for_timeout(3400)
    d = page.evaluate(PROBE)
    R["彩蛋态"] = {k: d[k] for k in ("pos", "size", "expect", "vw", "vh", "position")}
    R["彩蛋态_布景状态"] = d["state"]
    R["彩蛋态_地平线逐行亮度"] = rows(page)
    page.screenshot(path=OUT + "moon_pos_egg.png")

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
