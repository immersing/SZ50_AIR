# -*- coding: utf-8 -*-
"""补测：星星未点亮（条件不满足）时点击它，事件应冒泡给品牌链接 → 回到「网络概览」，不是死点。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}
with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, screen={"width": 1920, "height": 1080},
                         color_scheme="light")
    page = ctx.new_page()
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    R["初始页"] = page.evaluate("() => document.getElementById('page-location').textContent")

    page.click("a[data-section='devices']")
    page.wait_for_timeout(900)
    R["切到连接设备后"] = page.evaluate("() => document.getElementById('page-location').textContent")
    R["此时星星点亮"] = page.evaluate("() => document.documentElement.classList.contains('air-egg-ready')")

    page.click("#brand-star")          # 未点亮 → 应等同点品牌区
    page.wait_for_timeout(900)
    R["点星星后页面"] = page.evaluate("() => document.getElementById('page-location').textContent")
    R["是否误入彩蛋"] = page.evaluate("() => document.body.classList.contains('air-egg')")

    # 点亮状态下再确认一次：切到别的页 → 点星星 → 应进彩蛋（而不是跳概览）
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    R["点亮后_ready"] = page.evaluate("() => document.documentElement.classList.contains('air-egg-ready')")
    page.click("a[data-section='devices']")
    page.wait_for_timeout(800)
    page.click("#brand-star")
    page.wait_for_timeout(1800)
    R["点亮后点星星_是否进彩蛋"] = page.evaluate("() => document.body.classList.contains('air-egg')")
    R["点亮后点星星_当前页(不该跳概览)"] = page.evaluate("() => document.getElementById('page-location').textContent")
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
