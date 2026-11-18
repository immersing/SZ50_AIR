# -*- coding: utf-8 -*-
"""真机验收：经 adb forward 打开设备后台（访客身份登录），点星星进彩蛋，
核对：控件消失 / 主题转深 / 粒子复用原背景且无暖黄 / 音频播放 / 零网络请求 / 无残留竖线。
前置：`adb forward tcp:18080 tcp:18080`（脚本内自动执行）。"""
import json, subprocess, os
from PIL import Image
from playwright.sync_api import sync_playwright

ADB = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/原始工具/SZ50_AIR一键破解/adb.exe"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}
env = dict(os.environ, MSYS_NO_PATHCONV="1")
subprocess.run([ADB, "forward", "--remove-all"], capture_output=True, env=env)
fwd = subprocess.run([ADB, "forward", "tcp:18080", "tcp:18080"], capture_output=True, text=True, env=env)
R["forward"] = (fwd.stdout or fwd.stderr).strip()

with sync_playwright() as pw:
    br = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs, reqs = [], []
    page.on("pageerror", lambda e: errs.append(str(e)[:160]))
    page.on("request", lambda r: reqs.append(r.url))
    page.goto("http://127.0.0.1:18080/", wait_until="load", timeout=45000)
    page.wait_for_timeout(1500)
    R["落地页"] = page.url
    R["标题"] = page.title()

    # 访客入口
    guest = (page.query_selector("button[name='as']")
             or page.query_selector("button[value='visitor']")
             or page.query_selector("button:has-text('访客')")
             or page.query_selector("a:has-text('访客')"))
    R["找到访客按钮"] = bool(guest)
    if not guest:
        R["页面片段"] = page.content()[:600]
    if guest:
        guest.click()
        page.wait_for_timeout(4000)
    R["进入后地址"] = page.url
    R["有星星"] = page.evaluate("() => !!document.getElementById('brand-star')")
    R["air-bg版本"] = page.evaluate("() => (document.querySelector('script[src*=air-bg]')||{}).src")
    R["air-egg版本"] = page.evaluate("() => (document.querySelector('script[src*=air-egg]')||{}).src")

    # 触发条件：先切夜间模式 + 进入全屏，再看星星是否点亮
    if page.evaluate("() => document.documentElement.getAttribute('data-theme')") != "dark":
        page.click("#theme-toggle-btn")
        page.wait_for_timeout(800)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    R["点亮状态"] = page.evaluate("""() => ({
        ready: document.documentElement.classList.contains('air-egg-ready'),
        iconFill: getComputedStyle(document.querySelector('.brand-mark .icon')).fill,
        hasGlow: getComputedStyle(document.querySelector('.brand-mark .icon')).filter.indexOf('drop-shadow') >= 0,
        fullscreen: !!document.fullscreenElement })""")
    page.click("#brand-star")
    page.wait_for_timeout(2500)
    R["彩蛋态"] = page.evaluate("""() => {
        const s = (window.__airBgState ? __airBgState() : null);
        const a = document.getElementById('air-egg-audio');
        return { egg: s && s.egg, fade: s && s.fade, particles: s && s.particles, maxRad: s && s.maxRad,
                 palette: s && s.palette, meteors: s && s.meteors,
                 theme: document.documentElement.getAttribute('data-theme'),
                 mainOpacity: getComputedStyle(document.querySelector('.main-content')).opacity,
                 mainVisibility: getComputedStyle(document.querySelector('.main-content')).visibility,
                 starOpacity: getComputedStyle(document.getElementById('brand-star')).opacity,
                 fullscreen: !!document.fullscreenElement,
                 audio: a ? { paused: a.paused, volume: +a.volume.toFixed(2), t: +a.currentTime.toFixed(2),
                              src: a.currentSrc.split('/').pop(), err: a.error && a.error.code } : null };
    }""")
    reqs.clear()
    page.wait_for_timeout(5000)
    R["彩蛋期间请求数"] = len([u for u in reqs if "air-api" in u or "api/" in u])
    page.screenshot(path=OUT + "real_egg_on.png")

    # 竖线扫描（真机）
    im = Image.open(OUT + "real_egg_on.png").convert("L")
    W, H = im.size; px = im.load()
    cols = []
    for x in range(180, 300):
        s = sum(px[x, y] for y in range(0, H, 4)) // (H // 4)
        cols.append((x, s))
    avg = sum(c[1] for c in cols) / len(cols)
    R["竖线扫描"] = {"均值": round(avg, 2), "最亮列": max(cols, key=lambda c: c[1])}

    # 退出
    page.click("#brand-star")
    page.wait_for_timeout(2200)
    R["退出后"] = page.evaluate("""() => ({
        egg: __airBgState().egg,
        theme: document.documentElement.getAttribute('data-theme'),
        mainOpacity: getComputedStyle(document.querySelector('.main-content')).opacity,
        audioPaused: (() => { const a = document.getElementById('air-egg-audio'); return a ? a.paused : null; })(),
        fullscreen: !!document.fullscreenElement })""")
    reqs.clear()
    page.wait_for_timeout(5000)
    R["退出后请求数"] = len([u for u in reqs if "air-api" in u or "api/" in u])
    R["报错"] = errs[:6]
    br.close()

subprocess.run([ADB, "forward", "--remove-all"], capture_output=True, env=env)
print(json.dumps(R, ensure_ascii=False, indent=1))
