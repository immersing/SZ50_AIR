# -*- coding: utf-8 -*-
"""星空性能归因：把每帧的几项开销分开计时，并做「临时禁用某一项」的 fps 对照，
避免凭直觉优化。对照组：
  A 全量（现状）
  B 只计时不改（基线）
  C 禁用夜色铺底（fillRect 变 no-op）
  D 禁用清屏（clearRect 变 no-op）—— 仅用于测量，会留拖影
  E 关掉星星图标的 CSS 呼吸动画（.brand-mark::after）
"""
import json
from playwright.sync_api import sync_playwright

res = {}
with sync_playwright() as pw:
    br = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    page = br.new_context(viewport={"width": 1440, "height": 900}).new_page()
    page.goto("http://127.0.0.1:8099/index.html", wait_until="load")
    page.wait_for_timeout(2500)
    page.click("#brand-star")
    page.wait_for_timeout(1500)

    measure = """(mode) => new Promise(resolve => {
        const ctx = document.getElementById('air-bg').getContext('2d');
        let frames = 0, cost = {}, patched = {};
        const names = ['clearRect', 'fillRect', 'drawImage', 'stroke', 'createLinearGradient'];
        names.forEach(n => cost[n] = 0);
        names.forEach(n => {
            const o = ctx[n].bind(ctx);
            patched[n] = o;
            ctx[n] = function () {
                if (mode === 'noNight' && n === 'fillRect') return;          // 跳过夜色铺底
                if (mode === 'noClear' && n === 'clearRect') { frames++; return; }
                const s = performance.now();
                const r = o.apply(this, arguments);
                cost[n] += performance.now() - s;
                if (n === 'clearRect') frames++;
                return r;
            };
        });
        const t0 = performance.now();
        setTimeout(() => {
            names.forEach(n => ctx[n] = patched[n]);
            const dt = (performance.now() - t0) / 1000;
            const total = Object.values(cost).reduce((a, b) => a + b, 0);
            resolve({ fps: Math.round(frames / dt), perFrameMs: Math.round(total / frames * 100) / 100,
                      sumMs: Math.round(total * 10) / 10, cost: Object.fromEntries(Object.entries(cost).map(([k,v]) => [k, Math.round(v*10)/10])) });
        }, 3000);
    })"""

    res["A_full"] = page.evaluate(measure, "full")
    res["C_no_night_fill"] = page.evaluate(measure, "noNight")
    res["D_no_clear"] = page.evaluate(measure, "noClear")

    page.evaluate("""() => { const s = document.createElement('style');
        s.id = 'killStarAnim';
        s.textContent = 'body.air-egg .sidebar .brand-mark::after{animation:none!important}';
        document.head.appendChild(s);
        document.querySelector('.sidebar').classList.add('x'); }""")
    page.wait_for_timeout(600)
    res["E_no_star_css_anim"] = page.evaluate(measure, "full")

    res["raf_ceiling"] = page.evaluate("""() => new Promise(r => { let n = 0; const t0 = performance.now();
        const loop = () => { n++; if (performance.now() - t0 < 2000) requestAnimationFrame(loop); else r(Math.round(n/((performance.now()-t0)/1000))); };
        requestAnimationFrame(loop); })""")
    br.close()

print(json.dumps(res, ensure_ascii=False, indent=1))
