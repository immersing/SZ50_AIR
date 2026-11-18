# -*- coding: utf-8 -*-
"""有头浏览器实测全屏按钮：真实点击进出全屏 + 图标/文案切换 + CDP 原生全屏时的状态。
（headless 里 screen == viewport，尺寸判据会失真，所以必须用有头窗口。）
用法： py -3.13 .tools/fullscreen_check.py
"""
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent

STATE = """() => {
  const b = document.getElementById('fullscreen-toggle-btn');
  return {
    fullEl: !!document.fullscreenElement,
    inner: window.innerWidth + 'x' + window.innerHeight,
    screen: (screen.width || 0) + 'x' + (screen.height || 0),
    label: b ? b.getAttribute('aria-label') : null,
    icon: b ? b.querySelector('use').getAttribute('href') : null,
  };
}"""


def show(tag, pg):
    print("  %-14s %s" % (tag, pg.evaluate(STATE)))


with sync_playwright() as pw:
    b = pw.chromium.launch(headless=False, args=["--window-size=1300,900"])
    # 关键：不要用固定 viewport（Playwright 会把 screen 也报成 viewport 大小，
    # 导致「视口≈屏幕」的全屏判据永远为真）；no_viewport 让它用真实窗口与真实屏幕
    ctx = b.new_context(no_viewport=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://127.0.0.1:8099/index.html", wait_until="load")
    time.sleep(1.2)

    print("== 普通窗口 ==")
    show("初始", pg)
    pg.click("#fullscreen-toggle-btn")
    time.sleep(1.0)
    show("点全屏后", pg)

    print("\n== 在全屏里再点一次 ==")
    pg.click("#fullscreen-toggle-btn")
    time.sleep(1.0)
    show("点退出后", pg)

    print("\n== 模拟浏览器原生全屏（CDP，F11 那种：没有 fullscreenElement）==")
    cdp = ctx.new_cdp_session(pg)
    info = cdp.send("Browser.getWindowForTarget")
    wid = info["windowId"]
    cdp.send("Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": "normal"}})
    time.sleep(0.4)
    cdp.send("Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": "fullscreen"}})
    time.sleep(1.2)
    show("原生全屏", pg)
    # 这种状态下点按钮：应当给提示（JS 退不掉原生全屏）
    pg.click("#fullscreen-toggle-btn")
    time.sleep(0.4)
    show("点按钮后", pg)
    print("  提示:", pg.evaluate("() => { const h = document.getElementById('air-egg-hint'); return h ? h.textContent : '(无)'; }"))

    cdp.send("Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": "normal"}})
    time.sleep(0.8)
    show("还原窗口", pg)

    print("\n== JS 错误 ==")
    print("  " + ("\n  ".join(errs) if errs else "（无）"))
    pg.screenshot(path=str(ROOT / ".tools/_fullscreen_headful.png"))
    b.close()
