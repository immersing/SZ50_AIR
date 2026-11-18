# -*- coding: utf-8 -*-
"""定位彩蛋态下左侧那根 1px 亮线：列出所有「右边缘落在 218~236 且纵向覆盖大半屏」的可见元素，
并 dump 它们的 border / box-shadow / background，再看 elementsFromPoint 的堆叠顺序。"""
import json
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    br = pw.chromium.launch()
    page = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light").new_page()
    page.goto("http://127.0.0.1:8099/index.html", wait_until="load")
    page.wait_for_timeout(2500)
    page.click("#brand-star")
    page.wait_for_timeout(1800)

    out = page.evaluate("""() => {
        const cs = el => getComputedStyle(el);
        const hits = [];
        document.querySelectorAll('*').forEach(el => {
            const r = el.getBoundingClientRect();
            if (r.height < 400 || r.width > 300) return;
            if (r.right < 214 || r.right > 240) return;
            const s = cs(el);
            if (s.display === 'none' || s.visibility === 'hidden') return;
            hits.push({
                tag: el.tagName, cls: el.className && el.className.toString().slice(0,40),
                id: el.id, rect: [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)],
                opacity: s.opacity,
                borderRight: s.borderRight, boxShadow: s.boxShadow.slice(0, 90),
                bg: s.background.slice(0, 70),
            });
        });
        const at = document.elementsFromPoint(226, 450).map(e => e.tagName + '.' + (e.className||'').toString().slice(0,30));
        const at2 = document.elementsFromPoint(226, 450).map(e => {
            const s = getComputedStyle(e);
            return {el: e.tagName + '.' + (e.className||'').toString().slice(0,26),
                    br: s.borderRightWidth + ' ' + s.borderRightColor,
                    bs: s.boxShadow.slice(0,60)};
        });
        return {hits, at, at2, dpr: devicePixelRatio, sidebarRight: document.querySelector('.sidebar').getBoundingClientRect().right};
    }""")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    br.close()
