# -*- coding: utf-8 -*-
"""验证「消失也要有渐变」：退回时连续采样背景色，应看到逐渐褪去的中间态（不是一步消失）。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}


def hold(page, x, y, ms=660):
    page.mouse.move(x, y)
    page.mouse.down()
    page.wait_for_timeout(ms)
    page.mouse.up()


def bg(page):
    return page.evaluate("""() => {
        const cv = document.getElementById('air-bg');
        const d = cv.getContext('2d').getImageData(Math.round(cv.width*0.50), Math.round(cv.height*0.20), 1, 1).data;
        return [d[0], d[1], d[2]];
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
    page.wait_for_timeout(3600)

    stars = page.evaluate("() => __airBgState().slotStars")
    s0 = stars[0]
    hold(page, s0["x"], s0["y"], 660)
    page.wait_for_timeout(1500)
    R["变色稳定"] = {"huePick": page.evaluate("() => __airBgState().huePick"), "bg": bg(page)}

    # 触发退回（再长按同色星）→ 立刻连续采样
    hold(page, s0["x"], s0["y"], 660)
    seq = []
    for _ in range(18):
        page.wait_for_timeout(95)
        seq.append(bg(page))
    R["退回渐隐采样"] = seq
    R["不同色值个数"] = len(set(tuple(c) for c in seq))
    page.wait_for_timeout(1200)
    R["最终"] = {"huePick": page.evaluate("() => __airBgState().huePick"), "bg": bg(page)}

    # 也测一次「5 秒自动还原」的渐隐
    stars2 = page.evaluate("() => __airBgState().slotStars")
    if stars2 and stars2[2]:
        hold(page, stars2[2]["x"], stars2[2]["y"], 660)
        page.wait_for_timeout(3000)
        R["自动还原前"] = bg(page)
        seq2 = []
        for _ in range(16):
            page.wait_for_timeout(120)
            seq2.append(bg(page))
        R["自动还原渐隐"] = seq2
        R["自动还原_不同色值个数"] = len(set(tuple(c) for c in seq2))

    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
