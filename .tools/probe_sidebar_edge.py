# -*- coding: utf-8 -*-
"""定位深色下 sidebar 右边缘（x≈226）变亮的原因。"""
import time
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch()
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto("http://127.0.0.1:8099/index.html", wait_until="load")
    pg.evaluate("() => { localStorage.setItem('air-theme','light'); }")
    pg.reload(wait_until="load")
    pg.evaluate("() => { const c=document.getElementById('air-bg'); if(c) c.style.display='none'; }")
    pg.evaluate("() => document.documentElement.setAttribute('data-theme','dark')")
    time.sleep(1.2)
    print(pg.evaluate("""() => {
      const sb = document.querySelector('.sidebar');
      const cs = getComputedStyle(sb), af = getComputedStyle(sb, '::after');
      const hit = document.elementFromPoint(226, 300);
      return {
        mix: getComputedStyle(document.documentElement).getPropertyValue('--air-mix').trim(),
        borderRight: cs.borderRightColor,
        borderRightWidth: cs.borderRightWidth,
        shadow: cs.boxShadow,
        bg: cs.backgroundImage.slice(0, 120),
        afWidth: af.width,
        afBg: af.backgroundImage.slice(0, 130),
        at226: hit ? (hit.tagName + '.' + (hit.className || '')) : null,
      };
    }"""))
    b.close()
