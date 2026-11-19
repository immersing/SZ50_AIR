# -*- coding: utf-8 -*-
"""银河带（纯柔光版）+ 月亮倾斜/尺寸 验收：
① 带内亮度应明显高于带外（柔光显形）
② 带内与带外的**星点密度应基本一致**（证明没有再往带里加密星点）
③ 月亮的倾斜角度与彩蛋态放大倍数 ④ 帧率与报错"""
import json, math, re
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}


def probe(page):
    return page.evaluate("""() => {
        const cv = document.getElementById('air-bg');
        const g = cv.getContext('2d');
        const W = cv.width, H = cv.height;
        const st = __airBgState();
        const bd = st.band;
        let inLum = 0, nIn = 0, outLum = 0, nOut = 0;
        let inStar = 0, outStar = 0;
        if (bd) {
            const sig = bd.w * Math.max(W, H) / 3;
            const ux = Math.cos(bd.ang), uy = Math.sin(bd.ang);
            const nx = Math.cos(bd.ang + Math.PI / 2), ny = Math.sin(bd.ang + Math.PI / 2);
            const L = Math.sqrt(W * W + H * H) * 0.7;
            for (let k = -20; k <= 20; k++) {
                const t = k / 20;
                for (let off = -1.6; off <= 1.6; off += 0.4) {
                    const x = Math.round(bd.cx * W + ux * t * L + nx * off * sig);
                    const y = Math.round(bd.cy * H + uy * t * L + ny * off * sig);
                    if (x < 1 || y < 1 || x >= W - 1 || y >= H - 1) continue;
                    const d = g.getImageData(x, y, 1, 1).data;
                    const lum = (d[0] * 0.299 + d[1] * 0.587 + d[2] * 0.114) * (d[3] / 255);
                    const isStar = lum > 55;
                    if (Math.abs(off) < 0.5) { inLum += lum; nIn++; if (isStar) inStar++; }
                    else { outLum += lum; nOut++; if (isStar) outStar++; }
                }
            }
        }
        const icon = document.querySelector('.brand-mark .icon');
        const mark = document.querySelector('.brand-mark');
        return { fade: st.fade, egg: st.egg, particles: st.particles, band: bd,
                 bandIn: nIn ? Math.round(inLum / nIn * 10) / 10 : null,
                 bandOut: nOut ? Math.round(outLum / nOut * 10) / 10 : null,
                 starDensityIn: nIn ? Math.round(inStar / nIn * 1000) / 1000 : null,
                 starDensityOut: nOut ? Math.round(outStar / nOut * 1000) / 1000 : null,
                 iconT: getComputedStyle(icon).transform, markT: getComputedStyle(mark).transform };
    }""")


def mat(t):
    m = re.match(r"matrix\(([-\d.e]+), ([-\d.e]+), ([-\d.e]+), ([-\d.e]+)", t or "")
    if not m: return {"raw": (t or "")[:30]}
    a, b = float(m.group(1)), float(m.group(2))
    return {"deg": round(math.degrees(math.atan2(b, a)), 1), "scale": round(math.hypot(a, b), 3)}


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
    page.wait_for_timeout(1300)

    p1 = probe(page)
    R["普通态_月亮角度"] = mat(p1["iconT"])
    R["普通态_容器缩放"] = mat(p1["markT"])

    page.click("#brand-star")
    page.wait_for_timeout(3400)
    p2 = probe(page)
    R["彩蛋态"] = {k: p2[k] for k in ("fade", "egg", "particles", "band", "bandIn", "bandOut",
                                       "starDensityIn", "starDensityOut")}
    R["彩蛋态_月亮角度"] = mat(p2["iconT"])
    R["彩蛋态_容器缩放"] = mat(p2["markT"])

    page.evaluate("""() => { window.__fpsOn = true; window.__fpsLog = [];
        let c = 0, t0 = performance.now();
        (function l(){ if(!window.__fpsOn) return; c++;
            const n = performance.now();
            if (n - t0 >= 400) { window.__fpsLog.push(Math.round(c*1000/(n-t0))); c = 0; t0 = n; }
            requestAnimationFrame(l); })(); }""")
    page.wait_for_timeout(2400)
    R["彩蛋态_帧率"] = page.evaluate("() => window.__fpsLog.slice()")
    R["报错"] = errs[:3]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
