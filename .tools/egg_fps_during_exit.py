# -*- coding: utf-8 -*-
"""退出/进入期间的真实帧率（每 400ms 一格），确认没有掉帧造成的"卡"。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
FPS_HOOK = """() => {
    window.__fpsLog = [];
    let cnt = 0, t0 = performance.now();
    (function loop(){
        cnt++;
        const now = performance.now();
        if (now - t0 >= 400) { window.__fpsLog.push(Math.round(cnt * 1000 / (now - t0))); cnt = 0; t0 = now; }
        if (now - t0 > -1e9 && window.__fpsOn) requestAnimationFrame(loop);
    })();
    window.__fpsOn = true;
}"""
R = {}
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

    page.evaluate(FPS_HOOK)
    page.click("#brand-star")
    page.wait_for_timeout(3200)
    R["进入期间帧率(每400ms)"] = page.evaluate("() => window.__fpsLog.slice()")

    page.evaluate("() => { window.__fpsLog = []; }")
    page.click("#brand-star")
    page.wait_for_timeout(3200)
    R["退出期间帧率(每400ms)"] = page.evaluate("() => window.__fpsLog.slice()")
    R["报错"] = errs[:4]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
