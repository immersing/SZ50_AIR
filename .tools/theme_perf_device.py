# -*- coding: utf-8 -*-
"""真机（192.168.0.1:18080）复测：深浅色切换的帧率 / longtask / DOM 规模。
用法： py -3.13 -W ignore .tools/theme_perf_device.py
"""
import json
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
ADB = str(ROOT / "原始工具/SZ50_AIR一键破解/adb.exe")
BASE = "http://192.168.0.1:18080"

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
STOP = "() => { const P = window.__perf; cancelAnimationFrame(P._raf); return { f: P.frames, l: P.long }; }"


def report(tag, r):
    f = (r["f"][1:] or r["f"])
    dur = sum(f)
    n = len(f)
    print("-- %s --" % tag)
    print("   %d 帧 / %.0fms => 平均 %.1f fps ; 最长帧 %.0fms ; >32ms %d 帧 ; >50ms %d 帧"
          % (n, dur, n / dur * 1000 if dur else 0, max(f) if f else 0,
             sum(1 for x in f if x > 32), sum(1 for x in f if x > 50)))
    print("   longtask %d 个 / 共 %d ms" % (len(r["l"]), sum(r["l"])))


def main():
    creds = json.loads(subprocess.run([ADB, "shell", "cat /home/root/admin-auth/credentials.json"],
                                      capture_output=True, text=True).stdout)
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=False, args=["--start-maximized"])
        ctx = b.new_context(no_viewport=True,
                            http_credentials={"username": creds["username"], "password": creds["password"]})
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE + "/index.html", wait_until="load", timeout=40000)
        if "air-login" in pg.url:
            pg.fill("input[type=text], input[name*=user], #username", creds["username"])
            pg.fill("input[type=password], #password", creds["password"])
            pg.click("button[type=submit], form button, .login-btn")
            time.sleep(3)
        pg.goto(BASE + "/index.html", wait_until="load", timeout=40000)
        pg.evaluate("() => localStorage.setItem('air-theme','light')")
        pg.reload(wait_until="load")
        time.sleep(3.0)
        print("视口 %s ; DOM 元素 %d ; air-dark.css 版本 %s" % (
            pg.evaluate("() => [innerWidth, innerHeight]"),
            pg.evaluate("() => document.querySelectorAll('*').length"),
            pg.evaluate("() => (document.querySelector('link[href*=air-dark]')||{}).href || '?'")))

        pg.evaluate(HOOK); time.sleep(1.4)
        report("静止基线", pg.evaluate(STOP))

        pg.evaluate(HOOK); time.sleep(0.35)
        pg.click("#theme-toggle-btn"); time.sleep(1.6)
        report("切到深色", pg.evaluate(STOP))

        time.sleep(0.4)
        pg.evaluate(HOOK); time.sleep(0.35)
        pg.click("#theme-toggle-btn"); time.sleep(1.6)
        report("切回浅色", pg.evaluate(STOP))

        print("\nJS 错误:", "\n".join(errs) if errs else "（无）")
        b.close()


if __name__ == "__main__":
    main()
