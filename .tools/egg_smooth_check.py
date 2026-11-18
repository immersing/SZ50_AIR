# -*- coding: utf-8 -*-
"""过渡平滑性验收（时序采样）：
① 进入：原有粒子的颜色/半径完全不变、位置连续；碎星分批浮现（数量递增）；夜色平滑压暗；控件同时淡出。
② 退出：碎星先淡出消失 → 背景退净后控件才淡入（main-content opacity 在这之前保持 0）。
③ 全程无页面刷新、无导航、无 JS 报错。
跑法：先起 `py -3.13 -m http.server 8099 --directory ui`。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
R = {}


def snap(page):
    return page.evaluate("""() => {
        const st = __airBgState();
        const cv = document.getElementById('air-bg');
        const g = cv.getContext('2d');
        // 取画布左上角一小块的平均亮度，用来观察夜色是否连续压暗
        let luma = null;
        try {
            const d = g.getImageData(0, 0, 160, 90).data;
            let s = 0; for (let i = 0; i < d.length; i += 4) { s += (d[i] + d[i+1] + d[i+2]) / 3; }
            luma = Math.round(s / (d.length / 4));
        } catch (e) { luma = -1; }
        return {
            fade: st.fade, phase: st.phase, particles: st.particles,
            eggStars: st.eggStars, pending: st.eggStarsPending, meteors: st.meteors,
            mainOpacity: +getComputedStyle(document.querySelector('.main-content')).opacity,
            theme: document.documentElement.getAttribute('data-theme') || '',
            canvasLuma: luma,
            sample: st.sample,
        };
    }""")


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs, navs = [], []
    page.on("pageerror", lambda e: errs.append(str(e)[:140]))
    page.on("framenavigated", lambda f: navs.append(f.url) if f == page.main_frame else None)
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)

    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)

    R["0_进入前"] = snap(page)

    page.click("#brand-star")
    tin = []
    for _ in range(15):
        page.wait_for_timeout(200)
        tin.append(snap(page))
    R["进入时序_每200ms"] = [{k: t[k] for k in ("fade", "theme", "eggStars", "pending", "particles", "mainOpacity", "canvasLuma")} for t in tin]

    first, last = R["0_进入前"]["sample"], tin[-1]["sample"]
    R["原有粒子_半径是否不变"] = all(abs(a["r"] - b["r"]) < 1e-9 for a, b in zip(first, last))
    R["原有粒子_颜色是否不变"] = all(a["color"] == b["color"] for a, b in zip(first, last))
    R["原有粒子_位移(3秒)"] = [round(((b["x"]-a["x"])**2 + (b["y"]-a["y"])**2) ** 0.5, 1) for a, b in zip(first, last)]

    page.wait_for_timeout(1200)
    R["进入稳定后"] = {k: v for k, v in snap(page).items() if k != "sample"}

    # ---- 退出时序 ----
    page.click("#brand-star")
    tout = []
    for _ in range(17):
        page.wait_for_timeout(200)
        tout.append(snap(page))
    R["退出时序_每200ms"] = [{k: t[k] for k in ("fade", "phase", "theme", "eggStars", "particles", "mainOpacity", "canvasLuma")} for t in tout]

    R["导航事件数(应为0)"] = len(navs)
    R["报错"] = errs[:5]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1)[:6000])
