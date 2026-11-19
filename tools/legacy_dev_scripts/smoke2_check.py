# -*- coding: utf-8 -*-
"""验收：炊烟相位是否只增不减（不能倒着被吸回去）"""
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
    page.mouse.click(700, 400)
    page.wait_for_timeout(2500)
    # 采样烟团相位：因为 % 1 会回绕，所以检测「同一团在一个周期内是否单调」
    seq = []
    for k in range(14):
        page.wait_for_timeout(220)
        seq.append(page.evaluate("() => __airBgState().smokePh"))
    R["烟团相位序列"] = seq
    # 判断单调性：统计非回绕情况下的倒退次数
    back = 0
    for i in range(1, len(seq)):
        a, b = seq[i-1], seq[i]
        if b is None or a is None: continue
        for j in range(min(len(a), len(b))):
            da = b[j] - a[j]
            if da < -0.5: continue        # 回绕（1→0）
            if da < -0.0005: back += 1    # 真倒退
    R["倒退次数(应为0)"] = back
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
