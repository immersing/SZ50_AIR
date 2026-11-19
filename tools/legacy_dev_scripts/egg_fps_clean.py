# -*- coding: utf-8 -*-
"""干净的帧率测量（全程不截图）：分别测 进入过程 / 彩蛋稳定态 / 退出过程 / 退出后的常规态。
用来判断"卡"到底是退出过渡本身，还是退出后页面负载升高。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"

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

with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:140]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(3000)

    # ① 彩蛋之前的常规态（页面已加载完、轮询在跑）
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(900)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1500)
    page.evaluate(FPS_START)
    page.wait_for_timeout(2400)
    before = page.evaluate("() => window.__fpsLog.slice()")

    # ② 进入过程
    page.evaluate(FPS_START)
    page.click("#brand-star")
    page.wait_for_timeout(2400)
    entering = page.evaluate("() => window.__fpsLog.slice()")

    # ③ 彩蛋稳定态
    page.evaluate(FPS_START)
    page.wait_for_timeout(2400)
    stable = page.evaluate("() => window.__fpsLog.slice()")

    # ④ 退出过程
    page.evaluate(FPS_START)
    page.click("#brand-star")
    page.wait_for_timeout(3600)
    exiting = page.evaluate("() => window.__fpsLog.slice()")

    # ⑤ 退出后的常规态（等页面稳定 3 秒再测）
    page.wait_for_timeout(3000)
    page.evaluate(FPS_START)
    page.wait_for_timeout(2400)
    after = page.evaluate("() => window.__fpsLog.slice()")

    out = {"彩蛋前常规态": before, "进入过程": entering, "彩蛋稳定态": stable,
           "退出过程": exiting, "退出后常规态": after, "报错": errs[:4]}
    br.close()

print(json.dumps(out, ensure_ascii=False, indent=1))
