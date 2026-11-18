# -*- coding: utf-8 -*-
"""直接测星座匹配算法：① 按北斗形状构造点 ② 按猎户形状 ③ 随机点（应不匹配）"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {}
CASES = {
  "北斗形状(7点)": [[0.50,0.10],[0.40,0.26],[0.30,0.40],[0.40,0.58],[0.58,0.70],[0.76,0.86],[0.88,0.76]],
  "北斗形状(只给4点)": [[0.50,0.10],[0.40,0.26],[0.30,0.40],[0.40,0.58]],
  "猎户形状(7点)": [[0.22,0.16],[0.78,0.12],[0.30,0.50],[0.50,0.52],[0.70,0.54],[0.26,0.86],[0.76,0.88]],
  "仙后W形(5点)": [[0.10,0.40],[0.30,0.62],[0.50,0.36],[0.70,0.66],[0.90,0.44]],
  "随机4点(不该匹配)": [[0.11,0.83],[0.52,0.19],[0.77,0.94],[0.34,0.41]],
  "随机3点(不该匹配)": [[0.90,0.11],[0.20,0.50],[0.66,0.88]],
}
with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:150]))
    page.goto(BASE, wait_until="load"); page.wait_for_timeout(2600)
    for name, pts in CASES.items():
        h = page.evaluate("""(pts) => { const r = window.__airMatchTest(pts.map(function(q){ return {x:q[0]*1000, y:q[1]*1000}; }));
            return r ? {name: r.name, en: r.en, dist: r.dist} : null; }""", pts)
        R[name] = h if h else "不匹配（null）"
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
