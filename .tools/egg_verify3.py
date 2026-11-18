# -*- coding: utf-8 -*-
"""星夜彩蛋 v2 验证：
① 彩蛋期间「采集」是否真停：统计网络请求（应为 0）+ 各页自身轮询是否停
② 星空帧率与画面：从页内直接量 canvas 帧数、亮像素统计（含流星检测）
③ 音乐：是否播放、音量是否淡入、退出是否停
④ 左侧那根 1px 竖线是否消失（像素列回归）
⑤ 退出后：控件恢复、请求重放、粒子回到常规模式、无 JS 报错
"""
import json
from PIL import Image
from playwright.sync_api import sync_playwright

OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
res = {}

with sync_playwright() as pw:
    br = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    page = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light").new_page()
    reqs = []
    page.on("request", lambda r: reqs.append(r.url))
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:160]))
    page.goto("http://127.0.0.1:8099/index.html", wait_until="load")
    page.wait_for_timeout(2600)

    n_before = len(reqs)
    page.click("#brand-star")
    page.wait_for_timeout(1200)

    # ① 彩蛋期间 4 秒内不应该有任何新请求
    mark = len(reqs)
    page.wait_for_timeout(4000)
    egg_reqs = [u for u in reqs[mark:] if "/air-api" in u or "/api/" in u or "cgi-bin" in u]
    res["requests_during_egg_4s"] = len(egg_reqs)
    res["all_requests_during_egg_4s"] = len(reqs) - mark

    # ② canvas 帧率：彩蛋每帧会铺一次夜色底（fillRect），直接数它
    frames = page.evaluate("""() => new Promise(resolve => {
        const ctx = document.getElementById('air-bg').getContext('2d');
        let n = 0;
        const orig = ctx.fillRect.bind(ctx);
        ctx.fillRect = function () { n++; return orig.apply(this, arguments); };
        const t0 = performance.now();
        setTimeout(() => {
            const dt = (performance.now() - t0) / 1000;
            ctx.fillRect = orig;
            resolve({frames: n, seconds: Math.round(dt * 100) / 100, fps: Math.round(n / dt)});
        }, 2000);
    })""")
    res["canvas_fps_egg"] = frames

    # 星空画面统计 + 流星检测：逐像素统计亮像素数与它们在 x 方向的离散度
    #   星星是孤立小团（x 离散度小）；流星是一条横跨上百像素的斜线（亮像素数与 x 离散度同时抬升）
    star_stats = page.evaluate("""() => new Promise(resolve => {
        const cv = document.getElementById('air-bg');
        const ctx = cv.getContext('2d');
        const samples = [];
        let i = 0;
        const tick = () => {
            const W = cv.width, H = cv.height;
            const d = ctx.getImageData(0, 0, W, H).data;
            let bright = 0, glow = 0, sum = 0, n = 0, sx = 0, sxx = 0;
            for (let p = 0; p < d.length; p += 4) {
                const l = d[p] * 0.299 + d[p + 1] * 0.587 + d[p + 2] * 0.114;
                sum += l; n++;
                if (l > 150) { bright++; const x = (p >> 2) % W; sx += x; sxx += x * x; }
                else if (l > 45) glow++;
            }
            const mean = bright ? sx / bright : 0;
            const sd = bright > 4 ? Math.sqrt(Math.max(0, sxx / bright - mean * mean)) : 0;
            samples.push({ t: i, bright: bright, glow: glow, xsd: Math.round(sd), avg: Math.round(sum / n * 10) / 10 });
            if (++i < 60) setTimeout(tick, 300); else resolve(samples);
        };
        tick();
    })""")
    med = lambda key: sorted(s[key] for s in star_stats)[len(star_stats) // 2]
    res["star_samples_n"] = len(star_stats)
    res["star_bright_median"] = med("bright")
    res["star_bright_max"] = max(s["bright"] for s in star_stats)
    res["star_xsd_median"] = med("xsd")
    res["star_xsd_max"] = max(s["xsd"] for s in star_stats)
    res["star_glow_median"] = med("glow")
    res["star_avg_luma_median"] = med("avg")
    peak = max(star_stats, key=lambda s: s["bright"] - 0.8 * s["xsd"])
    res["meteor_peak_sample"] = peak
    res["meteor_detected"] = (max(s["bright"] for s in star_stats) > med("bright") * 1.18) or \
                             (max(s["xsd"] for s in star_stats) > med("xsd") * 1.6)
    res["bright_series"] = [s["bright"] for s in star_stats]
    res["xsd_series"] = [s["xsd"] for s in star_stats]
    res["bright_series_tail"] = [s["bright"] for s in star_stats[-14:]]

    # 画面是否在动：两张相隔 1.2 秒的截图差异
    page.screenshot(path=OUT + "egg2_a.png")
    page.wait_for_timeout(1200)
    page.screenshot(path=OUT + "egg2_b.png")
    a = Image.open(OUT + "egg2_a.png").convert("L"); b = Image.open(OUT + "egg2_b.png").convert("L")
    pa, pb = a.load(), b.load()
    diff = sum(1 for y in range(0, 900, 4) for x in range(0, 1440, 4) if abs(pa[x, y] - pb[x, y]) > 12)
    res["pixels_changed_between_frames"] = diff * 16

    # ④ 左侧竖线回归：x=226 与邻列的列均值/最大值
    cols = {}
    for x in (222, 225, 226, 227, 230, 300):
        tot = mx = 0; n = 0
        for y in range(0, 900, 3):
            v = pa[x, y]; tot += v; n += 1; mx = max(mx, v)
        cols[x] = {"avg": round(tot / n, 1), "max": mx}
    res["left_edge_columns"] = cols

    # ③ 音乐状态
    res["audio_egg"] = page.evaluate("""() => { const a = document.getElementById('air-egg-audio');
        return {exists: !!a, paused: a && a.paused, volume: a && Math.round(a.volume*100)/100,
                currentTime: a && Math.round(a.currentTime*100)/100,
                readyState: a && a.readyState, src: a && a.getAttribute('src')}; }""")

    # ⑤ 退出
    page.click("#brand-star")
    page.wait_for_timeout(500)
    res["audio_after_exit_500ms"] = page.evaluate("""() => { const a = document.getElementById('air-egg-audio');
        return {paused: a && a.paused, volume: a && Math.round(a.volume*100)/100}; }""")
    page.wait_for_timeout(1500)
    res["after_exit"] = page.evaluate("""() => {
        const cs = el => el ? getComputedStyle(el) : null;
        const sec = document.querySelector('section:not([hidden])');
        return {
            egg: document.body.classList.contains('air-egg'),
            theme: document.documentElement.getAttribute('data-theme') || '',
            mainOpacity: cs(document.querySelector('.main-content')).opacity,
            mainVisibility: cs(document.querySelector('.main-content')).visibility,
            visibleSection: sec ? sec.id : null,
            audioPaused: document.getElementById('air-egg-audio').paused,
            audioVolume: Math.round(document.getElementById('air-egg-audio').volume*100)/100,
            sidebarAfterDisplay: getComputedStyle(document.querySelector('.sidebar'), '::after').display,
            topbarAfterDisplay: getComputedStyle(document.querySelector('.topbar'), '::after').display,
        };
    }""")
    mark2 = len(reqs)
    page.wait_for_timeout(3500)
    res["requests_after_exit_3_5s"] = len(reqs) - mark2
    page.screenshot(path=OUT + "egg2_after.png")
    res["console_errors"] = errs[:6]
    br.close()

print(json.dumps(res, ensure_ascii=False, indent=1))
