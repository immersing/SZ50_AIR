# -*- coding: utf-8 -*-
"""真实窗口验收（有头浏览器 + CDP 真全屏，等同 F11）：
非全屏点星星应给出提示且不入蛋；全屏+夜间应点亮并可进入；退出后仍保持全屏。
会短暂弹出浏览器窗口。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}


def probe(page):
    return page.evaluate("""() => {
        const icon = document.querySelector('.brand-mark .icon');
        const cs = getComputedStyle(icon);
        const hint = document.getElementById('air-egg-hint');
        return {
            ready: document.documentElement.classList.contains('air-egg-ready'),
            egg: document.body.classList.contains('air-egg'),
            apiFullscreen: !!document.fullscreenElement,
            isFullCalc: (() => {
                if (document.fullscreenElement) return true;
                const sh = Math.max(screen.height || 0, screen.availHeight || 0);
                const sw = Math.max(screen.width || 0, screen.availWidth || 0);
                return window.innerHeight >= sh * 0.97 && window.innerWidth >= sw * 0.97;
            })(),
            iconFill: cs.fill, hasGlow: cs.filter.indexOf('drop-shadow') >= 0,
            hint: hint ? { text: hint.textContent, show: hint.classList.contains('show') } : null,
            viewport: [window.innerWidth, window.innerHeight], screen: [screen.width, screen.height],
        };
    }""")


with sync_playwright() as pw:
    br = pw.chromium.launch(headless=False, args=["--start-maximized"])
    ctx = br.new_context(no_viewport=True, color_scheme="light")
    page = ctx.new_page()
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2500)
    R["1_浅色非全屏"] = probe(page)

    page.click("#brand-star")
    page.wait_for_timeout(500)
    R["2_浅色非全屏_点星星后"] = probe(page)

    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.click("#brand-star")
    page.wait_for_timeout(500)
    R["3_深色非全屏_点星星后"] = probe(page)

    sess = ctx.new_cdp_session(page)
    wid = sess.send("Browser.getWindowForTarget")["windowId"]
    sess.send("Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": "fullscreen"}})
    page.wait_for_timeout(1800)
    R["4_真全屏+深色"] = probe(page)

    page.click("#brand-star")
    page.wait_for_timeout(2200)
    R["5_点星星后(应入蛋)"] = probe(page)

    page.click("#brand-star")
    page.wait_for_timeout(2200)
    R["6_退出彩蛋后(应仍全屏且仍点亮)"] = probe(page)

    sess.send("Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": "normal"}})
    page.wait_for_timeout(1200)
    R["7_退回窗口后"] = probe(page)
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
