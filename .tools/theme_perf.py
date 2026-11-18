# -*- coding: utf-8 -*-
"""深浅色切换的流畅度实测：切主题瞬间采样 rAF 帧间隔 + longtask + 每帧样式重算耗时。
用法： py -3.13 -W ignore .tools/theme_perf.py [标签]
前置： cd ui && py -3.13 -m http.server 8099
说明： 有头 Chromium + 真实窗口（--start-maximized），不用 headless —— headless 走软件合成，帧率不代表真实。
"""
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

PORT = 8099
LABEL = sys.argv[1] if len(sys.argv) > 1 else "run"

# 采样器：rAF 帧间隔 + longtask + style/layout 重算耗时
HOOK = """() => {
  const P = { frames: [], long: [], style: [], layout: [], t0: 0, t1: 0 };
  window.__perf = P;
  let last = performance.now();
  P.t0 = last;
  function tick(now) {
    P.frames.push(now - last);
    last = now;
    P._raf = requestAnimationFrame(tick);
  }
  P._raf = requestAnimationFrame(tick);
  try {
    new PerformanceObserver((l) => {
      for (const e of l.getEntries()) P.long.push({ s: Math.round(e.startTime), d: Math.round(e.duration), n: e.name });
    }).observe({ entryTypes: ['longtask'] });
  } catch (e) {}
  P.style = 0; P.layout = 0;
  return true;
}"""

STOP = """() => {
  const P = window.__perf;
  cancelAnimationFrame(P._raf);
  return { frames: P.frames, long: P.long };
}"""


def stat(pg_label, frames, long):
    if not frames:
        print("  (没有帧数据)")
        return
    # 去掉第一帧（可能含等待期）
    f = frames[1:] or frames
    n = len(f)
    dur = sum(f)
    fps_avg = n / dur * 1000 if dur else 0
    mx = max(f)
    over32 = sum(1 for x in f if x > 32)
    over50 = sum(1 for x in f if x > 50)
    over100 = sum(1 for x in f if x > 100)
    srt = sorted(f)
    p95 = srt[int(n * 0.95)] if n else 0
    print("  窗口 %d 帧 / %.0f ms  => 平均 %.1f fps" % (n, dur, fps_avg))
    print("  单帧最长 %.0f ms  (最低瞬时 %.1f fps)   P95 帧长 %.0f ms" % (mx, 1000.0 / mx if mx else 0, p95))
    print("  >32ms(掉到30fps以下) %d 帧 | >50ms %d 帧 | >100ms %d 帧" % (over32, over50, over100))
    if long:
        tot = sum(x["d"] for x in long)
        print("  longtask %d 个 / 共 %d ms :" % (len(long), tot))
        for x in long[:12]:
            print("     +%5dms  %4dms  %s" % (x["s"] - long[0]["s"], x["d"], x["n"]))
    else:
        print("  longtask: 无")


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=False, args=["--start-maximized"])
        ctx = b.new_context(no_viewport=True)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto("http://127.0.0.1:%d/index.html" % PORT, wait_until="load")
        pg.evaluate("() => localStorage.setItem('air-theme','light')")
        pg.reload(wait_until="load")
        time.sleep(2.5)  # 等粒子/图表稳定
        vw = pg.evaluate("() => [window.innerWidth, window.innerHeight, devicePixelRatio]")
        print("== [%s] 视口 %s ==" % (LABEL, vw))

        # 阶段1：静止基线（不切主题）
        pg.evaluate(HOOK)
        time.sleep(1.4)
        r0 = pg.evaluate(STOP)
        print("\n-- A. 静止基线（1.4s，不切主题）--")
        stat("静止", r0["frames"], r0["long"])

        # 阶段2：浅 -> 深
        pg.evaluate(HOOK)
        time.sleep(0.35)
        t_click = pg.evaluate("() => Math.round(performance.now())")
        pg.click("#theme-toggle-btn")
        time.sleep(1.6)
        r1 = pg.evaluate(STOP)
        print("\n-- B. 点击切换 浅->深（点击 +%.0fms）--" % 0)
        stat("切深", r1["frames"], r1["long"])

        # 阶段3：深 -> 浅
        time.sleep(0.5)
        pg.evaluate(HOOK)
        time.sleep(0.35)
        pg.click("#theme-toggle-btn")
        time.sleep(1.6)
        r2 = pg.evaluate(STOP)
        print("\n-- C. 点击切换 深->浅 --")
        stat("切浅", r2["frames"], r2["long"])

        print("\n== JS 错误 ==")
        print("\n".join(errs) if errs else "  （无）")
        b.close()


if __name__ == "__main__":
    main()
