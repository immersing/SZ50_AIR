# -*- coding: utf-8 -*-
"""星夜彩蛋最终验证：
① 浅色起始进入 → 截图 + 像素分析（是否只剩星星与背景粒子，没有残留白色面板）
② 模拟浏览器 ESC 的后果（页外直接 exitFullscreen，触发真实 fullscreenchange）→ 是否自动退出彩蛋
③ 深色起始进入 → 退出 → 是否仍为深色、localStorage 是否没被改
"""
import json
from PIL import Image
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
res = {}


def state(page):
    return page.evaluate("""() => ({
        egg: document.body.classList.contains('air-egg'),
        theme: document.documentElement.getAttribute('data-theme') || '',
        fs: !!(document.fullscreenElement || document.webkitFullscreenElement),
        mainOp: getComputedStyle(document.querySelector('.main-content')).opacity,
        navOp: getComputedStyle(document.querySelector('.sidebar .nav-menu')).opacity,
        starOp: getComputedStyle(document.getElementById('brand-star')).opacity,
        aria: document.getElementById('brand-star').getAttribute('aria-pressed'),
        ls: localStorage.getItem('air-theme'),
        bodyBg: getComputedStyle(document.body).backgroundColor,
        overflow: getComputedStyle(document.body).overflow,
    })""")


def analyse(path):
    im = Image.open(path).convert("L")
    W, H = im.size
    px = im.load()
    hi, mid = [], []
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            v = px[x, y]
            if v > 150:
                hi.append((x, y))
            elif 30 <= v <= 150:
                mid.append((x, y))
    def box(pts):
        if not pts:
            return None
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        return {"n": len(pts) * 4, "x": [min(xs), max(xs)], "y": [min(ys), max(ys)]}
    tot = 0; cnt = 0
    for y in range(0, H, 4):
        for x in range(0, W, 4):
            tot += px[x, y]; cnt += 1
    # 中亮像素的横向分布（看星星点点是否铺满整屏）
    bands = [0, 0, 0, 0]
    for (x, y) in mid:
        bands[min(3, x * 4 // W)] += 1
    return {"size": [W, H], "avg_luma": round(tot / cnt, 1),
            "hi_pixels": box(hi), "mid_pixels": box(mid), "mid_bands_x": bands}


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)

    res["0_initial"] = state(page)
    page.screenshot(path=OUT + "egg_light_before.png")

    page.click("#brand-star")
    page.wait_for_timeout(1800)
    res["1_egg_on"] = state(page)
    page.screenshot(path=OUT + "egg_on.png")
    res["1_pixels"] = analyse(OUT + "egg_on.png")

    # ② 模拟浏览器 ESC：页外直接退出全屏（真实 fullscreenchange，不经过我们的 leave）
    page.evaluate("() => document.exitFullscreen()")
    page.wait_for_timeout(1600)
    res["2_after_browser_esc"] = state(page)
    page.screenshot(path=OUT + "egg_after_esc.png")

    # ③ 深色起始
    page.evaluate("() => {localStorage.setItem('air-theme','dark');"
                  "document.documentElement.setAttribute('data-theme','dark');}")
    page.wait_for_timeout(400)
    page.click("#brand-star")
    page.wait_for_timeout(1500)
    res["3_egg_from_dark"] = state(page)
    page.click("#brand-star")
    page.wait_for_timeout(1500)
    res["4_back_from_dark"] = state(page)
    page.screenshot(path=OUT + "egg_back_dark.png")

    # ④ 进入彩蛋时右侧不该有滚动条、离开后恢复
    page.evaluate("() => document.documentElement.removeAttribute('data-theme')")
    page.wait_for_timeout(200)
    res["5_overflow_off"] = state(page)["overflow"]
    br.close()

print(json.dumps(res, ensure_ascii=False, indent=1))
