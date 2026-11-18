# -*- coding: utf-8 -*-
"""读 sidebar 上的 --air-mix / transition 声明，并连读几次看是否仍在过渡。"""
import time
from playwright.sync_api import sync_playwright

Q = """() => {
  const sb = document.querySelector('.sidebar'), cs = getComputedStyle(sb);
  return {
    mix_html: getComputedStyle(document.documentElement).getPropertyValue('--air-mix').trim(),
    mix_sidebar: cs.getPropertyValue('--air-mix').trim(),
    transProp: cs.transitionProperty,
    transDur: cs.transitionDuration,
    border: cs.borderRightColor,
    shadow1: cs.boxShadow.split(',')[0],
  };
}"""

with sync_playwright() as pw:
    b = pw.chromium.launch()
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto("http://127.0.0.1:8099/index.html", wait_until="load")
    pg.evaluate("() => { localStorage.setItem('air-theme','light'); }")
    pg.reload(wait_until="load")
    time.sleep(0.8)
    pg.evaluate("() => document.documentElement.setAttribute('data-theme','dark')")
    for i in range(5):
        time.sleep(0.45)
        print("%5.2fs" % ((i + 1) * 0.45), pg.evaluate(Q))
    b.close()
