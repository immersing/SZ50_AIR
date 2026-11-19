# -*- coding: utf-8 -*-
"""跟随鼠标的完整对照：常规态（应聚集）/ 彩蛋态（应不聚集）/ 退出后（应恢复聚集）。
判据：持续在中心搅拌鼠标时，「全部粒子到鼠标的平均距离」在常规态应持续下降、彩蛋态基本不变。
"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}


def snap(page):
    return page.evaluate("() => ({near: __airBgState().mouseNear, dist: __airBgState().mouseDist, egg: __airBgState().egg})")


def stir(page, cx, cy, seconds):
    import time
    t0 = time.time()
    i = 0
    while time.time() - t0 < seconds:
        page.mouse.move(cx + ((i % 5) - 2) * 14, cy + ((i % 4) - 2) * 12)
        page.wait_for_timeout(200)
        i += 1


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)

    stir(page, 720, 450, 2)
    R["常规态_搅拌2秒后"] = snap(page)
    stir(page, 720, 450, 25)
    R["常规态_搅拌27秒后"] = snap(page)

    page.click("#brand-star")
    page.wait_for_timeout(1500)
    stir(page, 720, 450, 2)
    R["彩蛋态_搅拌2秒后"] = snap(page)
    stir(page, 720, 450, 25)
    R["彩蛋态_搅拌27秒后"] = snap(page)

    page.click("#brand-star")
    page.wait_for_timeout(2500)
    stir(page, 720, 450, 2)
    R["退出后_搅拌2秒后"] = snap(page)
    stir(page, 720, 450, 25)
    R["退出后_搅拌27秒后"] = snap(page)
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
