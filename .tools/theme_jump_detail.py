# -*- coding: utf-8 -*-
"""精确诊断：与帧率无关地抓「点击后 ~120ms」的中间态，并对跳变元素归因
（是否有兜底过渡 = transitionDuration 是否被 .air-theme-fading 的 !important 提到 0.4s）。
用法： py -3.13 -W ignore .tools/theme_jump_detail.py
"""
import time
from collections import Counter

from playwright.sync_api import sync_playwright

PORT = 8099
P = ["backgroundColor", "color", "borderTopColor", "borderBottomColor", "borderLeftColor", "borderRightColor",
     "boxShadow", "backgroundImage"]

SNAP = """(P) => {
  window.__elist = [...document.querySelectorAll('*')];
  window.__snap = () => window.__elist.map(el => {
    const s = getComputedStyle(el);
    const v = P.map(p => s[p]);
    let txt = false;
    for (const c of el.childNodes) { if (c.nodeType === 3 && c.textContent.trim()) { txt = true; break; } }
    v.push(txt ? '1' : '0', s.display, s.visibility, s.opacity,
           s.borderTopWidth, s.borderTopStyle, s.borderBottomWidth, s.borderBottomStyle,
           s.borderLeftWidth, s.borderLeftStyle, s.borderRightWidth, s.borderRightStyle,
           s.transitionProperty, s.transitionDuration);
    return v;
  });
  return window.__snap();
}"""

GRAB_AT = """(ms) => {
  const t0 = performance.now();
  return new Promise(res => {
    const step = () => {
      if (performance.now() - t0 >= ms) { res(window.__snap()); return; }
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });
}"""

IDX = {p: i for i, p in enumerate(P)}
# 索引（见 SNAP 的 push 顺序）: 0-7 值属性, 8 txt, 9 display, 10 visibility, 11 opacity,
# 12..19 border(Top/Bottom/Left/Right)(Width,Style), 20 transitionProperty, 21 transitionDuration
TXT, DISPLAY, VIS, OPA, TPROP, TDUR = 8, 9, 10, 11, 20, 21
BW = {"borderTopColor": (12, 13), "borderBottomColor": (14, 15), "borderLeftColor": (16, 17), "borderRightColor": (18, 19)}


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=False, args=["--start-maximized"])
        ctx = b.new_context(no_viewport=True)
        pg = ctx.new_page()
        pg.goto("http://127.0.0.1:%d/index.html" % PORT, wait_until="load")
        pg.evaluate("() => localStorage.setItem('air-theme','light')")
        pg.reload(wait_until="load")
        time.sleep(2.5)
        a = pg.evaluate(SNAP, P)
        pg.click("#theme-toggle-btn")
        mid = pg.evaluate(GRAB_AT, 110)
        time.sleep(1.4)
        bb = pg.evaluate(SNAP, P)
        b.close()

    n = len(a)
    jumps, still, ok = [], 0, 0
    per = Counter(); dur_hist = Counter()
    for i in range(n):
        if a[i][DISPLAY] == "none" or a[i][VIS] == "hidden" or float(a[i][OPA] or 1) == 0:
            continue
        for p, j in IDX.items():
            if a[i][j] == bb[i][j]:
                continue
            if p in BW:
                w, st = BW[p]
                if a[i][w] in ("0px", "0") or a[i][st] == "none":
                    continue
            elif p == "color" and a[i][TXT] != "1":
                continue
            elif p == "boxShadow" and a[i][j] == "none":
                continue
            if mid[i][j] == bb[i][j]:
                jumps.append(i); per[p] += 1
                dur_hist[a[i][TDUR]] += 1
            elif mid[i][j] == a[i][j]:
                still += 1
            else:
                ok += 1
    print("可见且变化的组合 %d | 渐变 %d | 该帧没动 %d | 跳变 %d" % (len(jumps) + still + ok, ok, still, len(jumps)))
    print("跳变按属性:", dict(per))
    print("跳变元素的 transitionDuration 分布:", dict(dur_hist.most_common(8)))
    # 具体样例
    if jumps:
        idxs = list(dict.fromkeys(jumps))[:8]
        print("\n样例（前 8 个跳变元素）:  A -> M(110ms) -> B")
        for i in idxs:
            print("   idx=%d transDur=%-6s | color %s -> %s -> %s | bg %s -> %s -> %s" % (
                i, a[i][TDUR], a[i][1][:20], mid[i][1][:20], bb[i][1][:20],
                a[i][0][:18], mid[i][0][:18], bb[i][0][:18]))


if __name__ == "__main__":
    main()
