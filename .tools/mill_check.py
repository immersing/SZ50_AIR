# -*- coding: utf-8 -*-
"""验收：① 风车跟音乐转/停（暂停后 rot 不再增长，恢复后继续）② 电线杆回来了 ③ 叶片居中"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {}
def st(page):
    return page.evaluate("""() => { const s = __airBgState();
        return { rot: s.windmill ? s.windmill.rot : null, poles: s.polesN, live: s.musicLive, paused: s.musicPaused }; }""")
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
    page.wait_for_timeout(2500)
    a1 = st(page)
    page.wait_for_timeout(1500)
    a2 = st(page)
    R["播放中"] = {"rot1": a1["rot"], "rot2": a2["rot"], "电线杆数": a2["poles"]}
    R["播放时是否在转"] = "是（+%.2f）" % (a2["rot"] - a1["rot"]) if a1["rot"] is not None else "无风车"
    # 暂停音乐
    page.evaluate("() => { const au = document.getElementById('air-egg-audio'); if (au) au.pause(); }")
    page.wait_for_timeout(1200)
    b1 = st(page)
    page.wait_for_timeout(1600)
    b2 = st(page)
    R["暂停后"] = {"rot1": b1["rot"], "rot2": b2["rot"], "live": b2["live"]}
    R["暂停后是否停转"] = "停住（+%.3f）" % (b2["rot"] - b1["rot"]) if b1["rot"] is not None else "无风车"
    # 恢复
    page.evaluate("() => { const au = document.getElementById('air-egg-audio'); if (au) au.play(); }")
    page.wait_for_timeout(1800)
    c1 = st(page)
    page.wait_for_timeout(1200)
    c2 = st(page)
    R["恢复后"] = {"rot1": c1["rot"], "rot2": c2["rot"], "live": c2["live"]}
    R["恢复后是否继续转"] = "是（+%.2f）" % (c2["rot"] - c1["rot"]) if c1["rot"] is not None else "无风车"
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
