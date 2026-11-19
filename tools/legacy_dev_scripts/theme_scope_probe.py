# -*- coding: utf-8 -*-
"""诊断：切主题时到底哪些元素、哪些属性真的在变（决定兜底 transition 该覆盖什么）。
用法： py -3.13 -W ignore .tools/theme_scope_probe.py
"""
import json
import time
from collections import Counter

from playwright.sync_api import sync_playwright

PORT = 8099
PROPS = ["backgroundColor", "color", "borderTopColor", "borderBottomColor", "borderLeftColor",
         "borderRightColor", "boxShadow", "backgroundImage", "opacity", "backdropFilter",
         "textShadow", "fill", "stroke", "outlineColor"]

SNAP = """(props) => {
  const els = [...document.querySelectorAll('*')];
  const out = els.map(e => { const s = getComputedStyle(e); return props.map(p => s[p]); });
  window.__els = els;
  return out;
}"""


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=False, args=["--start-maximized"])
        ctx = b.new_context(no_viewport=True)
        pg = ctx.new_page()
        pg.goto("http://127.0.0.1:%d/index.html" % PORT, wait_until="load")
        pg.evaluate("() => localStorage.setItem('air-theme','light')")
        pg.reload(wait_until="load")
        time.sleep(2.2)

        a = pg.evaluate(SNAP, PROPS)
        n = len(a)
        pg.click("#theme-toggle-btn")
        time.sleep(1.4)
        bb = pg.evaluate(SNAP, PROPS)

        per = Counter()
        changed_idx = []
        for i in range(n):
            hit = [PROPS[j] for j in range(len(PROPS)) if a[i][j] != bb[i][j]]
            if hit:
                changed_idx.append(i)
                for k in hit:
                    per[k] += 1
        print("DOM 元素总数: %d ；切换后 computed 值有变化的元素: %d (%.0f%%)" % (n, len(changed_idx), 100.0 * len(changed_idx) / n))
        print("\n-- 各属性变化的元素数 --")
        for k in PROPS:
            print("  %-18s %5d" % (k, per[k]))

        # 变化/未变化元素的形态
        info = pg.evaluate("""(idxs) => idxs.map(i => { const e = window.__els[i];
            return { t: e.tagName.toLowerCase(), c: (e.className && typeof e.className === 'string') ? e.className.split(' ').slice(0,3).join('.') : '' }; })""", changed_idx)
        print("\n-- 会变的元素 tag 分布 --")
        for t, c in Counter(x["t"] for x in info).most_common(15):
            print("  %-10s %5d" % (t, c))
        print("\n-- 会变的元素 class top 25 --")
        for c, k in Counter(x["c"] for x in info if x["c"]).most_common(25):
            print("  %-42s %5d" % (c[:42], k))

        # 不变的元素 tag 分布（看看能不能整体排除）
        un_idx = [i for i in range(n) if i not in set(changed_idx)]
        uinfo = pg.evaluate("""(idxs) => idxs.map(i => { const e = window.__els[i];
            return { t: e.tagName.toLowerCase(), c: (e.className && typeof e.className === 'string') ? e.className.split(' ').slice(0,2).join('.') : '' }; })""", un_idx)
        print("\n-- 不变的元素 tag 分布（前 15）--")
        for t, c in Counter(x["t"] for x in uinfo).most_common(15):
            print("  %-10s %5d" % (t, c))
        b.close()


if __name__ == "__main__":
    main()
