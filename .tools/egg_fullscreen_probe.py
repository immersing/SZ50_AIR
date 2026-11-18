# -*- coding: utf-8 -*-
"""诊断：在真实（有头）浏览器里用 CDP 切到真·全屏（等同 F11），量出窗口/屏幕的真实数值，
判断现在的「视口≈屏幕」判据为什么会失败，并给出正确的判据阈值。
会短暂弹出一个浏览器窗口，测完自动关闭。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}


def vals(page, tag):
    R[tag] = page.evaluate("""() => ({
        inner: [window.innerWidth, window.innerHeight],
        outer: [window.outerWidth, window.outerHeight],
        screen: [screen.width, screen.height],
        avail: [screen.availWidth, screen.availHeight],
        dpr: window.devicePixelRatio,
        apiFullscreen: !!document.fullscreenElement,
        old_rule: window.innerHeight >= screen.height - 2 && window.innerWidth >= screen.width - 2,
        avail_rule: window.innerHeight >= screen.availHeight - 2 && window.innerWidth >= screen.availWidth - 2,
        pct_h: Math.round(window.innerHeight / Math.max(screen.height, screen.availHeight) * 1000) / 10,
    })""")


with sync_playwright() as pw:
    br = pw.chromium.launch(headless=False, args=["--start-maximized", "--window-position=0,0"])
    ctx = br.new_context(no_viewport=True)
    page = ctx.new_page()
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2500)
    vals(page, "1_普通窗口")

    sess = ctx.new_cdp_session(page)
    wid = sess.send("Browser.getWindowForTarget")["windowId"]
    sess.send("Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": "fullscreen"}})
    page.wait_for_timeout(2000)
    vals(page, "2_F11式全屏(CDP windowState=fullscreen)")

    sess.send("Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": "normal"}})
    page.wait_for_timeout(1500)
    vals(page, "3_还原普通窗口")

    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
