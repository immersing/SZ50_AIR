# -*- coding: utf-8 -*-
"""CDP 精确归因：切主题前后各阶段耗时（RecalcStyle / Layout / Script / Task）+ DOM 规模。
用法： py -3.13 -W ignore .tools/theme_perf_cdp.py [标签] [重复次数]
"""
import sys
import time

from playwright.sync_api import sync_playwright

PORT = 8099
LABEL = sys.argv[1] if len(sys.argv) > 1 else "run"
REP = int(sys.argv[2]) if len(sys.argv) > 2 else 2

KEYS = ["TaskDuration", "ScriptDuration", "LayoutDuration", "RecalcStyleDuration",
        "RecalcStyleCount", "LayoutCount", "Nodes", "Documents", "JSHeapUsedSize", "Frames"]


def metrics(sess):
    m = {x["name"]: x["value"] for x in sess.send("Performance.getMetrics")["metrics"]}
    return {k: m.get(k) for k in KEYS}


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=False, args=["--start-maximized"])
        ctx = b.new_context(no_viewport=True)
        pg = ctx.new_page()
        sess = ctx.new_cdp_session(pg)
        sess.send("Performance.enable")
        pg.goto("http://127.0.0.1:%d/index.html" % PORT, wait_until="load")
        pg.evaluate("() => localStorage.setItem('air-theme','light')")
        pg.reload(wait_until="load")
        time.sleep(2.5)
        print("== [%s] 视口 %s ==" % (LABEL, pg.evaluate("() => [innerWidth, innerHeight, devicePixelRatio]")))
        print("DOM 元素总数:", pg.evaluate("() => document.querySelectorAll('*').length"))
        print("带 backdrop-filter 的元素:", pg.evaluate(
            "() => [...document.querySelectorAll('*')].filter(e => { const s=getComputedStyle(e); return s.backdropFilter && s.backdropFilter!=='none'; }).length"))
        print("带 box-shadow 的元素:", pg.evaluate(
            "() => [...document.querySelectorAll('*')].filter(e => getComputedStyle(e).boxShadow !== 'none').length"))
        print("带 background-image 的元素:", pg.evaluate(
            "() => [...document.querySelectorAll('*')].filter(e => getComputedStyle(e).backgroundImage !== 'none').length"))

        acc = {}
        for i in range(REP):
            a = metrics(sess)
            pg.click("#theme-toggle-btn")
            time.sleep(1.3)
            bb = metrics(sess)
            d = {k: (bb[k] - a[k]) for k in KEYS}
            for k in KEYS:
                acc[k] = acc.get(k, 0) + d[k]
            print("  第%d次: Task %.0fms | Script %.0fms | RecalcStyle %.0fms (%d次) | Layout %.0fms (%d次)"
                  % (i + 1, d["TaskDuration"] * 1000, d["ScriptDuration"] * 1000,
                     d["RecalcStyleDuration"] * 1000, d["RecalcStyleCount"],
                     d["LayoutDuration"] * 1000, d["LayoutCount"]))
            time.sleep(0.6)

        print("\n-- 平均（%d 次切换）--" % REP)
        for k in KEYS:
            v = acc[k] / REP
            if k in ("TaskDuration", "ScriptDuration", "LayoutDuration", "RecalcStyleDuration"):
                print("  %-22s %8.1f ms" % (k, v * 1000))
            elif k == "JSHeapUsedSize":
                print("  %-22s %8.1f MB" % (k, v / 1024 / 1024))
            elif k in ("RecalcStyleCount", "LayoutCount", "Nodes", "Documents", "Frames"):
                print("  %-22s %8.0f" % (k, v))
        b.close()


if __name__ == "__main__":
    main()
