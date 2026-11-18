# -*- coding: utf-8 -*-
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
PROBE = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const st = __airBgState();
    const prof = (x) => {
        const out = [];
        for (let y = Math.round(H*0.855); y <= Math.round(H*0.945); y += 1) {
            const d = g.getImageData(x, y, 1, 1).data;
            out.push([y, Math.round((d[0]*0.299+d[1]*0.587+d[2]*0.114)*(d[3]/255)), d[0], d[2], d[3]]);
        }
        return out;
    };
    return { x82: prof(82), x90: prof(90), towerX: Math.round(st.towerX*W), treeCount: st.trees,
             houseX: st.house ? Math.round(st.house.x*W) : null };
}"""
with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    page.goto(BASE, wait_until="load"); page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn"); page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star"); page.wait_for_timeout(3600)
    d = page.evaluate(PROBE)
    br.close()
print("塔x=%s 树=%s 房x=%s" % (d["towerX"], d["treeCount"], d["houseX"]))
for key in ("x82", "x90"):
    print("\n=== %s 列纵向剖面 (y, 亮度, R, B, A) ===" % key)
    for row in d[key]:
        mark = ""
        if row[1] >= 10 and row[1] < 40: mark = "  <-- 中间调"
        print("  y=%d lum=%-3d R=%-3d B=%-3d A=%d%s" % (row[0], row[1], row[2], row[3], row[4], mark))
