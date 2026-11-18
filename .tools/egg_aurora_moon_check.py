# -*- coding: utf-8 -*-
"""极光带 + 月亮图标验收：
① 极光是否画出来（上部区域应偏青绿：G 明显高于 R）② 图标是否为月亮
③ 彩蛋态月亮是否已去掉蓝底与光晕、是否仍填黄发光 ④ 退出后极光褪去。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}


def probe(page):
    return page.evaluate("""() => {
        const cv = document.getElementById('air-bg');
        const g = cv.getContext('2d');
        const W = cv.width, H = cv.height;
        const rows = [0.06, 0.12, 0.20, 0.28, 0.38, 0.55].map(f => {
            const y = Math.min(H - 1, Math.round(H * f));
            let r = 0, gg = 0, b = 0, a = 0, n = 0;
            for (let x = 0; x < W; x += 24) { const d = g.getImageData(x, y, 1, 1).data; r += d[0]; gg += d[1]; b += d[2]; a += d[3]; n++; }
            return { f: f, r: Math.round(r/n), g: Math.round(gg/n), b: Math.round(b/n), a: Math.round(a/n) };
        });
        const mark = document.querySelector('.brand-mark');
        const icon = document.querySelector('.brand-mark .icon');
        const cs = getComputedStyle(mark), ci = getComputedStyle(icon);
        const st = __airBgState();
        return { rows: rows, auroras: st.auroras, layers: st.auroraLayers,
                 use: document.querySelector('.brand-mark use').getAttribute('href'),
                 markBg: cs.backgroundColor, markShadow: cs.boxShadow,
                 markTransform: cs.transform,
                 iconFill: ci.fill, iconGlow: ci.filter.indexOf('drop-shadow') >= 0 };
    }""")


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:160]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)

    R["进入前_月亮"] = {k: v for k, v in probe(page).items() if k in ("use", "markBg", "markShadow", "iconFill", "iconGlow")}
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1300)
    p2 = probe(page)
    R["点亮态_月亮"] = {k: p2[k] for k in ("use", "markBg", "markShadow", "iconFill", "iconGlow")}

    page.click("#brand-star")
    page.wait_for_timeout(3400)
    p3 = probe(page)
    R["彩蛋态_月亮"] = {k: p3[k] for k in ("use", "markBg", "markShadow", "markTransform", "iconFill", "iconGlow")}
    R["彩蛋态_极光层数"] = p3["auroras"]
    R["彩蛋态_极光参数"] = p3["layers"]
    R["彩蛋态_逐行像素"] = p3["rows"]
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/aurora_egg.png")

    page.click("#brand-star")
    page.wait_for_timeout(3200)
    p4 = probe(page)
    R["退出后_逐行像素"] = p4["rows"]
    R["退出后_月亮"] = {k: p4[k] for k in ("markBg", "iconFill")}
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
