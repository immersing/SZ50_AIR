# -*- coding: utf-8 -*-
"""星夜彩蛋（air-egg）本地实测：点击星星 → 控件淡出 + 夜间模式 + 全屏；再点 → 复原。
跑法：先 `py -3.13 -m http.server 8099 --directory ui`，再 `py -3.13 .tools/egg_test.py`。
输出三态截图与关键计算样式/像素统计。"""
import json
from PIL import Image
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"


def probe(page):
    return page.evaluate("""() => {
        const cs = el => el ? getComputedStyle(el) : null;
        const main = document.querySelector('.main-content');
        const side = document.querySelector('.sidebar');
        const star = document.getElementById('brand-star');
        const nav  = document.querySelector('.sidebar .nav-menu');
        const strong = document.querySelector('.brand strong');
        return {
            eggClass: document.body.classList.contains('air-egg'),
            theme: document.documentElement.getAttribute('data-theme') || '',
            fullscreen: !!(document.fullscreenElement || document.webkitFullscreenElement),
            mainOpacity: cs(main).opacity,
            mainPointer: cs(main).pointerEvents,
            mainBg: cs(main).backgroundColor,
            sidebarBgImage: cs(side).backgroundImage,
            sidebarBorder: cs(side).borderRightColor,
            navOpacity: cs(nav).opacity,
            strongOpacity: cs(strong).opacity,
            starOpacity: cs(star).opacity,
            starTransform: cs(star).transform,
            starVisible: !!(star.offsetWidth && star.offsetHeight),
            bodyBg: cs(document.body).backgroundColor,
            starUse: star.querySelector('use').getAttribute('href'),
            brandUseCount: document.querySelectorAll('use[href="#i-wifi"]').length,
            starSymbol: !!document.getElementById('i-star'),
            overflow: cs(document.body).overflow,
        };
    }""")


def brightness(path):
    im = Image.open(path).convert("L")
    px = list(im.getdata())
    avg = sum(px) / len(px)
    bright = sum(1 for v in px if v > 200) / len(px) * 100
    return round(avg, 1), round(bright, 2)


def shot(page, name):
    path = OUT + name
    page.screenshot(path=path)
    a, b = brightness(path)
    return {"file": name, "avg_luma": a, "bright_ratio_pct": b}


res = {}
with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:200]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)

    res["1_initial"] = probe(page)
    res["shot_before"] = shot(page, "egg_before.png")

    page.click("#brand-star")
    page.wait_for_timeout(1500)
    res["2_egg_on"] = probe(page)
    res["shot_egg_on"] = shot(page, "egg_on.png")

    # 页面上还有几个 #i-wifi 图标（导航/按钮），确认品牌区那个确实换成了星星
    res["star_in_brand"] = page.evaluate(
        "() => document.querySelector('.brand-mark use').getAttribute('href')")

    page.click("#brand-star")
    page.wait_for_timeout(1500)
    res["3_egg_off"] = probe(page)
    res["shot_egg_off"] = shot(page, "egg_off.png")

    # 进入彩蛋后按 ESC 退出全屏（这里直接派发 fullscreenchange 模拟）应同时退出彩蛋
    page.click("#brand-star")
    page.wait_for_timeout(1200)
    res["4_egg_on_again"] = probe(page)
    page.evaluate("() => document.dispatchEvent(new Event('fullscreenchange'))")
    page.wait_for_timeout(1200)
    res["5_after_esc"] = probe(page)

    # 从深色模式进入彩蛋，退出后应回到深色
    page.evaluate("() => {document.documentElement.setAttribute('data-theme','dark');}")
    page.click("#brand-star")
    page.wait_for_timeout(900)
    res["6_egg_from_dark"] = probe(page)
    page.click("#brand-star")
    page.wait_for_timeout(900)
    res["7_back_dark"] = probe(page)
    res["localStorage_theme"] = page.evaluate("() => localStorage.getItem('air-theme')")

    res["console_errors"] = errs[:6]
    br.close()

print(json.dumps(res, ensure_ascii=False, indent=1))
