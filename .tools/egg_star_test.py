# -*- coding: utf-8 -*-
"""星夜彩蛋（第二版：复用原粒子 + 呼吸发光 + 流星 + 全量暂停）本地实测。
跑法：先 `py -3.13 -m http.server 8099 --directory ui`，再 `py -3.13 .tools/egg_star_test.py`。
验证项：
  ① 彩蛋态：控件消失、主题转深、背景不铺底色（透出 body 夜间渐变）
  ② 粒子不再跟随鼠标（鼠标停在中心 vs 停在角落，中心区粒子密度与位移无差异）
  ③ 呼吸闪烁：粒子绘制透明度随时间起伏（周期以秒计，不是每帧乱跳）
  ④ 流星：约 5~12 秒出现一颗
  ⑤ 配色：不含暖黄档（230,150,70 / 251,191,36）
  ⑥ 暂停：彩蛋期间零网络请求；退出后请求恢复
  ⑦ 侧边栏残留竖线扫描（x≈228 附近）
  ⑧ 音乐：进入后开始播放、音量淡入；退出后暂停
"""
import json, math
from PIL import Image
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}

with sync_playwright() as pw:
    br = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    reqs, errs = [], []
    page.on("request", lambda r: reqs.append(r.url))
    page.on("pageerror", lambda e: errs.append(str(e)[:160]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)

    R["0_常规态"] = page.evaluate("() => ({egg: __airBgState().egg, particles: __airBgState().particles})")
    page.screenshot(path=OUT + "star_before.png")

    page.click("#brand-star")
    page.wait_for_timeout(1600)
    R["1_彩蛋基本态"] = page.evaluate("""() => ({
        egg: __airBgState().egg, phase: __airBgState().phase, fade: __airBgState().fade,
        theme: document.documentElement.getAttribute('data-theme'),
        mainOpacity: getComputedStyle(document.querySelector('.main-content')).opacity,
        mainVisibility: getComputedStyle(document.querySelector('.main-content')).visibility,
        starOpacity: getComputedStyle(document.getElementById('brand-star')).opacity,
        bodyBg: getComputedStyle(document.body).backgroundImage.slice(0, 60),
        fullscreen: !!document.fullscreenElement,
        audio: (() => { const a = document.getElementById('air-egg-audio');
            return a ? { paused: a.paused, volume: +a.volume.toFixed(3), t: +a.currentTime.toFixed(2), loop: a.loop } : null; })(),
    })""")
    R["1_配色"] = page.evaluate("() => __airBgState().palette")

    # ② 不跟随鼠标：鼠标停在画面中心 8 秒，看中心区粒子是否被吸引聚集
    page.mouse.move(720, 450)
    page.wait_for_timeout(8000)
    cen = page.evaluate("""() => {
        const s = __airBgState();
        return { egg: s.egg, n: s.particles };
    }""")
    # 用整屏粒子分布判断：取 400×400 中心区亮度占比
    page.screenshot(path=OUT + "star_mouse_center.png")
    # 再把鼠标移到左上角 8 秒，比较同一区域的粒子数变化（间接：区域亮度）
    page.mouse.move(120, 120)
    page.wait_for_timeout(8000)
    page.screenshot(path=OUT + "star_mouse_corner.png")

    def center_luma(path):
        im = Image.open(path).convert("L")
        box = im.crop((520, 250, 920, 650))
        px = list(box.getdata())
        return round(sum(px) / len(px), 3)

    R["2_鼠标在中心时中心区亮度"] = center_luma(OUT + "star_mouse_center.png")
    R["2_鼠标在角落时中心区亮度"] = center_luma(OUT + "star_mouse_corner.png")

    # ③ 呼吸闪烁：连续采样每颗粒子的绘制透明度
    samples = []
    for _ in range(24):
        samples.append(page.evaluate("() => __airBgState().sample.map(p => p.a)"))
        page.wait_for_timeout(320)
    per = [[s[i] for s in samples] for i in range(6)]
    R["3_闪烁_每个采样点的最小值_最大值_变化幅度"] = [
        [round(min(v), 2), round(max(v), 2), round(max(v) - min(v), 2)] for v in per]

    # ④ 流星：轮询 20 秒统计出现次数
    seen, t = 0, 0
    while t < 20000:
        st = page.evaluate("() => __airBgState().meteors")
        if st > 0:
            seen += 1
        page.wait_for_timeout(500)
        t += 500
    R["4_20秒内检测到流星的采样次数"] = seen

    # ⑥ 暂停：清空计数后再观察 5 秒
    reqs.clear()
    page.wait_for_timeout(5000)
    R["6_彩蛋期间网络请求数"] = len(reqs)
    R["6_样本URL"] = reqs[:3]

    page.screenshot(path=OUT + "star_egg_on.png")

    # ⑦ 竖线扫描：逐列亮度，找异常列
    im = Image.open(OUT + "star_egg_on.png").convert("L")
    W, H = im.size
    px = im.load()
    cols = []
    for x in range(150, 300):
        s = 0
        for y in range(0, H, 4):
            s += px[x, y]
        cols.append((x, s // (H // 4)))
    base_avg = sum(c[1] for c in cols) / len(cols)
    R["7_竖线扫描_150到300列的均值_最大值所在列"] = [round(base_avg, 2), max(cols, key=lambda c: c[1])]

    # ⑧ 退出
    page.click("#brand-star")
    page.wait_for_timeout(1800)
    R["8_退出后"] = page.evaluate("""() => ({
        egg: __airBgState().egg, phase: __airBgState().phase,
        theme: document.documentElement.getAttribute('data-theme'),
        mainOpacity: getComputedStyle(document.querySelector('.main-content')).opacity,
        fullscreen: !!document.fullscreenElement,
        audioPaused: (() => { const a = document.getElementById('air-egg-audio'); return a ? a.paused : null; })(),
    })""")
    reqs.clear()
    page.wait_for_timeout(6000)
    R["8_退出后6秒内请求数"] = len(reqs)
    page.screenshot(path=OUT + "star_after_exit.png")

    R["console_errors"] = errs[:5]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
