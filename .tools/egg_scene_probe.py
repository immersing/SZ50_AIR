# -*- coding: utf-8 -*-
"""B 档布景精测：直接读 canvas 像素 —— ① 山脊剪影是否就位（底部应是很暗且不透明）
② 地平线暖光是否在山脊上方（天空侧应 R>B）③ 银河带中心线是否比带外更亮 ④ 退出后全部消失。"""
import json, math
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}


def probe(page):
    return page.evaluate("""() => {
        const cv = document.getElementById('air-bg');
        const g = cv.getContext('2d');
        const W = cv.width, H = cv.height;
        const rows = [0.5, 0.7, 0.80, 0.86, 0.90, 0.95, 0.99].map(f => {
            const y = Math.min(H - 1, Math.round(H * f));
            let r = 0, gg = 0, b = 0, a = 0, n = 0;
            for (let x = 0; x < W; x += 24) {
                const d = g.getImageData(x, y, 1, 1).data;
                r += d[0]; gg += d[1]; b += d[2]; a += d[3]; n++;
            }
            return { f: f, r: Math.round(r/n), g: Math.round(gg/n), b: Math.round(b/n), a: Math.round(a/n) };
        });
        // 银河带内外亮度（沿带中心线 vs 偏离 1.6σ 处）
        const st = __airBgState();
        let bandIn = 0, bandOut = 0, nIn = 0, nOut = 0;
        if (st.band) {
            const bd = st.band, sig = bd.w * Math.max(W, H) / 3;
            const ux = Math.cos(bd.ang), uy = Math.sin(bd.ang);
            const nx = Math.cos(bd.ang + Math.PI/2), ny = Math.sin(bd.ang + Math.PI/2);
            const L = Math.sqrt(W*W + H*H) * 0.6;
            for (let k = -12; k <= 12; k++) {
                const t = k / 12;
                for (const off of [0.15, -0.15, 1.7, -1.7]) {
                    const x = Math.round(bd.cx*W + ux*t*L + nx*off*sig);
                    const y = Math.round(bd.cy*H + uy*t*L + ny*off*sig);
                    if (x < 0 || y < 0 || x >= W || y >= H) continue;
                    const d = g.getImageData(x, y, 1, 1).data;
                    const lum = (d[0]*0.299 + d[1]*0.587 + d[2]*0.114) * (d[3]/255);
                    if (Math.abs(off) < 0.5) { bandIn += lum; nIn++; } else { bandOut += lum; nOut++; }
                }
            }
        }
        return { rows: rows, nebulas: st.nebulas, band: st.band,
                 bandIn: nIn ? Math.round(bandIn/nIn*10)/10 : null,
                 bandOut: nOut ? Math.round(bandOut/nOut*10)/10 : null,
                 groundDrawn: !!window.__groundDrawnAt };
    }""")


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:160]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star")
    page.wait_for_timeout(3400)

    st = probe(page)
    R["彩蛋态"] = st
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/scene_egg2.png")

    page.click("#brand-star")
    page.wait_for_timeout(3200)
    R["退出后"] = probe(page)
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/scene_after2.png")
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
