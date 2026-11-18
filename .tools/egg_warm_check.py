# -*- coding: utf-8 -*-
"""验证背景调色板已无暖黄：浅色常规 / 深色常规 / 彩蛋态三种状态都不出现偏黄的点。"""
import json
from PIL import Image
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}


def warm_pixels(path, thr_rb=40, thr_gb=25):
    im = Image.open(path).convert("RGB")
    W, H = im.size
    px = im.load()
    n = 0
    for y in range(0, H, 2):
        for x in range(0, W, 2):
            r, g, b = px[x, y]
            if r - b > thr_rb and g - b > thr_gb:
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
    R["浅色常规_调色板"] = page.evaluate("() => __airBgState().palette")
    page.screenshot(path=OUT + "warm_light.png")
    R["浅色常规_全屏暖色像素"] = warm_pixels(OUT + "warm_light.png")

    page.click("#theme-toggle-btn")
    page.wait_for_timeout(2500)
    R["深色常规_主题"] = page.evaluate("() => document.documentElement.getAttribute('data-theme')")
    page.screenshot(path=OUT + "warm_dark.png")
    R["深色常规_全屏暖色像素"] = warm_pixels(OUT + "warm_dark.png")

    page.click("#brand-star")
    page.wait_for_timeout(2200)
    R["彩蛋态_调色板"] = page.evaluate("() => __airBgState().palette")
    page.screenshot(path=OUT + "warm_egg.png")
    R["彩蛋态_全屏暖色像素"] = warm_pixels(OUT + "warm_egg.png")
    page.click("#brand-star")
    page.wait_for_timeout(2200)
    R["退出后_调色板"] = page.evaluate("() => __airBgState().palette")
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
