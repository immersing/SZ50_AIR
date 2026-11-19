"""实测：Chromium 是否会插值渐变 background-image 的过渡（决定主题渐变实现路径）。
用法：py -3.13 .tools/probe_gradient_transition.py
"""
from playwright.sync_api import sync_playwright
import json, pathlib

HTML = """<!doctype html><html><head><style>
body{margin:0}
#a{width:200px;height:100px;
  background-image:linear-gradient(160deg,rgba(255,255,255,.74),rgba(255,255,255,.5));
  transition:background-image .4s linear;}
#b{width:200px;height:100px;
  background-image:linear-gradient(160deg,#162032,rgba(15,23,42,0)),
                   linear-gradient(55% 45% at 92% 88%,#1a162b 0%,rgba(15,23,42,0) 70%),
                   none;
  transition:background-color .4s linear;}
#c{width:200px;height:100px;background:#eef2f8;transition:background-color .4s linear;}
</style></head><body>
<div id="a"></div><div id="b"></div><div id="c"></div>
</body></html>"""

pathlib.Path(".tools/_grad_probe.html").write_text(HTML, encoding="utf-8")

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 900, "height": 700})
    pg.goto("file:///" + str(pathlib.Path(".tools/_grad_probe.html").resolve()).replace("\\", "/"))
    print("UA:", pg.evaluate("navigator.userAgent"))
    # 测 1：纯色 -> 纯色（对照组）
    pg.evaluate("document.getElementById('a').style.backgroundImage="
                "'linear-gradient(160deg,#111827,#0f172a)'")
    samples = []
    import time
    for _ in range(6):
        samples.append(pg.evaluate("getComputedStyle(document.getElementById('a')).backgroundImage"))
        time.sleep(0.07)
    print("\n[渐变→渐变] 采样:")
    for s in samples:
        print("  ", s[:120])
    b.close()
