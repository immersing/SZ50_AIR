# -*- coding: utf-8 -*-
"""验收：① 电线杆/电线已画出 ② 灯位（灯灭时）是黑球而非夜空色 ③ 流星绘制顺序在地平线前"""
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
        const s = __airBgState();
        // 统计山脊线以上 8% 屏高这一带里的「纯黑剪影」像素（电线杆/电线/树/塔都是纯黑）
        let dark = 0;
        for (let y = Math.round(H*0.70); y < Math.round(H*0.82); y++) {
            for (let x = 0; x < W; x += 2) {
                const d2 = g.getImageData(x, y, 1, 1).data;
                if (d2[0] < 8 && d2[1] < 8 && d2[2] < 12) dark++;
            }
        }
        return { dark: dark, box: s.towerHitBox };
    }""")
    R["山脊线上下 8% 带的黑剪影像素数"] = d["dark"]
    # 画面右侧 + 中部的电线杆应当都能看到（多取几个 x 采样黑像素高度）
    prof = page.evaluate("""() => {
        const cv = document.getElementById('air-bg'); const g = cv.getContext('2d');
        const W = cv.width, H = cv.height; const out = [];
        for (let fx = 0.05; fx < 0.98; fx += 0.05) {
            let top = null;
            for (let y = Math.round(H*0.60); y < Math.round(H*0.95); y++) {
                const d2 = g.getImageData(Math.round(W*fx), y, 1, 1).data;
                if (d2[0] < 8 && d2[1] < 8 && d2[2] < 12) { top = Math.round(y/H*1000)/1000; break; }
            }
            out.push(top);
        }
        return out;
    }""")
    R["各 x 位置最高的黑剪影(占屏高)"] = prof
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
