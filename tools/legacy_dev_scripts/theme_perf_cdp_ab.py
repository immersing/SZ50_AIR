# -*- coding: utf-8 -*-
"""CDP 归因对照（稳定指标：TaskDuration / RecalcStyleDuration，取多次中位）。
用法： py -3.13 -W ignore .tools/theme_perf_cdp_ab.py
"""
import statistics
import time

from playwright.sync_api import sync_playwright

PORT = 8099
SEL = "html.air-theme-fading *,html.air-theme-fading *::before,html.air-theme-fading *::after"
CB = "cubic-bezier(.45,.05,.25,1)"
KEEP5 = ",".join("%s .55s %s" % (p, CB) for p in
                 ["background-color", "color", "border-color", "box-shadow", "fill"])

VARIANTS = {
    "full            ": "",
    "keep5_55s       ": SEL + "{transition:%s!important}" % KEEP5,
    "keep5_40s       ": ("html{transition-duration:.4s!important}"
                         + SEL + "{transition:" + ",".join("%s .4s %s" % (p, CB) for p in
                          ["background-color", "color", "border-color", "box-shadow", "fill"]) + "!important}"),
    "keep5_40s_nocanv": ("html{transition-duration:.4s!important}"
                         + SEL + ":not(canvas){transition:" + ",".join("%s .4s %s" % (p, CB) for p in
                          ["background-color", "color", "border-color", "box-shadow", "fill"]) + "!important}"
                         + "html.air-theme-fading canvas{transition:none!important}"),
    "no_fading       ": SEL + "{transition:none!important}",
    "no_htmlvar      ": "html{transition:none!important}",
}
KEYS = ["TaskDuration", "ScriptDuration", "LayoutDuration", "RecalcStyleDuration"]
REP = 3


def dump(sess):
    m = {x["name"]: x["value"] for x in sess.send("Performance.getMetrics")["metrics"]}
    return {k: m.get(k, 0) for k in KEYS}


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=False, args=["--start-maximized"])
        ctx = b.new_context(no_viewport=True)
        pg = ctx.new_page()
        sess = ctx.new_cdp_session(pg)
        sess.send("Performance.enable")
        pg.goto("http://127.0.0.1:%d/index.html" % PORT, wait_until="load")
        pg.evaluate("() => localStorage.setItem('air-theme','light')")
        print("视口:", pg.evaluate("() => [innerWidth, innerHeight]"))
        print("\n%-18s %10s %10s %10s" % ("变体", "Task ms", "Recalc ms", "最差Task"))
        for name, css in VARIANTS.items():
            tasks, recalcs = [], []
            for i in range(REP):
                pg.reload(wait_until="load")
                if css:
                    pg.add_style_tag(content=css)
                time.sleep(1.8)
                a = dump(sess)
                pg.click("#theme-toggle-btn")
                time.sleep(1.3)
                bb = dump(sess)
                tasks.append((bb["TaskDuration"] - a["TaskDuration"]) * 1000)
                recalcs.append((bb["RecalcStyleDuration"] - a["RecalcStyleDuration"]) * 1000)
                time.sleep(0.4)
            print("%-18s %10.0f %10.0f %10.0f" % (name, statistics.median(tasks),
                                                  statistics.median(recalcs), max(tasks)))
        b.close()


if __name__ == "__main__":
    main()
