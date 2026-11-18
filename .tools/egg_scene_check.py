# -*- coding: utf-8 -*-
"""B 档布景验收：银河带是否显形、地平线暖光与剪影是否就位、星云雾是否出现、退出后是否全部褪去。"""
import json, math
from PIL import Image
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}


def region_stats(path, y0f, y1f):
    im = Image.open(path).convert("RGB")
    W, H = im.size
    px = im.load()
    rs = gs = bs = n = 0
    dark = 0
    for y in range(int(H * y0f), int(H * y1f), 2):
        for x in range(0, W, 2):
            r, g, b = px[x, y]
            rs += r; gs += g; bs += b; n += 1
            if (r + g + b) / 3 < 10: dark += 1
    return {"avgR": round(rs/n, 1), "avgG": round(gs/n, 1), "avgB": round(bs/n, 1),
            "warm": round((rs - bs) / n, 2), "darkPx": dark}


def band_density(path, band, sig_ratio=1.0):
    """统计「带内 / 带外」的星点像素密度比（星点=亮度>55 且周围暗）"""
    im = Image.open(path).convert("L")
    W, H = im.size
    px = im.load()
    sig = band["w"] * max(W, H) / 3 * sig_ratio
    ux, uy = math.cos(band["ang"]), math.sin(band["ang"])
    nx, ny = math.cos(band["ang"] + math.pi/2), math.sin(band["ang"] + math.pi/2)
    inside = outside = 0
    n_in = n_out = 0
    for y in range(2, H - 2, 2):
        for x in range(2, W - 2, 2):
            if px[x, y] < 60: continue
            if px[x-1, y] < px[x, y] - 12 or px[x, y] > 60:
                dx = x - band["cx"] * W; dy = y - band["cy"] * H
                d = abs(dx * nx + dy * ny)
                if d < sig: inside += 1
                else: outside += 1
            if abs(x - band["cx"] * W) < 8: pass
    # 面积归一
    return inside, outside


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
    page.wait_for_timeout(3200)

    R["布景状态"] = page.evaluate("""() => { const st = __airBgState();
        return { nebulas: st.nebulas, band: st.band, ridgePts: st.ridgePts, towerX: st.towerX,
                 particles: st.particles, eggStars: st.eggStars, fade: st.fade }; }""")
    page.screenshot(path=OUT + "scene_egg.png")
    R["彩蛋态_底部12%区域"] = region_stats(OUT + "scene_egg.png", 0.88, 1.0)
    R["彩蛋态_中部区域"] = region_stats(OUT + "scene_egg.png", 0.30, 0.42)
    if R["布景状态"]["band"]:
        inside, outside = band_density(OUT + "scene_egg.png", R["布景状态"]["band"])
        R["银河带内星点像素"] = inside
        R["银河带外星点像素"] = outside

    page.click("#brand-star")
    page.wait_for_timeout(3000)
    page.screenshot(path=OUT + "scene_after.png")
    R["退出后_底部12%区域"] = region_stats(OUT + "scene_after.png", 0.88, 1.0)
    R["退出后_布景状态"] = page.evaluate("() => { const st = __airBgState(); return { egg: st.egg, particles: st.particles, nebulas: st.nebulas }; }")
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
