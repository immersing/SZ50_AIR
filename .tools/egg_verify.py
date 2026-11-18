# -*- coding: utf-8 -*-
"""星夜彩蛋补充验证：① 真按 ESC 退出全屏是否同时退出彩蛋；② 深色模式进/出是否回到深色；
③ 彩蛋态截图的像素级验证（是否只剩星星 + 背景粒子，没有残留白色面板）。"""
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
        ls: localStorage.getItem('air-theme'),
    })""")


def grid(path, n=4):
    im = Image.open(path).convert("L")
    W, H = im.size
    px = im.load()
    rows = []
    for gy in range(n):
        row = []
        for gx in range(n):
            tot = cnt = 0
            for y in range(gy * H // n, (gy + 1) * H // n, 4):
                for x in range(gx * W // n, (gx + 1) * W // n, 4):
                    tot += px[x, y]
                    cnt += 1
            row.append(round(tot / max(cnt, 1), 1))
        rows.append(row)
    return rows


def bright_bbox(path, thr=170):
    im = Image.open(path).convert("L")
    W, H = im.size
    px = im.load()
    xs, ys, n = [], [], 0
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            if px[x, y] > thr:
                xs.append(x)
                ys.append(y)
                n += 1
    if not n:
        return None
    return {"count": n * 4, "x": [min(xs), max(xs)], "y": [min(ys), max(ys)], "size": (W, H)}


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)

    # ① 进入彩蛋后真按 ESC
    page.click("#brand-star")
    page.wait_for_timeout(1400)
    res["a_entered"] = state(page)
    page.screenshot(path=OUT + "egg_on.png")
    page.keyboard.press("Escape")
    page.wait_for_timeout(1400)
    res["b_after_real_esc"] = state(page)

    # ② 深色模式下进入 / 退出
    page.evaluate("() => {localStorage.setItem('air-theme','dark');"
                  "document.documentElement.setAttribute('data-theme','dark');}")
    page.wait_for_timeout(300)
    page.click("#brand-star")
    page.wait_for_timeout(1200)
    res["c_egg_from_dark"] = state(page)
    page.click("#brand-star")
    page.wait_for_timeout(1200)
    res["d_back_to_dark"] = state(page)

    # ③ 深色下再进一次，截图做像素验证；顺便看「非背景」像素集中在哪
    page.click("#brand-star")
    page.wait_for_timeout(1600)
    page.screenshot(path=OUT + "egg_on_dark.png")
    res["e_egg_dark_grid_luma"] = grid(OUT + "egg_on_dark.png")
    res["e_egg_dark_bright_bbox"] = bright_bbox(OUT + "egg_on_dark.png")
    page.click("#brand-star")
    page.wait_for_timeout(1200)
    res["f_restored"] = state(page)
    page.evaluate("() => localStorage.setItem('air-theme','light')")
    br.close()

print(json.dumps(res, ensure_ascii=False, indent=1))
