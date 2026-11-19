# -*- coding: utf-8 -*-
"""主题观感快照：本地 http.server 起 ui/，分别拍浅色/深色两态。
用法： py -3.13 .tools/theme_snap.py <tag>       # tag 例：before / after
输出： .tools/_theme_<tag>_light.png / _dark.png / _<tag>.json（computed style 快照）
说明： 画面里先隐藏 #air-bg（粒子随机，逐像素对比需要确定性），并在截图前等动画停。
"""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

TAG = sys.argv[1] if len(sys.argv) > 1 else "x"
ROOT = Path(__file__).resolve().parent.parent
PORT = 8099

SELS = [
    "body", ".sidebar", ".topbar", ".stat-card", ".info-card", ".connection-banner",
    ".icon-button", "#theme-toggle-btn", ".nav-menu a.active", ".nav-menu a",
    ".stat-value", ".card-title", ".info-table td:last-child", ".info-table td:first-child",
    ".network-table th", ".freshness", ".breadcrumbs strong", ".wifi-identity",
    ".battery-estimate-banner", ".panel-heading h2",
    # 分页卡片（本次一起做了 color-mix 的那批）
    ".setting-card", ".monitor-card", ".proxy-card", ".mode-card", ".mode-card.active",
    ".stats-box", ".setting-group", ".metric-box", ".metric-col", ".chart-section",
    ".device-card", ".air-charge-card", ".air-charge-form-box", ".air-charge-stat-item",
    ".air-charge-field-row", ".parsed-details", ".radar-analysis-box", ".radar-ap-section",
    ".devices-overview", ".limits-panel", ".traffic-card", ".panel-box", ".dialog",
    ".air-atc-card", ".air-atc-tab.is-active", ".breakdown-card", ".speed-panel",
    ".stat-box", ".info-box", ".node-item", ".setting-sub-row", ".udp-policy-tip",
    ".air-charge-tip", ".setting-card::before", ".proxy-card::before",
]
PROPS = ["backgroundColor", "backgroundImage", "color", "borderTopColor", "borderRightColor",
         "borderBottomColor", "boxShadow", "backdropFilter"]


def ensure_server():
    try:
        urllib.request.urlopen("http://127.0.0.1:%d/index.html" % PORT, timeout=2)
        return None
    except Exception:
        pass
    p = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT)], cwd=str(ROOT / "ui"),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(30):
        time.sleep(0.3)
        try:
            urllib.request.urlopen("http://127.0.0.1:%d/index.html" % PORT, timeout=2)
            return p
        except Exception:
            continue
    raise RuntimeError("http.server 起不来")


def snap(pg):
    return pg.evaluate(
        """(args) => {
             const [sels, props] = args; const out = {};
             for (const s of sels) {
               const els = document.querySelectorAll(s);
               out[s] = [...els].slice(0, 4).map(el => {
                 const cs = getComputedStyle(el); const o = {};
                 for (const p of props) o[p] = cs[p];
                 const r = el.getBoundingClientRect();
                 o.__rect = [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)];
                 return o;
               });
             }
             return out;
           }""", [SELS, PROPS])


def main():
    ensure_server()
    out = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg.goto("http://127.0.0.1:%d/index.html" % PORT, wait_until="load")
        pg.evaluate("() => { localStorage.setItem('air-theme','light'); }")
        pg.reload(wait_until="load")
        pg.evaluate("() => { const c=document.getElementById('air-bg'); if(c) c.style.display='none'; }")
        time.sleep(1.4)                                    # 等入场动画结束
        # 浅色
        pg.evaluate("() => document.documentElement.removeAttribute('data-theme')")
        time.sleep(0.4)
        out["light"] = snap(pg)
        pg.screenshot(path=str(ROOT / (".tools/_theme_%s_light.png" % TAG)))
        # 深色
        pg.evaluate("() => document.documentElement.setAttribute('data-theme','dark')")
        time.sleep(2.6)                                    # 等 --air-mix(0.55s) 与各元素自带 transition(0.9s) 全部走完
        out["dark"] = snap(pg)
        pg.screenshot(path=str(ROOT / (".tools/_theme_%s_dark.png" % TAG)))
        out["ua"] = pg.evaluate("() => navigator.userAgent")
        b.close()
    p = ROOT / (".tools/_theme_%s.json" % TAG)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写出", p)


if __name__ == "__main__":
    main()
