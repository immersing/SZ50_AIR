# -*- coding: utf-8 -*-
"""深浅色过渡验证：断言「是逐帧渐变，不是跳变」+ 全屏按钮状态机。
用法： py -3.13 .tools/theme_grad_check.py
前置： 本地 http.server 8099 已起（ui/ 目录）
"""
import json
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PORT = 8099

PROBE = """() => {
  const pick = (s) => { const el = document.querySelector(s); return el ? getComputedStyle(el) : null; };
  const cs = getComputedStyle(document.documentElement);
  const body = getComputedStyle(document.body);
  const card = pick('.stat-card'), sb = pick('.sidebar'), tb = pick('.topbar'), cb = pick('.connection-banner');
  const btn = document.getElementById('fullscreen-toggle-btn');
  return {
    mix: cs.getPropertyValue('--air-mix').trim(),
    fading: document.documentElement.classList.contains('air-theme-fading'),
    theme: document.documentElement.getAttribute('data-theme'),
    bodyBg: body.backgroundColor,
    bodyImg: body.backgroundImage.slice(0, 46),
    cardImg: card ? card.backgroundImage.slice(0, 46) : '',
    cardText: card ? card.color : '',
    sbImg: sb ? sb.backgroundImage.slice(0, 46) : '',
    tbImg: tb ? tb.backgroundImage.slice(0, 46) : '',
    cbImg: cb ? cb.backgroundImage.slice(0, 46) : '',
    setImg: (pick('.setting-card') || {}).backgroundImage ? getComputedStyle(document.querySelector('.setting-card')).backgroundImage.slice(0, 46) : '',
    setImgFull: document.querySelector('.setting-card') ? getComputedStyle(document.querySelector('.setting-card')).backgroundImage : '',
    navColor: (pick('.nav-menu a') || {}).color || '',
    icoBg: (pick('.icon-button') || {}).backgroundColor || '',
    btn: !!btn,
    btnIcon: btn ? btn.querySelector('use').getAttribute('href') : '',
    btnLabel: btn ? btn.getAttribute('aria-label') : '',
  };
}"""


def ensure_server():
    try:
        urllib.request.urlopen("http://127.0.0.1:%d/index.html" % PORT, timeout=2)
    except Exception as e:
        raise SystemExit("请先起本地服务： cd ui && py -3.13 -m http.server 8099  (%s)" % e)


def main():
    ensure_server()
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        pg.on("pageerror", lambda e: errs.append("pageerror: %s" % e))
        pg.goto("http://127.0.0.1:%d/index.html" % PORT, wait_until="load")
        pg.evaluate("() => localStorage.setItem('air-theme','light')")
        pg.reload(wait_until="load")
        pg.evaluate("() => { const c = document.getElementById('air-bg'); if (c) c.style.display = 'none'; }")
        time.sleep(1.2)

        print("== 初始（浅色）==")
        print(json.dumps(pg.evaluate(PROBE), ensure_ascii=False, indent=1))

        # ---- 时间线：点主题按钮，每 ~60ms 采一帧 ----
        print("\n== 点击主题按钮后的时间线（浅 -> 深）==")
        pg.evaluate("""() => {
            window.__tl = [];
            const grab = () => {
              const cs = getComputedStyle(document.documentElement);
              const card = document.querySelector('.stat-card');
              const sb = document.querySelector('.sidebar');
              window.__tl.push({
                t: Math.round(performance.now()),
                mix: cs.getPropertyValue('--air-mix').trim(),
                fading: document.documentElement.classList.contains('air-theme-fading'),
                body: getComputedStyle(document.body).backgroundColor,
                card: card ? getComputedStyle(card).backgroundImage.slice(0, 40) : '',
                sb: sb ? getComputedStyle(sb).backgroundImage.slice(0, 40) : '',
                setting: document.querySelector('.setting-card') ? getComputedStyle(document.querySelector('.setting-card')).backgroundImage.slice(0, 40) : '',
              });
            };
            window.__grab = grab;
        }""")
        pg.evaluate("() => { window.__i = setInterval(window.__grab, 55); }")
        pg.click("#theme-toggle-btn")
        time.sleep(1.1)
        pg.evaluate("() => clearInterval(window.__i)")
        tl = pg.evaluate("() => window.__tl")
        t0 = tl[0]["t"]
        for s in tl:
            print("  +%4dms mix=%-7s body=%-22s stat=%s | set=%s"
                  % (s["t"] - t0, s["mix"], s["body"], s["card"], s.get("setting", "")))

        # ---- 判定 ----
        mixes = [float(s["mix"]) for s in tl if s["mix"] not in ("", None)]
        mids = [m for m in mixes if 0.02 < m < 0.98]
        set_variants = len({s.get("setting") for s in tl if s.get("setting")})
        card_variants = len({s["card"] for s in tl if s["card"]})
        sb_variants = len({s["sb"] for s in tl if s["sb"]})
        body_variants = len({s["body"] for s in tl})
        print("\n-- 判定 --")
        print("  --air-mix 中间值帧数 : %d （>0 表示变量在插值）" % len(mids))
        print("  卡片渐变不同帧数     : %d （>2 表示渐变逐帧变化）" % card_variants)
        print("  侧栏渐变不同帧数     : %d" % sb_variants)
        print("  .setting-card 帧数   : %d （分页卡片，本轮新做的 color-mix）" % set_variants)
        print("  body 底色不同帧数    : %d" % body_variants)
        print("  fading 类在过渡中出现 : %s" % any(s["fading"] for s in tl))

        print("\n== 深色稳定后 ==")
        time.sleep(0.4)
        print(json.dumps(pg.evaluate(PROBE), ensure_ascii=False, indent=1))

        # ---- 全屏按钮状态机（headless 下 requestFullscreen 会失败，但按钮与提示应正常）----
        print("\n== 全屏按钮 ==")
        print("  初始:", pg.evaluate("() => { const b=document.getElementById('fullscreen-toggle-btn'); return b.getAttribute('aria-label') + ' / ' + b.querySelector('use').getAttribute('href'); }"))
        pg.click("#fullscreen-toggle-btn")
        time.sleep(0.5)
        print("  点击后:", pg.evaluate("() => { const b=document.getElementById('fullscreen-toggle-btn'); return b.getAttribute('aria-label') + ' / ' + b.querySelector('use').getAttribute('href'); }"))
        print("  提示元素:", pg.evaluate("() => { const h=document.getElementById('air-egg-hint'); return h ? h.textContent : '(无)'; }"))

        # ---- 切换回浅色（顺带测反向过渡）----
        pg.click("#theme-toggle-btn")
        time.sleep(1.1)
        print("\n== 切回浅色后 ==")
        print(json.dumps(pg.evaluate(PROBE), ensure_ascii=False, indent=1))

        # ---- 窄屏是否横向溢出 ----
        for w in (1440, 900, 600, 380):
            pg.set_viewport_size({"width": w, "height": 800})
            time.sleep(0.25)
            ov = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            fit = pg.evaluate("() => { const t=document.querySelector('.toolbar').getBoundingClientRect(); return Math.round(t.right) + ' <= ' + window.innerWidth; }")
            print("  视口 %4dpx: 横向溢出 %d px, toolbar 右边界 %s" % (w, ov, fit))

        b.close()
    print("\n== JS 错误 ==")
    print("\n".join(errs) if errs else "  （无）")


if __name__ == "__main__":
    main()
