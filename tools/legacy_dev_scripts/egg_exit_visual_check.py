# -*- coding: utf-8 -*-
"""退出/进入期间的实时帧率 + 合成画面（截图）亮度序列：
既看有没有掉帧（"卡"），也看画面亮度是不是平滑过渡（"顿挫"）。"""
import json
from PIL import Image
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}

FPS_START = """() => {
    window.__fpsOn = true;
    window.__fpsLog = [];
    let cnt = 0, t0 = performance.now();
    (function loop(){
        if (!window.__fpsOn) return;
        cnt++;
        const now = performance.now();
        if (now - t0 >= 300) { window.__fpsLog.push(Math.round(cnt * 1000 / (now - t0))); cnt = 0; t0 = now; }
        requestAnimationFrame(loop);
    })();
}"""


def luma_stats(path):
    im = Image.open(path).convert("L")
    W, H = im.size
    px = im.load()
    tot = n = mid = hi = 0
    for y in range(0, H, 3):
        for x in range(0, W, 3):
            v = px[x, y]
            tot += v; n += 1
            if 25 <= v < 90: mid += 1
            elif v >= 90: hi += 1
    return {"avg": round(tot / n, 1), "mid": mid, "hi": hi}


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
    page.evaluate(FPS_START)
    page.click("#brand-star")
    page.wait_for_timeout(3300)
    R["进入期间帧率"] = page.evaluate("() => window.__fpsLog.slice()")

    page.evaluate(FPS_START)
    page.click("#brand-star")
    seq = []
    for k in range(11):
        page.wait_for_timeout(90)
        p = OUT + f"exitseq_{k}.png"
        page.screenshot(path=p)
        st = page.evaluate("""() => ({ fade: __airBgState().fade, starA: __airBgState().eggStarAlpha,
            mainOpacity: +getComputedStyle(document.querySelector('.main-content')).opacity })""")
        seq.append({**st, **luma_stats(p)})
    R["退出画面序列"] = seq
    R["退出期间帧率"] = page.evaluate("() => window.__fpsLog.slice()")
    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
