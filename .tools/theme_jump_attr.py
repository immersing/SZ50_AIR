# -*- coding: utf-8 -*-
"""归因：那些「瞬间到位」的元素到底是什么、有没有命中并集选择器、颜色来自哪条规则。
用法： py -3.13 -W ignore .tools/theme_jump_attr.py
"""
import os
import sys
import time

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_theme_fade_union import extract   # noqa: E402

PORT = 8099
P = ["backgroundColor", "color", "borderTopColor", "borderBottomColor", "borderLeftColor",
     "borderRightColor", "boxShadow", "backgroundImage"]
UNION = "html.air-theme-fading :is(%s)" % ",".join(extract())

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

GRAB_AT = """(ms) => { const t0 = performance.now();
  return new Promise(res => { const step = () => {
    if (performance.now() - t0 >= ms) { res(window.__snap()); return; } requestAnimationFrame(step); };
    requestAnimationFrame(step); }); }"""

INFO = """([i, union]) => {
  const el = window.__elist[i];
  const s = getComputedStyle(el);
  const rules = [];
  const walk = (rs, href) => {
    for (const r of rs) {
      if (r.cssRules) { walk(r.cssRules, href); continue; }
      if (!r.selectorText || !r.style) { continue; }
      if (!r.style.color && !r.style.backgroundColor) { continue; }
      let hit = false; try { hit = el.matches(r.selectorText); } catch (e) { continue; }
      if (hit) rules.push([href, r.selectorText.slice(0, 70),
                           (r.style.color || '') + '|' + (r.style.backgroundColor || '')]);
    }
  };
  for (const ss of document.styleSheets) {
    let rs; try { rs = ss.cssRules; } catch (e) { continue; }
    walk(rs, (ss.href || 'inline').split('/').pop());
  }
  return { tag: el.tagName.toLowerCase(), cls: (typeof el.className === 'string' ? el.className : ''),
           id: el.id, parent: el.parentElement ? el.parentElement.tagName.toLowerCase() + '.' +
             (typeof el.parentElement.className === 'string' ? el.parentElement.className.split(' ')[0] : '') : '',
           matchesUnion: (() => { try { return el.matches(union); } catch (e) { return 'ERR:' + e.message; } })(),
           transProp: s.transitionProperty, transDur: s.transitionDuration,
           ownColor: getComputedStyle(el).color,
           rules: rules.slice(-8) };
}"""

TXT, DISPLAY, VIS, OPA, TDUR = 8, 9, 10, 11, 21
BW = {"borderTopColor": (12, 13), "borderBottomColor": (14, 15), "borderLeftColor": (16, 17), "borderRightColor": (18, 19)}
IDX = {p: i for i, p in enumerate(P)}


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=False, args=["--start-maximized"])
        ctx = b.new_context(no_viewport=True)
        pg = ctx.new_page()
        pg.goto("http://127.0.0.1:%d/index.html" % PORT, wait_until="load")
        pg.evaluate("() => localStorage.setItem('air-theme','light')")
        pg.reload(wait_until="load")
        time.sleep(2.5)
        pg.evaluate(SNAP, P)
        a = pg.evaluate("() => window.__snap()")
        pg.click("#theme-toggle-btn")
        mid = pg.evaluate(GRAB_AT, 110)
        time.sleep(1.4)
        bb = pg.evaluate("() => window.__snap()")

        n = len(a)
        jumps = []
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
                    jumps.append((i, p))
        print("瞬间到位组合 %d；去重元素 %d" % (len(jumps), len(set(i for i, _ in jumps))))
        seen = []
        for i, p in jumps:
            if i not in seen:
                seen.append(i)
            if len(seen) >= 6:
                break
        for i in seen:
            info = pg.evaluate(INFO, [i, UNION])
            print("\n--- idx=%d  %s.%s  #%s  父=%s" % (i, info["tag"], info["cls"][:40], info["id"], info["parent"]))
            print("    命中并集: %s | transProp=%s | transDur=%s" % (info["matchesUnion"], info["transProp"][:40], info["transDur"]))
            for href, sel, vals in info["rules"]:
                print("      [%s] %s  =>  %s" % (href, sel, vals[:60]))
            print("      自身 color=%s / A=%s / M=%s / B=%s" % (
                info["ownColor"], a[i][1][:20], mid[i][1][:20], bb[i][1][:20]))
        b.close()


if __name__ == "__main__":
    main()
