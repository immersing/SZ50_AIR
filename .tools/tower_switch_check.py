# -*- coding: utf-8 -*-
"""验收：① 塔灯闪烁周期 = 2 拍（1.765s）② 点塔身能切换音乐 ③ 烟的基础浓度抬高"""
import json, time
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
    page.mouse.click(700, 400)                 # 解锁音频
    page.wait_for_timeout(2000)
    d = page.evaluate("() => { const s = __airBgState(); return { beat: s.beat, box: s.towerHitBox, live: s.musicLive, paused: s.musicPaused, bl: s.beatLevel }; }")
    R["一拍时长"] = d["beat"]
    R["塔身热点"] = d["box"]
    R["播放中"] = {"musicLive": d["live"], "paused": d["paused"], "beatLevel": d["bl"]}
    # 点塔身 → 应暂停
    bx, by = d["box"]["x"], d["box"]["base"] - int(d["box"]["h"] * 0.5)
    R["点击坐标"] = [bx, by]
    page.mouse.click(bx, by)
    page.wait_for_timeout(1200)
    R["点塔身后"] = page.evaluate("() => { const s = __airBgState(); return { paused: s.musicPaused, live: s.musicLive }; }")
    page.mouse.click(bx, by)
    page.wait_for_timeout(1500)
    R["再点一次"] = page.evaluate("() => { const s = __airBgState(); return { paused: s.musicPaused, live: s.musicLive }; }")
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/tower_switch.png")
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
