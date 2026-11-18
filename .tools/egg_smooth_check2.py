# -*- coding: utf-8 -*-
"""补充：① 彩蛋态粒子半径/颜色一动不动（排除常规模式吞噬分裂的干扰，只比彩蛋期内的两帧）；
② 碎星淡出曲线；③ 导航事件只发生在点击星星之前。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}
navs = []


def snap(page):
    return page.evaluate("""() => {
        const st = __airBgState();
        return { fade: st.fade, phase: st.phase, stars: st.eggStars, starA: st.eggStarAlpha,
                 particles: st.particles, mainOpacity: +getComputedStyle(document.querySelector('.main-content')).opacity,
                 sample: st.sample };
    }""")


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:140]))
    page.on("framenavigated", lambda f: navs.append(f.url) if f == page.main_frame else None)
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)

    navs.clear()                     # 从这里开始数导航（点击星星之后）
    page.click("#brand-star")
    page.wait_for_timeout(300)
    a = snap(page)                   # 彩蛋期第一帧
    page.wait_for_timeout(3000)
    b = snap(page)                   # 彩蛋期 3 秒后
    R["彩蛋期内_半径一致"] = all(abs(x["r"] - y["r"]) < 1e-9 for x, y in zip(a["sample"], b["sample"]))
    R["彩蛋期内_颜色一致"] = all(x["color"] == y["color"] for x, y in zip(a["sample"], b["sample"]))
    R["彩蛋期内_位移(3秒)"] = [round(((y["x"]-x["x"])**2 + (y["y"]-x["y"])**2) ** 0.5, 1) for x, y in zip(a["sample"], b["sample"])]

    # 碎星淡出曲线
    page.click("#brand-star")
    curve = []
    for _ in range(12):
        page.wait_for_timeout(180)
        s2 = snap(page)
        curve.append({k: s2[k] for k in ("fade", "phase", "stars", "starA", "mainOpacity")})
    R["退出_碎星淡出与控件时机"] = curve
    page.wait_for_timeout(1200)
    R["结束后"] = {k: v for k, v in snap(page).items() if k != "sample"}
    R["点击星星之后的导航事件"] = navs
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
