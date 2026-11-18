# -*- coding: utf-8 -*-
"""归因对照：切主题卡顿到底是哪一部分造成的。
变体（每次 reload 后注入 override 再切主题）：
  full        = 现状（变量插值 + 全元素兜底 transition）
  no_fading   = 关掉兜底（只留 --air-mix / 变量路径）
  no_htmlvar  = 关掉 html 上的变量过渡（只留兜底）
  slim        = 兜底只留 background-color/color/border-color/fill/stroke/opacity
  no_shadow   = 兜底去掉 box-shadow
  no_backdrop = 兜底去掉 backdrop-filter
  no_bgimg    = 兜底去掉 background-image
用法： py -3.13 -W ignore .tools/theme_perf_ab.py
"""
import time

from playwright.sync_api import sync_playwright

PORT = 8099
SEL = "html.air-theme-fading *,html.air-theme-fading *::before,html.air-theme-fading *::after"

VARIANTS = {
    "full": "",
    "no_fading": SEL + "{transition:none!important}",
    "no_htmlvar": "html{transition:none!important}",
    "slim": SEL + "{transition:background-color .55s,color .55s,border-color .55s,fill .55s,stroke .55s,opacity .55s!important}",
    "no_shadow": SEL + "{transition:background-color .55s,background-image .55s,color .55s,border-color .55s,outline-color .55s,text-shadow .55s,fill .55s,stroke .55s,opacity .55s,backdrop-filter .55s,-webkit-backdrop-filter .55s!important}",
    "no_backdrop": SEL + "{transition:background-color .55s,background-image .55s,color .55s,border-color .55s,outline-color .55s,box-shadow .55s,text-shadow .55s,fill .55s,stroke .55s,opacity .55s!important}",
    "no_bgimg": SEL + "{transition:background-color .55s,color .55s,border-color .55s,outline-color .55s,box-shadow .55s,text-shadow .55s,fill .55s,stroke .55s,opacity .55s,backdrop-filter .55s,-webkit-backdrop-filter .55s!important}",
}

HOOK = """() => {
  const P = { frames: [], long: [] };
  window.__perf = P;
  let last = performance.now();
  function tick(now) { P.frames.push(now - last); last = now; P._raf = requestAnimationFrame(tick); }
  P._raf = requestAnimationFrame(tick);
  try { new PerformanceObserver((l) => { for (const e of l.getEntries()) P.long.push(Math.round(e.duration)); })
        .observe({ entryTypes: ['longtask'] }); } catch (e) {}
  return true;
}"""
STOP = "() => { const P = window.__perf; cancelAnimationFrame(P._raf); return { frames: P.frames, long: P.long }; }"


def run(pg, css):
    pg.reload(wait_until="load")
    if css:
        pg.add_style_tag(content=css)
    time.sleep(1.8)
    pg.evaluate(HOOK)
    time.sleep(0.3)
    pg.click("#theme-toggle-btn")
    time.sleep(1.5)
    r = pg.evaluate(STOP)
    f = (r["frames"][1:] or r["frames"])
    n = len(f); dur = sum(f)
    long = r["long"]
    return {
        "fps": n / dur * 1000 if dur else 0,
        "max_frame": max(f) if f else 0,
        "over32": sum(1 for x in f if x > 32),
        "long_n": len(long), "long_ms": sum(long),
        "long_max": max(long) if long else 0,
    }


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=False, args=["--start-maximized"])
        ctx = b.new_context(no_viewport=True)
        pg = ctx.new_page()
        pg.goto("http://127.0.0.1:%d/index.html" % PORT, wait_until="load")
        pg.evaluate("() => localStorage.setItem('air-theme','light')")
        print("视口:", pg.evaluate("() => [innerWidth, innerHeight, devicePixelRatio]"))
        print("\n%-13s %8s %9s %7s %7s %10s" % ("变体", "平均fps", "最长帧ms", ">32ms", "long数", "long总ms"))
        base = None
        for name, css in VARIANTS.items():
            r = run(pg, css)
            if base is None:
                base = r["long_ms"]
            print("%-13s %8.1f %9.0f %7d %7d %10d   (long -%d%%)" % (
                name, r["fps"], r["max_frame"], r["over32"], r["long_n"], r["long_ms"],
                round((1 - r["long_ms"] / base) * 100) if base else 0))
        b.close()


if __name__ == "__main__":
    main()
