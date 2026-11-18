# -*- coding: utf-8 -*-
"""诊断：ESC 退出全屏后再次点击星星，到底走了 enter 还是 leave，全屏请求成功与否。
做法：进入页面后先在页内插桩（MutationObserver + 包装 requestFullscreen/exitFullscreen），
再逐步操作并把每一步的状态与日志打出来。"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
res = []


def snap(page, tag):
    s = page.evaluate("""() => ({
        tag_state: {
            egg: document.body.classList.contains('air-egg'),
            theme: document.documentElement.getAttribute('data-theme') || '',
            fs: !!(document.fullscreenElement || document.webkitFullscreenElement),
            cls: document.body.className,
        },
        log: (window.__eggLog || []).slice(-14),
    })""")
    res.append({"tag": tag, "state": s["tag_state"], "log": s["log"]})
    return s


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2500)

    # 页内插桩
    page.evaluate("""() => {
        window.__eggLog = [];
        const t0 = performance.now();
        const stamp = () => Math.round(performance.now() - t0);
        new MutationObserver(() => {
            window.__eggLog.push({t: stamp(), ev: 'class=' + document.body.className,
                                  theme: document.documentElement.getAttribute('data-theme') || '',
                                  fs: !!(document.fullscreenElement || document.webkitFullscreenElement)});
        }).observe(document.body, {attributes: true, attributeFilter: ['class']});
        document.addEventListener('fullscreenchange', () => {
            window.__eggLog.push({t: stamp(), ev: 'fullscreenchange', fs: !!document.fullscreenElement});
        });
        const R = document.documentElement.requestFullscreen.bind(document.documentElement);
        document.documentElement.requestFullscreen = function () {
            window.__eggLog.push({t: stamp(), ev: 'requestFullscreen()'});
            const p = R.apply(this, arguments);
            if (p && p.then) p.then(() => window.__eggLog.push({t: stamp(), ev: 'fs-ok'}),
                                    e => window.__eggLog.push({t: stamp(), ev: 'fs-fail:' + e.name}));
            return p;
        };
        window.__eggT = stamp;
    }""")

    snap(page, "0-初始")

    page.click("#brand-star")
    page.wait_for_timeout(1600)
    snap(page, "1-点击(应进入)")

    page.keyboard.press("Escape")
    page.wait_for_timeout(1600)
    snap(page, "2-ESC(应退出并恢复控件)")

    page.click("#brand-star")
    page.wait_for_timeout(500)
    snap(page, "3-再次点击+500ms")
    page.wait_for_timeout(1500)
    snap(page, "3b-再次点击+2s")

    page.click("#brand-star")
    page.wait_for_timeout(1600)
    snap(page, "4-再点一次(应退出)")

    br.close()

print(json.dumps(res, ensure_ascii=False, indent=1))
