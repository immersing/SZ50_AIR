# -*- coding: utf-8 -*-
"""跳变检测：并集收缩后，有没有元素由「渐变」退化成「瞬间跳变」。
做法：页面内用 rAF 在过渡第 8 帧（~130ms）精确抓中间态 M，与首态 A / 终态 B 比对：
      A≠B 且 M==B  => 没有过渡、瞬间到位（跳变，问题）
      A≠B 且 M==A  => 该帧还没动（background-image 这类不可插值的离散过渡属正常）
      否则          => 正在渐变（好）
用法： py -3.13 -W ignore .tools/theme_jump_check.py
"""
import json
import time
from collections import Counter

from playwright.sync_api import sync_playwright

PORT = 8099
PROPS = ["backgroundColor", "color", "borderTopColor", "borderBottomColor", "borderLeftColor",
         "borderRightColor", "boxShadow", "backgroundImage"]

GRAB = """(props) => props.map(p => getComputedStyle(window.__e).getPropertyValue(
    p.replace(/[A-Z]/g, m => '-' + m.toLowerCase())))"""

SNAP_ALL = """(props) => {
  window.__elist = [...document.querySelectorAll('*')];
  return window.__elist.map(el => { const s = getComputedStyle(el); return props.map(p => s[p]); });
}"""


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=False, args=["--start-maximized"])
        ctx = b.new_context(no_viewport=True)
        pg = ctx.new_page()
        pg.goto("http://127.0.0.1:%d/index.html" % PORT, wait_until="load")
        pg.evaluate("() => localStorage.setItem('air-theme','light')")
        pg.reload(wait_until="load")
        time.sleep(2.5)

        a = pg.evaluate(SNAP_ALL, PROPS)
        n = len(a)
        # 注册 rAF 采样器：第 8 帧抓中间态
        pg.evaluate("""(props) => {
          window.__mid = null;
          let k = 0;
          const grab = () => {
            if (++k === 8) {
              const out = window.__elist.map(el => { const s = getComputedStyle(el); return props.map(p => s[p]); });
              window.__mid = out;
              return;                       // 只在第 8 帧抓一次
            }
            requestAnimationFrame(grab);
          };
          requestAnimationFrame(grab);
        }""", PROPS)
        pg.click("#theme-toggle-btn")
        time.sleep(1.4)
        bb = pg.evaluate(SNAP_ALL, PROPS)
        mid = pg.evaluate("() => window.__mid")
        if mid is None:
            print("！中间帧没抓到")
            b.close(); return

        jumps = []          # A!=B 且 M==B
        still = []          # A!=B 且 M==A
        ok = 0
        per = Counter()
        for i in range(n):
            for j, p in enumerate(PROPS):
                if a[i][j] == bb[i][j]:
                    continue
                if mid[i][j] == bb[i][j]:
                    jumps.append((i, p)); per[p] += 1
                elif mid[i][j] == a[i][j]:
                    still.append((i, p))
                else:
                    ok += 1
        print("元素总数 %d" % n)
        print("属性值确实变化的 (元素,属性) 组合: %d" % (len(jumps) + len(still) + ok))
        print("  正在渐变（中间态）      : %d" % ok)
        print("  该帧还没动（离散过渡等）: %d" % len(still))
        print("  ⚠ 瞬间到位（=跳变）     : %d" % len(jumps))
        print("\n跳变按属性分布:", dict(per))
        if jumps:
            info = pg.evaluate("""(idxs) => idxs.map(i => { const e = window.__elist[i];
                return e.tagName.toLowerCase() + (typeof e.className === 'string' && e.className ? '.' + e.className.split(' ').slice(0,2).join('.') : ''); })""",
                               [i for i, _ in jumps[:400]])
            print("跳变元素 top20:")
            for k2, v in Counter(info).most_common(20):
                print("   %-40s %5d" % (k2[:40], v))
        b.close()


if __name__ == "__main__":
    main()
