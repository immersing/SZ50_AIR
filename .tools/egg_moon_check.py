# -*- coding: utf-8 -*-
"""月亮图标验收：形状换成实心满月、各状态填充色正确、彩蛋态无蓝底、帧率不受影响。"""
import json
from PIL import Image
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}


def brand_zone(path):
    """裁出品牌区（侧栏左上角）看月亮：弯月应「左边亮、右边空」，且亮像素明显少于满月"""
    im = Image.open(path).convert("RGB")
    box = im.crop((24, 30, 84, 90))
    W, H = box.size
    px = box.load()
    n = W * H
    flat = list(box.getdata())
    r = sum(p[0] for p in flat) / n
    g = sum(p[1] for p in flat) / n
    b = sum(p[2] for p in flat) / n
    lum = [(p[0] * 0.299 + p[1] * 0.587 + p[2] * 0.114) for p in flat]
    mean = sum(lum) / n
    bright = sum(1 for v in lum if v > mean + 45)
    left = sum(1 for y in range(H) for x in range(W // 3) if lum[y * W + x] > mean + 45)
    right = sum(1 for y in range(H) for x in range(W - W // 3, W) if lum[y * W + x] > mean + 45)
    return {"avgRGB": (round(r), round(g), round(b)), "lum": round(mean, 1),
            "brightPx": bright, "leftBright": left, "rightBright": right,
            "leftMinusRight": left - right}


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:160]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    R["图标"] = page.evaluate("() => document.querySelector('.brand-mark use').getAttribute('href')")
    R["进入前_fill"] = page.evaluate("() => getComputedStyle(document.querySelector('.brand-mark .icon')).fill")
    page.screenshot(path=OUT + "moon_off.png")
    R["进入前_品牌区"] = brand_zone(OUT + "moon_off.png")

    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1300)
    R["点亮态_fill"] = page.evaluate("() => getComputedStyle(document.querySelector('.brand-mark .icon')).fill")
    R["点亮态_发光"] = page.evaluate("() => getComputedStyle(document.querySelector('.brand-mark .icon')).filter.indexOf('drop-shadow') >= 0")
    page.screenshot(path=OUT + "moon_ready.png")
    R["点亮态_品牌区"] = brand_zone(OUT + "moon_ready.png")

    page.click("#brand-star")
    page.wait_for_timeout(3200)
    R["彩蛋态_fill"] = page.evaluate("() => getComputedStyle(document.querySelector('.brand-mark .icon')).fill")
    R["彩蛋态_底色"] = page.evaluate("() => getComputedStyle(document.querySelector('.brand-mark')).backgroundColor")
    page.screenshot(path=OUT + "moon_egg.png")
    R["彩蛋态_品牌区"] = brand_zone(OUT + "moon_egg.png")

    # 帧率（不截图）
    page.evaluate("""() => { window.__fpsOn = true; window.__fpsLog = [];
        let c = 0, t0 = performance.now();
        (function loop(){ if(!window.__fpsOn) return; c++;
            const n = performance.now();
            if (n - t0 >= 400) { window.__fpsLog.push(Math.round(c*1000/(n-t0))); c = 0; t0 = n; }
            requestAnimationFrame(loop); })(); }""")
    page.wait_for_timeout(2600)
    R["彩蛋态_帧率"] = page.evaluate("() => window.__fpsLog.slice()")
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
