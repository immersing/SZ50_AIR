# -*- coding: utf-8 -*-
"""弯月图标渲染验收（换用 path 之后）：
① 形状：品牌区应是「左侧亮、右侧空」的月牙，亮像素数远少于方块（方块会糊满整个 24×24）
② 颜色：普通态白 / 点亮与彩蛋态黄；彩蛋态无蓝底
③ 顺带用 Firefox（若已安装）交叉验证一次，排除浏览器差异导致的 mask 失效。"""
import json, math
from PIL import Image
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}


def brand_zone(path):
    im = Image.open(path).convert("RGB")
    box = im.crop((24, 30, 84, 90))
    W, H = box.size
    flat = list(box.getdata())
    n = len(flat)
    lum = [(p[0] * 0.299 + p[1] * 0.587 + p[2] * 0.114) for p in flat]
    mean = sum(lum) / n
    hi = mean + 45
    bright = sum(1 for v in lum if v > hi)
    left = sum(1 for y in range(H) for x in range(W // 3) if lum[y * W + x] > hi)
    right = sum(1 for y in range(H) for x in range(W - W // 3, W) if lum[y * W + x] > hi)
    r = sum(p[0] for p in flat) / n; g = sum(p[1] for p in flat) / n; b = sum(p[2] for p in flat) / n
    return {"avgRGB": (round(r), round(g), round(b)), "brightPx": bright,
            "left": left, "right": right, "leftMinusRight": left - right}


def run(pw, name, launcher):
    R[name] = {}
    br = launcher.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:120]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    R[name]["图标"] = page.evaluate("() => document.querySelector('.brand-mark use').getAttribute('href')")
    R[name]["path条目"] = page.evaluate("""() => {
        const u = document.querySelector('.brand-mark use');
        const d = document.querySelector('#i-moon-crescent path');
        return { hasPath: !!d, d: d ? d.getAttribute('d').slice(0, 40) : null }; }""")
    page.screenshot(path=OUT + f"crescent_{name}_off.png")
    R[name]["进入前"] = brand_zone(OUT + f"crescent_{name}_off.png")

    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1300)
    R[name]["点亮_fill"] = page.evaluate("() => getComputedStyle(document.querySelector('.brand-mark .icon')).fill")
    page.screenshot(path=OUT + f"crescent_{name}_ready.png")
    R[name]["点亮态"] = brand_zone(OUT + f"crescent_{name}_ready.png")

    page.click("#brand-star")
    page.wait_for_timeout(3200)
    R[name]["彩蛋_fill"] = page.evaluate("() => getComputedStyle(document.querySelector('.brand-mark .icon')).fill")
    R[name]["彩蛋_底色"] = page.evaluate("() => getComputedStyle(document.querySelector('.brand-mark')).backgroundColor")
    page.screenshot(path=OUT + f"crescent_{name}_egg.png")
    R[name]["彩蛋态"] = brand_zone(OUT + f"crescent_{name}_egg.png")
    R[name]["报错"] = errs[:3]
    br.close()


with sync_playwright() as pw:
    run(pw, "chromium", pw.chromium)
    try:
        run(pw, "firefox", pw.firefox)
    except Exception as e:
        R["firefox"] = {"跳过": str(e)[:90]}

print(json.dumps(R, ensure_ascii=False, indent=1))
