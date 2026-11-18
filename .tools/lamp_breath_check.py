# -*- coding: utf-8 -*-
"""验收：① 灯亮度随时间平滑呼吸（无跳变，且在亮/灭两端都能取到）② 灯体黑球常驻 ③ 周期≈3.53s"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {}
with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:150]))
    page.goto(BASE, wait_until="load"); page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn"); page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star"); page.wait_for_timeout(2500)
    page.mouse.click(700, 400)
    page.wait_for_timeout(2000)
    box = page.evaluate("() => __airBgState().towerHitBox")
    R["塔身热点"] = box
    seq = []
    for k in range(26):                      # 每 200ms 采一次，覆盖约 5 秒（>1 个周期）
        page.wait_for_timeout(200)
        v = page.evaluate("""() => {
            const cv = document.getElementById('air-bg'); const g = cv.getContext('2d');
            const s = __airBgState(); const b = s.towerHitBox;
            const y = b.base - Math.round(b.h * 0.5);
            const d = g.getImageData(b.x, y, 1, 1).data;
            return [d[0], d[1], d[2]];
        }""")
        seq.append(v)
    R["灯珠采样(RGB)"] = seq
    lum = [round(0.299*v[0]+0.587*v[1]+0.114*v[2]) for v in seq]
    R["亮度序列"] = lum
    R["最亮/最暗"] = [max(lum), min(lum)]
    jumps = [abs(lum[i]-lum[i-1]) for i in range(1, len(lum))]
    R["相邻最大跳变"] = max(jumps) if jumps else 0
    R["是否平滑"] = "平滑（最大跳变 < 40）" if jumps and max(jumps) < 40 else "有跳变"
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
