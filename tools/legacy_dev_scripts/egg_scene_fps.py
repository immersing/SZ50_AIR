# -*- coding: utf-8 -*-
"""布景加入后的帧率确认（全程不截图）：彩蛋态带 银河带/星云雾/山脊/信号塔 是否仍满帧。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
FPS_START = """() => {
    window.__fpsOn = true; window.__fpsLog = [];
    let cnt = 0, t0 = performance.now();
    (function loop(){
        if (!window.__fpsOn) return;
        cnt++;
        const now = performance.now();
        if (now - t0 >= 400) { window.__fpsLog.push(Math.round(cnt * 1000 / (now - t0))); cnt = 0; t0 = now; }
        requestAnimationFrame(loop);
    })();
}"""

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
    page.wait_for_timeout(3200)
    inEgg = page.evaluate("() => window.__fpsLog.slice()")
    page.evaluate(FPS_START)
    page.click("#brand-star")
    page.wait_for_timeout(3600)
    outEgg = page.evaluate("() => window.__fpsLog.slice()")
    R = {"彩蛋态帧率": inEgg, "退出过程帧率": outEgg, "报错": errs[:3]}
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
