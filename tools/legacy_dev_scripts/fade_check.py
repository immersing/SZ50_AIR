# -*- coding: utf-8 -*-
"""验收：① 塔灯平滑呼吸（无跳变、周期约 3.5s）② 黑球衬底常驻 ③ 点塔身音量淡出→暂停、再点淡入→播放"""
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
    page.mouse.click(700, 400)                       # 解锁音频（这点也会触发长曝光，无妨）
    page.wait_for_timeout(2000)
    box = page.evaluate("() => __airBgState().towerHitBox")
    R["塔身热点"] = box
    bx, by = box["x"], box["base"] - box["h"]   # 灯珠就在塔顶 (gy - th)
    # ① 灯亮度序列（约 4 秒，采样点在灯珠中心）
    lum = []
    for k in range(20):
        page.wait_for_timeout(200)
        v = page.evaluate("""(p) => { const cv = document.getElementById('air-bg');
            const g = cv.getContext('2d'); const d = g.getImageData(p[0], p[1], 1, 1).data;
            return Math.round(d[0]*0.299 + d[1]*0.587 + d[2]*0.114); }""", [bx, by])
        lum.append(v)
    R["灯亮度序列"] = lum
    R["最亮/最暗"] = [max(lum), min(lum)]
    jumps = [abs(lum[i]-lum[i-1]) for i in range(1, len(lum))]
    R["相邻最大跳变"] = max(jumps) if jumps else 0
    R["呼吸是否平滑"] = "平滑" if jumps and max(jumps) < 45 else "有跳变"
    # ② 黑球衬底：把灯关掉后灯位应是纯黑（背景是夜空）
    page.mouse.click(bx, by)                         # 点塔身 → 淡出暂停
    page.wait_for_timeout(2200)
    after = page.evaluate("""(p) => { const cv = document.getElementById('air-bg');
        const g = cv.getContext('2d'); const d = g.getImageData(p[0], p[1], 1, 1).data;
        return { rgb: [d[0], d[1], d[2]], lum: Math.round(d[0]*0.299+d[1]*0.587+d[2]*0.114),
                 gain: __airBgState().gain, paused: __airBgState().musicPaused, live: __airBgState().musicLive }; }""", [bx, by])
    R["点塔身后(灯位)"] = after
    page.mouse.click(bx, by)                         # 再点 → 淡入播放
    page.wait_for_timeout(500)
    R["再点 0.5s 后 gain"] = page.evaluate("() => ({gain: __airBgState().gain, paused: __airBgState().musicPaused})")
    page.wait_for_timeout(2000)
    R["再点 2.5s 后"] = page.evaluate("() => ({gain: __airBgState().gain, paused: __airBgState().musicPaused, live: __airBgState().musicLive})")
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
