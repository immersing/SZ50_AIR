# -*- coding: utf-8 -*-
"""可见跳变检测：只看「视觉上真的有变化」的属性，判断有没有由渐变退化成跳变。
用法： py -3.13 -W ignore .tools/theme_jump_visible.py
"""
import time
from collections import Counter

from playwright.sync_api import sync_playwright

PORT = 8099
# 值属性 + 决定「是否可见」的辅助属性
SNAP = """() => {
  window.__elist = [...document.querySelectorAll('*')];
  const P = ['backgroundColor','color','borderTopColor','borderBottomColor','borderLeftColor','borderRightColor',
             'boxShadow','backgroundImage','borderTopWidth','borderBottomWidth','borderLeftWidth','borderRightWidth',
             'borderTopStyle','borderBottomStyle','borderLeftStyle','borderRightStyle','display','visibility','opacity'];
  return window.__elist.map((el, i) => {
    const s = getComputedStyle(el);
    const v = P.map(p => s[p]);
    // 直接文本子节点（决定 color 是否可见）
    let txt = false;
    for (const c of el.childNodes) { if (c.nodeType === 3 && c.textContent.trim()) { txt = true; break; } }
    v.push(txt ? '1' : '0');
    return v;
  });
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

        a = pg.evaluate(SNAP)
        pg.evaluate("""() => { window.__mid = null; let k = 0;
          const grab = () => { if (++k === 8) { window.__mid = window.__snap(); return; } requestAnimationFrame(grab); };
          window.__snap = () => window.__elist.map(el => { const s = getComputedStyle(el);
            const P = ['backgroundColor','color','borderTopColor','borderBottomColor','borderLeftColor','borderRightColor',
                       'boxShadow','backgroundImage'];
            return P.map(p => s[p]); });
          requestAnimationFrame(grab); }""")
        pg.click("#theme-toggle-btn")
        time.sleep(1.4)
        bb = pg.evaluate(SNAP)
        mid = pg.evaluate("() => window.__mid")
        b.close()

    IDX = {p: i for i, p in enumerate(
        ["backgroundColor", "color", "borderTopColor", "borderBottomColor", "borderLeftColor", "borderRightColor",
         "boxShadow", "backgroundImage"])}
    W = {"borderTopColor": 8, "borderBottomColor": 9, "borderLeftColor": 10, "borderRightColor": 11}
    S = {"borderTopColor": 12, "borderBottomColor": 13, "borderLeftColor": 14, "borderRightColor": 15}
    DISPLAY, VIS, OPA, TXT = 16, 17, 18, 19
    n = len(a)
    jumps, still, ok = [], 0, 0
    per = Counter()
    for i in range(n):
        if a[i][DISPLAY] == "none" or a[i][VIS] == "hidden" or float(a[i][OPA] or 1) == 0:
            continue
        for p, j in IDX.items():
            if a[i][j] == bb[i][j]:
                continue
            # 可见性过滤
            if p in W:
                if a[i][W[p]] in ("0px", "0") or a[i][S[p]] == "none":
                    continue
            elif p == "color":
                if a[i][TXT] != "1":
                    continue
            elif p == "boxShadow":
                if a[i][j] == "none" and bb[i][j] == "none":
                    continue
            elif p == "backgroundImage":
                pass          # 离散过渡，单独看
            elif p == "backgroundColor":
                pass
            if mid[i][j] == bb[i][j]:
                jumps.append(i); per[p] += 1
            elif mid[i][j] == a[i][j]:
                still += 1
            else:
                ok += 1
    print("可见元素中，确实变化的 (元素,属性) 组合: %d" % (len(jumps) + still + ok))
    print("  正在渐变 : %d" % ok)
    print("  该帧没动 : %d" % still)
    print("  ⚠ 瞬间到位（跳变）: %d" % len(jumps))
    print("  跳变按属性:", dict(per))
    if jumps:
        print("\n（前 20 个跳变元素由下面的 tag 统计体现）")


if __name__ == "__main__":
    main()
