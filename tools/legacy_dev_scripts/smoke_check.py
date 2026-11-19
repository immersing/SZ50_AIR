# -*- coding: utf-8 -*-
"""验收：① 音乐播放时 musicLive=1、炊烟/屋灯在 ② 暂停音乐后 musicLive→0、烟灭灯关 ③ 鼓点强时烟更高"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {}
def probe(page):
    return page.evaluate("""() => {
        const cv = document.getElementById('air-bg'); const g = cv.getContext('2d');
        const W = cv.width, H = cv.height;
        // 屋子上方的烟：找偏冷的浅灰像素（R≈G≈B 且比背景亮）
        let smoke = 0, lit = 0;
        for (let y = Math.round(H*0.55); y < Math.round(H*0.85); y += 3) {
            for (let x = 0; x < W; x += 3) {
                const d = g.getImageData(x, y, 1, 1).data;
                const mx = Math.max(d[0], d[1], d[2]), mn = Math.min(d[0], d[1], d[2]);
                if (mx > 40 && mx - mn < 26) smoke++;                       // 灰白 = 烟
                if (d[0] > 150 && d[0] - d[2] > 50) lit++;                  // 暖橙 = 灯
            }
        }
        const s = __airBgState();
        return { smoke: smoke, lit: lit, live: s.musicLive, e: s.musicEnergy, paused: s.musicPaused };
    }""")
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
    page.mouse.click(700, 400)      # 解锁音频
    page.wait_for_timeout(3000)
    R["播放中"] = probe(page)
    # 暂停音乐
    page.evaluate("() => { const au = document.getElementById('air-egg-audio'); if (au) { au.pause(); } }")
    page.wait_for_timeout(2500)
    R["暂停 2.5 秒后"] = probe(page)
    # 恢复
    page.evaluate("() => { const au = document.getElementById('air-egg-audio'); if (au) { au.play(); } }")
    page.wait_for_timeout(2500)
    R["恢复播放后"] = probe(page)
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
