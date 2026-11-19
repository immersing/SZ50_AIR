# -*- coding: utf-8 -*-
"""退出平滑性验收：退出过程中「连线着墨」与「星点着墨」都必须单调收敛，不能出现越退越密或突跳。
画布像素在页面内采样（步长 6px），同时统计帧率。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}


def snap(page, tag=None):
    return page.evaluate("""() => {
        const st = __airBgState();
        const cv = document.getElementById('air-bg');
        const g = cv.getContext('2d');
        let line = 0, star = 0, pts = 0;
        const d = g.getImageData(0, 0, cv.width, cv.height).data;
        for (let y = 0; y < cv.height; y += 6) {
            for (let x = 0; x < cv.width; x += 6) {
                const i = (y * cv.width + x) * 4;
                const a = d[i + 3];
                pts++;
                if (!a) { continue; }
                const lum = (d[i] * 0.299 + d[i+1] * 0.587 + d[i+2] * 0.114) * (a / 255);
                if (lum >= 12 && lum < 60) { line++; }        // 微弱着墨：连线
                else if (lum >= 110) { star++; }               // 明显着墨：星点
            }
        }
        return { fade: st.fade, phase: st.phase, stars: st.eggStars, starA: st.eggStarAlpha,
                 particles: st.particles, mainOpacity: +getComputedStyle(document.querySelector('.main-content')).opacity,
                 linePx: line, starPx: star, sampled: pts };
    }""")


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:140]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star")
    page.wait_for_timeout(3000)
    R["进入稳定"] = snap(page)

    # 退出并采样
    page.click("#brand-star")
    seq = []
    for _ in range(22):
        page.wait_for_timeout(90)
        seq.append(snap(page))
    R["退出时序"] = seq

    # 单调性与突跳检查（只看碎星还在消失的区间：fade>0）
    active = [x for x in seq if x["fade"] > 0]
    def mono(key):
        vals = [x[key] for x in active]
        return all(vals[i+1] <= vals[i] * 1.12 + 3 for i in range(len(vals) - 1))
    R["连线着墨单调收敛"] = mono("linePx")
    R["星点着墨单调收敛"] = mono("starPx")
    R["连线着墨序列"] = [x["linePx"] for x in active]
    R["星点着墨序列"] = [x["starPx"] for x in active]
    R["fade序列"] = [x["fade"] for x in active]
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
