# -*- coding: utf-8 -*-
"""校验顶栏全屏按钮与相邻按钮的几何/样式是否一致，并确认图标真的画出来了。
用法： py -3.13 .tools/toolbar_check.py
"""
import json
import time

from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch()
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto("http://127.0.0.1:8099/index.html", wait_until="load")
    pg.evaluate("() => { localStorage.setItem('air-theme','light'); }")
    pg.reload(wait_until="load")
    time.sleep(1.2)

    print(json.dumps(pg.evaluate("""() => {
      const out = { buttons: [] };
      for (const el of document.querySelectorAll('.toolbar .icon-button')) {
        const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
        const svg = el.querySelector('svg');
        let bbox = null;
        try { const bb = svg.getBBox(); bbox = [Math.round(bb.width), Math.round(bb.height)]; } catch (e) { bbox = 'ERR'; }
        out.buttons.push({
          id: el.id, x: Math.round(r.x), y: Math.round(r.y),
          w: Math.round(r.width), h: Math.round(r.height),
          radius: cs.borderRadius, bg: cs.backgroundColor, color: cs.color,
          border: cs.borderTopWidth + ' ' + cs.borderTopColor,
          iconSize: [Math.round(svg.getBoundingClientRect().width), Math.round(svg.getBoundingClientRect().height)],
          iconPaintBox: bbox,
          use: svg.querySelector('use').getAttribute('href'),
          title: el.title,
        });
      }
      out.symbols = ['i-expand', 'i-compress'].map(id => {
        const s = document.querySelector('symbol#' + id);
        return [id, !!s, s ? s.querySelectorAll('path').length : 0];
      });
      // 窄屏下的挤占情况
      out.narrow = [];
      for (const w of [900, 600, 380]) {
        return out;
      }
      return out;
    }"""), ensure_ascii=False, indent=1))

    print("\n== 窄视口下工具栏是否溢出 ==")
    for w in (1440, 900, 600, 380):
        pg.set_viewport_size({"width": w, "height": 800})
        time.sleep(0.3)
        print(" ", pg.evaluate("""() => {
          const t = document.querySelector('.toolbar').getBoundingClientRect();
          const last = document.getElementById('identity').getBoundingClientRect();
          return {vw: window.innerWidth, toolbarRight: Math.round(t.right), toolbarLeft: Math.round(t.left),
                  identityRight: Math.round(last.right), scrollW: document.documentElement.scrollWidth};
        }"""))
    b.close()
