# -*- coding: utf-8 -*-
"""月亮的倾斜与彩蛋态尺寸验收：读 transform matrix 解析角度/缩放，并用像素核对「亮面朝左上」。"""
import json, math, re
from PIL import Image
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}


def angles(page):
    return page.evaluate("""() => {
        const icon = document.querySelector('.brand-mark .icon');
        const mark = document.querySelector('.brand-mark');
        const ib = icon.getBoundingClientRect(), mb = mark.getBoundingClientRect();
        return { iconTransform: getComputedStyle(icon).transform,
                 markTransform: getComputedStyle(mark).transform,
                 iconSize: [Math.round(ib.width), Math.round(ib.height)],
                 markSize: [Math.round(mb.width), Math.round(mb.height)],
                 iconFilter: getComputedStyle(icon).filter.slice(0, 46) };
    }""")


def moon_pixels(path):
    """月亮亮像素的上下左右分布（亮面朝左上 → 上半、左半更多）"""
    im = Image.open(path).convert("RGB")
    box = im.crop((8, 14, 108, 114))          # 放大后的品牌区
    W, H = box.size
    flat = list(box.getdata())
    lum = [(p[0] * 0.299 + p[1] * 0.587 + p[2] * 0.114) for p in flat]
    mean = sum(lum) / len(lum)
    hi = mean + 45
    idx = [(i % W, i // W) for i, v in enumerate(lum) if v > hi]
    if not idx:
        return {"bright": 0}
    up = sum(1 for x, y in idx if y < H / 2)
    dn = sum(1 for x, y in idx if y >= H / 2)
    lf = sum(1 for x, y in idx if x < W / 2)
    rt = sum(1 for x, y in idx if x >= W / 2)
    return {"bright": len(idx), "up": up, "down": dn, "left": lf, "right": rt,
            "upMinusDown": up - dn, "leftMinusRight": lf - rt,
            "cx": round(sum(x for x, _ in idx) / len(idx), 1),
            "cy": round(sum(y for _, y in idx) / len(idx), 1)}


def parse(t):
    m = re.match(r"matrix\(([-\d.e]+), ([-\d.e]+), ([-\d.e]+), ([-\d.e]+)", t or "")
    if not m:
        return {"raw": t}
    a, b = float(m.group(1)), float(m.group(2))
    return {"deg": round(math.degrees(math.atan2(b, a)), 1), "scale": round(math.hypot(a, b), 3)}


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:130]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)

    a1 = angles(page)
    page.screenshot(path=OUT + "tilt_off.png")
    R["普通态_图标角度/缩放"] = parse(a1["iconTransform"])
    R["普通态_容器缩放"] = parse(a1["markTransform"])
    R["普通态_月亮亮像素"] = moon_pixels(OUT + "tilt_off.png")

    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1300)
    page.screenshot(path=OUT + "tilt_ready.png")
    R["点亮态_月亮亮像素"] = moon_pixels(OUT + "tilt_ready.png")

    page.click("#brand-star")
    page.wait_for_timeout(3200)
    a3 = angles(page)
    R["彩蛋态_图标角度/缩放"] = parse(a3["iconTransform"])
    R["彩蛋态_容器缩放"] = parse(a3["markTransform"])
    R["彩蛋态_图标尺寸"] = a3["iconSize"]
    R["彩蛋态_辉光"] = a3["iconFilter"]
    page.screenshot(path=OUT + "tilt_egg.png")
    R["彩蛋态_月亮亮像素"] = moon_pixels(OUT + "tilt_egg.png")

    page.evaluate("""() => { window.__fpsOn = true; window.__fpsLog = [];
        let c = 0, t0 = performance.now();
        (function l(){ if(!window.__fpsOn) return; c++;
            const n = performance.now();
            if (n - t0 >= 400) { window.__fpsLog.push(Math.round(c*1000/(n-t0))); c = 0; t0 = n; }
            requestAnimationFrame(l); })(); }""")
    page.wait_for_timeout(2400)
    R["彩蛋态_帧率"] = page.evaluate("() => window.__fpsLog.slice()")
    R["报错"] = errs[:3]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
