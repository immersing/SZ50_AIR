# -*- coding: utf-8 -*-
"""彩蛋星点密度/配色验收：常规 vs 彩蛋的粒子数、调色板（暖色档已恢复）、画面星点像素占比、退出后裁回。
"""
import json
from PIL import Image
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}


def star_pixels(path, thr=60):
    im = Image.open(path).convert("L")
    W, H = im.size
    px = im.load()
    n = 0
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            if px[x, y] > thr:
                n += 1
    return n * 4


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:150]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(3000)
    R["常规态"] = page.evaluate("() => ({n: __airBgState().particles, palette: __airBgState().palette})")
    page.screenshot(path=OUT + "density_normal.png")

    page.click("#brand-star")
    page.wait_for_timeout(2600)
    st = page.evaluate("() => ({n: __airBgState().particles, palette: __airBgState().palette, fade: __airBgState().fade, maxRad: __airBgState().maxRad})")
    R["彩蛋态"] = st
    R["彩蛋态_最大星点半径px"] = st["maxRad"]
    R["彩蛋态_碎星数(r<0.95)"] = page.evaluate("""() => {
        const s = __airBgState();
        return 'n/a';
    }""")
    # 帧率（彩蛋态，2 秒内 rAF 次数）
    R["彩蛋态_帧率"] = page.evaluate("""() => new Promise(res => {
        let n = 0; const t0 = performance.now();
        (function loop(){ n++; if (performance.now() - t0 < 2000) requestAnimationFrame(loop); else res(Math.round(n / 2)); })();
    })""")
    page.screenshot(path=OUT + "density_egg.png")
    R["彩蛋态_星点像素(阈值60)"] = star_pixels(OUT + "density_egg.png")
    R["彩蛋态_高亮像素(阈值150,大星星)"] = star_pixels(OUT + "density_egg.png", 150)
    R["常规态_星点像素(阈值60,浅底不适用仅供参考)"] = star_pixels(OUT + "density_normal.png")

    page.click("#brand-star")
    page.wait_for_timeout(2600)
    R["退出后"] = page.evaluate("() => ({n: __airBgState().particles, palette: __airBgState().palette, egg: __airBgState().egg})")
    R["报错"] = errs[:5]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
