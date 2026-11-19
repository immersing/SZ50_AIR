# -*- coding: utf-8 -*-
"""彩蛋边界测试：连点星星 3 次（奇偶与状态一致性）、彩蛋里点画面（冲击波路径）、
音乐在连点后是否仍只有一个实例且音量正确、是否出现 JS 报错。"""
import json
from playwright.sync_api import sync_playwright

res = {}
with sync_playwright() as pw:
    br = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    page = br.new_context(viewport={"width": 1440, "height": 900}).new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:200]))
    reqs = []
    page.on("request", lambda r: reqs.append(r.url))
    page.goto("http://127.0.0.1:8099/index.html", wait_until="load")
    page.wait_for_timeout(2500)

    def snap(tag):
        st = page.evaluate("""() => { const a = document.getElementById('air-egg-audio');
            return { egg: document.body.classList.contains('air-egg'),
                     theme: document.documentElement.getAttribute('data-theme') || '',
                     fs: !!document.fullscreenElement,
                     sectionsHidden: Array.from(document.querySelectorAll('section[id$="-section"]')).filter(s => s.hidden).length,
                     mainVis: getComputedStyle(document.querySelector('.main-content')).visibility,
                     audio: { paused: a.paused, volume: Math.round(a.volume*100)/100 } }; }""")
        res[tag] = st
        return st

    # 连点三次（每次间隔 300ms）：奇数次 → 最终应在彩蛋里
    page.click("#brand-star"); page.wait_for_timeout(300)
    page.click("#brand-star"); page.wait_for_timeout(300)
    page.click("#brand-star"); page.wait_for_timeout(2500)
    snap("after_3_clicks")
    mark = len(reqs)
    page.wait_for_timeout(2500)
    res["requests_during_egg_after_3_clicks"] = len([u for u in reqs[mark:] if "/air-api" in u or "/api/" in u])

    # 彩蛋里点画面（会走 pointerdown 冲击波路径）
    page.mouse.click(700, 450)
    page.wait_for_timeout(600)
    snap("after_painting_in_egg")

    # 再点一次退出，退出后请求应恢复
    page.click("#brand-star")
    page.wait_for_timeout(1200)
    mark2 = len(reqs)
    page.wait_for_timeout(3000)
    snap("after_exit")
    res["requests_after_exit_3s"] = len(reqs) - mark2
    page.wait_for_timeout(1500)
    res["audio_final"] = page.evaluate("""() => { const a = document.getElementById('air-egg-audio');
        return { paused: a.paused, volume: Math.round(a.volume*100)/100, loop: a.loop, preload: a.getAttribute('preload') }; }""")
    res["console_errors"] = errs[:8]
    br.close()

print(json.dumps(res, ensure_ascii=False, indent=1))
