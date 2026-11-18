# -*- coding: utf-8 -*-
"""星夜彩蛋快速回归：配色（无暖黄）、光晕是否真的画出来、无 JS 报错、流星、退出还原。
跑法：先起 `py -3.13 -m http.server 8099 --directory ui`，再跑本脚本。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}
with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:160]))
    page.on("console", lambda m: errs.append("console:" + m.text[:120]) if m.type == "error" else None)
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2500)
    R["进入前配色"] = page.evaluate("() => __airBgState().palette")

    page.click("#brand-star")
    page.wait_for_timeout(2500)
    R["彩蛋态"] = page.evaluate("""() => {
        const s = __airBgState();
        return { egg: s.egg, fade: s.fade, particles: s.particles,
                 palette: s.palette,
                 glowReady: s.sample.filter(p => p.a > 0).length,
                 sampleA: s.sample.map(p => p.a) };
    }""")
    # 等一颗流星
    t, seen = 0, 0
    while t < 14000:
        if page.evaluate("() => __airBgState().meteors") > 0:
            seen += 1
        page.wait_for_timeout(500); t += 500
    R["14秒流星采样命中"] = seen
    # 粒子位移速度（应缓慢）
    a = page.evaluate("() => __airBgState().sample.map(p => [p.x, p.y])")
    page.wait_for_timeout(3000)
    b = page.evaluate("() => __airBgState().sample.map(p => [p.x, p.y])")
    R["3秒位移(px)"] = [round(((y[0]-x[0])**2 + (y[1]-x[1])**2) ** 0.5, 1) for x, y in zip(a, b)]

    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/star_egg_on.png")
    page.click("#brand-star")
    page.wait_for_timeout(2000)
    R["退出后"] = page.evaluate("() => ({egg: __airBgState().egg, theme: document.documentElement.getAttribute('data-theme')})")
    R["报错"] = errs[:6]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
