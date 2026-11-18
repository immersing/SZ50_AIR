# -*- coding: utf-8 -*-
"""退出/进入平滑性（用内部指标，不受夜色干扰）：
连线总着墨量 lineInk、碎星 alpha、碎星数、控件 opacity、帧率 —— 全程不得出现大跳变。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}


def snap(page):
    return page.evaluate("""() => {
        const st = __airBgState();
        return { fade: st.fade, phase: st.phase, stars: st.eggStars, starA: st.eggStarAlpha,
                 lines: st.lines, ink: st.lineInk, particles: st.particles,
                 mainOpacity: +getComputedStyle(document.querySelector('.main-content')).opacity };
    }""")


def jump(vals):
    """相邻采样的最大相对跳变（排除 0→非0 的起步）"""
    m = 0
    for i in range(len(vals) - 1):
        a, b = vals[i], vals[i + 1]
        if a > 1 and b < a:
            m = max(m, (a - b) / a)
        elif b > 1 and a > 1:
            m = max(m, abs(b - a) / max(a, b))
    return round(m * 100, 1)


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

    # 进入时序（含帧率）
    page.click("#brand-star")
    tin = []
    for _ in range(14):
        page.wait_for_timeout(110)
        tin.append(snap(page))
    R["进入时序"] = tin
    R["进入_连线着墨最大跳变%"] = jump([x["ink"] for x in tin])
    page.wait_for_timeout(1500)

    # 退出时序
    page.click("#brand-star")
    tout = []
    for _ in range(20):
        page.wait_for_timeout(110)
        tout.append(snap(page))
    R["退出时序"] = tout
    R["退出_连线着墨最大跳变%"] = jump([x["ink"] for x in tout])
    R["退出_碎星alpha最大跳变%"] = jump([x["starA"] for x in tout])

    # 帧率（退出之后回到常规）
    R["常规态帧率"] = page.evaluate("""() => new Promise(res => {
        let n = 0; const t0 = performance.now();
        (function loop(){ n++; if (performance.now() - t0 < 1500) requestAnimationFrame(loop); else res(Math.round(n / 1.5)); })();
    })""")
    # 再进一次测彩蛋态帧率
    page.click("#brand-star")
    page.wait_for_timeout(2500)
    R["彩蛋态帧率"] = page.evaluate("""() => new Promise(res => {
        let n = 0; const t0 = performance.now();
        (function loop(){ n++; if (performance.now() - t0 < 1500) requestAnimationFrame(loop); else res(Math.round(n / 1.5)); })();
    })""")
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
