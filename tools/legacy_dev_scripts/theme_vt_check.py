# -*- coding: utf-8 -*-
"""View Transitions 版深浅色切换的行为验收 + 中途帧截图。
用法： py -3.13 -W ignore .tools/theme_vt_check.py
"""
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

PORT = 8099
OUT = Path(__file__).resolve().parent

PROBE = """() => {
  const el = document.documentElement;
  const anims = document.getAnimations().map(a => (a.effect && a.effect.pseudoElement) || '(none)');
  return {
    instant: el.classList.contains('air-theme-instant'),
    fading: el.classList.contains('air-theme-fading'),
    theme: el.getAttribute('data-theme') || 'light',
    stored: localStorage.getItem('air-theme'),
    vtAnims: anims.filter(x => x.indexOf('view-transition') >= 0),
    animTotal: anims.length,
  };
}"""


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
        time.sleep(2.5)

        print("① 环境")
        print("   startViewTransition 存在:", pg.evaluate("() => typeof document.startViewTransition === 'function'"))
        print("   初始:", pg.evaluate(PROBE))

        print("\n② 点一次（浅 -> 深），过渡中途探针")
        pg.click("#theme-toggle-btn")
        time.sleep(0.12)
        mid = pg.evaluate(PROBE)
        print("   中途:", mid)
        pg.screenshot(path=str(OUT / "_vt_mid_light_to_dark.png"))
        time.sleep(1.0)
        after = pg.evaluate(PROBE)
        print("   收尾:", after)
        print("   → 中途有 view-transition 动画: %s ; instant 类中途在/收尾摘: %s / %s"
              % (bool(mid["vtAnims"]), mid["instant"], after["instant"]))
        print("   → 终态 theme=%s / localStorage=%s" % (after["theme"], after["stored"]))

        print("\n③ 过渡途中连点两次（应不报错、最终回到浅色）")
        pg.click("#theme-toggle-btn")
        time.sleep(0.10)
        pg.click("#theme-toggle-btn")
        time.sleep(1.2)
        st = pg.evaluate(PROBE)
        print("   连点后:", st)

        print("\n④ 反向（当前状态 -> 另一个），并抓中途帧")
        pg.click("#theme-toggle-btn")
        time.sleep(0.15)
        pg.screenshot(path=str(OUT / "_vt_mid_dark_to_light.png"))
        time.sleep(1.0)
        print("   收尾:", pg.evaluate(PROBE))

        print("\n⑤ 减少动效偏好（应回退到逐帧插值那条路）")
        ctx2 = b.new_context(no_viewport=True, reduced_motion="reduce")
        pg2 = ctx2.new_page()
        errs2 = []
        pg2.on("pageerror", lambda e: errs2.append(str(e)))
        pg2.goto("http://127.0.0.1:%d/index.html" % PORT, wait_until="load")
        pg2.evaluate("() => localStorage.setItem('air-theme','light')")
        pg2.reload(wait_until="load")
        time.sleep(2.0)
        pg2.click("#theme-toggle-btn")
        time.sleep(0.10)
        print("   中途:", pg2.evaluate(PROBE), "(fading=True 表示走了回退路径)")
        time.sleep(1.0)
        print("   收尾:", pg2.evaluate(PROBE))

        print("\nJS 错误:", "\n".join(errs + errs2) if (errs or errs2) else "（无）")
        print("截图:", OUT / "_vt_mid_light_to_dark.png", OUT / "_vt_mid_dark_to_light.png")
        b.close()


if __name__ == "__main__":
    main()
