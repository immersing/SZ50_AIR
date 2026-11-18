# -*- coding: utf-8 -*-
"""彩蛋触发条件验收：只有「全屏 + 夜间模式」同时满足才可进入；满足时星星填充黄色并发光。
跑法：先起 `py -3.13 -m http.server 8099 --directory ui`。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}


def probe(page):
    return page.evaluate("""() => {
        const mark = document.querySelector('.brand-mark .icon');
        const cs = getComputedStyle(mark);
        return {
            ready: document.documentElement.classList.contains('air-egg-ready'),
            egg: document.body.classList.contains('air-egg'),
            apiFullscreen: !!document.fullscreenElement,
            isFullFallback: window.innerHeight >= screen.height - 2 && window.innerWidth >= screen.width - 2,
            iconFill: cs.fill, iconStroke: cs.stroke,
            hasGlow: cs.filter.indexOf('drop-shadow') >= 0,
            viewport: [window.innerWidth, window.innerHeight], screen: [screen.width, screen.height],
            page: (document.getElementById('page-location') || {}).textContent,
        };
    }""")


with sync_playwright() as pw:
    br = pw.chromium.launch()

    # ---------- 场景 A：屏幕 1920×1080 / 视口 1440×900（非全屏） ----------
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, screen={"width": 1920, "height": 1080},
                         color_scheme="light")
    page = ctx.new_page()
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    R["A1_浅色非全屏"] = probe(page)

    page.click("#brand-star")          # 条件不满足：应不进入彩蛋，事件冒泡给品牌链接
    page.wait_for_timeout(900)
    R["A2_浅色非全屏_点星星后"] = probe(page)

    page.click("#theme-toggle-btn")    # 切夜间模式
    page.wait_for_timeout(700)
    R["A3_深色非全屏"] = probe(page)

    page.click("#brand-star")
    page.wait_for_timeout(900)
    R["A4_深色非全屏_点星星后"] = probe(page)

    # ---------- 场景 B：深色 + 真·API 全屏 ----------
    ok = page.evaluate("() => { const p = document.documentElement.requestFullscreen && "
                       "document.documentElement.requestFullscreen(); return !!p; }")
    page.wait_for_timeout(1200)
    R["B1_请求全屏"] = {"called": ok, **probe(page)}
    page.click("#brand-star")
    page.wait_for_timeout(2200)
    R["B2_深色全屏_点星星后"] = probe(page)
    page.click("#brand-star")          # 退出彩蛋
    page.wait_for_timeout(2200)
    R["B3_退出彩蛋后(应仍全屏且仍点亮)"] = probe(page)
    ctx.close()

    # ---------- 场景 C：F11 式全屏（无 API 全屏元素，视口 = 屏幕） ----------
    ctx2 = br.new_context(viewport={"width": 1600, "height": 900}, screen={"width": 1600, "height": 900},
                          color_scheme="light")
    page2 = ctx2.new_page()
    page2.goto(BASE, wait_until="load")
    page2.wait_for_timeout(2600)
    R["C1_浅色视口等于屏幕(兜底视为全屏)"] = probe(page2)
    page2.click("#theme-toggle-btn")
    page2.wait_for_timeout(700)
    R["C2_深色_视口等于屏幕"] = probe(page2)
    page2.click("#brand-star")
    page2.wait_for_timeout(2200)
    R["C3_点星星后(应进彩蛋)"] = probe(page2)
    ctx2.close()
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
