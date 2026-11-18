# -*- coding: utf-8 -*-
"""干净判据：谁失去了「兜底过渡」、且它的颜色真的会变（= 会看见跳变）。
做法：切换瞬间（.air-theme-fading 在时）读每个元素的 transitionDuration：
      >=0.4s => 被兜底覆盖（渐变）；否则 => 只有自带过渡或没有过渡。
      再与「A != B 的可见变化属性」取交集，就是真正会跳的元素集合。
用法： py -3.13 -W ignore .tools/theme_fade_coverage.py
"""
import os
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_theme_fade_union import extract   # noqa: E402

from playwright.sync_api import sync_playwright

PORT = 8099
P = ["backgroundColor", "color", "borderTopColor", "borderBottomColor", "borderLeftColor",
     "borderRightColor", "boxShadow", "backgroundImage"]

MEASURE = """(P) => {
  window.__elist = [...document.querySelectorAll('*')];
  window.__vals = () => window.__elist.map(el => {
    const s = getComputedStyle(el);
    const v = P.map(p => s[p]);
    let txt = false;
    for (const c of el.childNodes) { if (c.nodeType === 3 && c.textContent.trim()) { txt = true; break; } }
    v.push(txt ? '1' : '0', s.display, s.visibility, s.opacity,
           s.borderTopWidth, s.borderTopStyle, s.borderBottomWidth, s.borderBottomStyle,
           s.borderLeftWidth, s.borderLeftStyle, s.borderRightWidth, s.borderRightStyle,
           s.transitionDuration);
    return v;
  });
  window.__dur = () => window.__elist.map(el => {
    const s = getComputedStyle(el);
    return [s.transitionDuration, s.transitionProperty.slice(0, 40), s.color];
  });
  return window.__vals();
}"""

INFO = """([i, union]) => {
  const el = window.__elist[i];
  const s = getComputedStyle(el);
  const walk = (rs, href, out) => { for (const r of rs) {
      if (r.cssRules) { walk(r.cssRules, href, out); continue; }
      if (!r.selectorText || !r.style) continue;
      if (!r.style.color && !r.style.backgroundColor) continue;
      let hit = false; try { hit = el.matches(r.selectorText); } catch (e) { continue; }
      if (hit) out.push([href, r.selectorText.slice(0, 60)]);
    } };
  const rules = [];
  for (const ss of document.styleSheets) { let rs; try { rs = ss.cssRules; } catch (e) { continue; }
    walk(rs, (ss.href || 'inline').split('/').pop(), rules); }
  return { tag: el.tagName.toLowerCase(), cls: (typeof el.className === 'string' ? el.className.slice(0, 40) : ''),
           matchesUnion: (() => { try { return el.matches(union); } catch (e) { return 'ERR'; } })(),
           transDur: s.transitionDuration.slice(0, 30),
           parentCls: el.parentElement ? (typeof el.parentElement.className === 'string' ? el.parentElement.className.slice(0, 30) : '') : '',
           parentDur: el.parentElement ? getComputedStyle(el.parentElement).transitionDuration.slice(0, 24) : '',
           rules: rules.slice(-6) };
}"""
TXT, DISPLAY, VIS, OPA, TDUR = 8, 9, 10, 11, 20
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
        a = pg.evaluate(MEASURE, P)
        pg.click("#theme-toggle-btn")
        dur = pg.evaluate("() => window.__dur()")          # 切换瞬间读，此时兜底规则生效
        time.sleep(1.3)
        bb = pg.evaluate("() => window.__vals()")

        n = len(a)
        covered = 0
        vis_count = 0
        changed_covered = 0
        changed_uncovered = []
        per = Counter()
        for i in range(n):
            if a[i][DISPLAY] == "none" or a[i][VIS] == "hidden" or float(a[i][OPA] or 1) == 0:
                continue
            vis_count += 1
            dvals = [x.strip() for x in (dur[i][0] or "").split(",")]
            has_fade = any(float(x.replace("s", "") or 0) >= 0.4 for x in dvals)
            if has_fade:
                covered += 1
            for p, j in IDX.items():
                if a[i][j] == bb[i][j] or bb[i][j] == "":
                    continue
                if p in BW:
                    w, st = BW[p]
                    if a[i][w] in ("0px", "0") or a[i][st] == "none":
                        continue
                elif p == "color" and a[i][TXT] != "1":
                    continue
                elif p == "boxShadow" and a[i][j] == "none":
                    continue
                if has_fade:
                    changed_covered += 1
                else:
                    changed_uncovered.append(i); per[p] += 1
        print("可见元素 %d ；被兜底过渡覆盖 %d (%.0f%%)" % (vis_count, covered, 100.0 * covered / max(vis_count, 1)))
        print("会变化的 (元素,属性) 中被覆盖: %d" % changed_covered)
        print("会变化但没有兜底过渡（=会跳）: %d  去重元素 %d" % (len(changed_uncovered), len(set(changed_uncovered))))
        print("  按属性:", dict(per))
        union = ":is(%s)" % ",".join(extract())
        print("\n=== 抽查前 6 个「会跳」元素 ===")
        for i in list(dict.fromkeys(changed_uncovered))[:6]:
            inf = pg.evaluate(INFO, [i, union])
            print("  %s.%s  父=%s | 命中并集=%s | 自身dur=%s / 父dur=%s" % (
                inf["tag"], inf["cls"], inf["parentCls"], inf["matchesUnion"], inf["transDur"], inf["parentDur"]))
            for href, sel in inf["rules"]:
                print("        [%s] %s" % (href, sel))
        if changed_uncovered:
            ids = list(dict.fromkeys(changed_uncovered))[:400]
            info = pg.evaluate("""(idxs) => idxs.map(i => { const e = window.__elist[i];
              return e.tagName.toLowerCase() + (typeof e.className === 'string' && e.className ? '.' + e.className.split(' ').slice(0,2).join('.') : '')
                + (e.parentElement ? ' < ' + e.parentElement.tagName.toLowerCase() + '.' + (typeof e.parentElement.className === 'string' ? e.parentElement.className.split(' ')[0] : '') : ''); })""", ids)
            print("  会跳的元素 top25:")
            for k, v in Counter(info).most_common(25):
                print("     %-52s %4d" % (k[:52], v))
        b.close()


if __name__ == "__main__":
    main()
