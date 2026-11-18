# -*- coding: utf-8 -*-
"""像素对照：鼠标周围是否出现「指针牵引线」——常规态有、彩蛋态应没有。"""
import json
from PIL import Image
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}


def stir(page, cx, cy, rounds=18):
    for i in range(rounds):
        page.mouse.move(cx + ((i % 5) - 2) * 12, cy + ((i % 4) - 2) * 10)
        page.wait_for_timeout(150)


def lines_near_mouse(path, cx=720, cy=450, rad=120, thr=238):
    im = Image.open(path).convert("L")
    px = im.load()
    W, H = im.size
    cnt = 0
    for y in range(max(0, cy - rad), min(H, cy + rad)):
        for x in range(max(0, cx - rad), min(W, cx + rad)):
            if (x - cx) ** 2 + (y - cy) ** 2 <= rad * rad and px[x, y] < thr:
                cnt += 1
    return cnt


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)

    stir(page, 720, 450)
    page.screenshot(path=OUT + "follow_normal.png")
    R["常规态_鼠标120px内线条像素"] = lines_near_mouse(OUT + "follow_normal.png")

    page.click("#brand-star")
    page.wait_for_timeout(1800)
    stir(page, 720, 450)
    page.screenshot(path=OUT + "follow_egg.png")
    im = Image.open(OUT + "follow_egg.png").convert("L")
    px = im.load()
    W, H = im.size
    cnt = 0
    for y in range(330, 570):
        for x in range(600, 840):
            if (x - 720) ** 2 + (y - 450) ** 2 <= 120 * 120 and px[x, y] > 60:
                cnt += 1
    R["彩蛋态_鼠标120px内亮点像素(深底另一套阈值)"] = cnt
    R["彩蛋态_mouseNear/Dist"] = page.evaluate("() => ({near: __airBgState().mouseNear, dist: __airBgState().mouseDist})")

    page.click("#brand-star")
    page.wait_for_timeout(2500)
    stir(page, 720, 450)
    page.screenshot(path=OUT + "follow_back.png")
    R["退出后_鼠标120px内线条像素"] = lines_near_mouse(OUT + "follow_back.png")
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
