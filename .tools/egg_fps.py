# -*- coding: utf-8 -*-
"""星空帧率归因：① 本环境纯 rAF 上限（空回调）② 彩蛋态每帧 canvas 绘制耗时
③ 常规模式帧率对照 ④ 星空画面统计（星星团数量/亮度分布）"""
import json
from playwright.sync_api import sync_playwright

res = {}
with sync_playwright() as pw:
    br = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    page = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light").new_page()
    page.goto("http://127.0.0.1:8099/index.html", wait_until="load")
    page.wait_for_timeout(2500)

    raf = """() => new Promise(resolve => {
        let n = 0; const t0 = performance.now();
        const loop = () => { n++; if (performance.now() - t0 < 2000) requestAnimationFrame(loop);
                             else resolve({frames: n, fps: Math.round(n / ((performance.now()-t0)/1000))}); };
        requestAnimationFrame(loop);
    })"""
    res["raf_ceiling_idle"] = page.evaluate(raf)     # 页面空闲（常规粒子在跑）

    # 常规模式帧率：数粒子绘制（arc）
    res["normal_mode"] = page.evaluate("""() => new Promise(resolve => {
        const ctx = document.getElementById('air-bg').getContext('2d');
        let n = 0, cost = 0;
        const oa = ctx.arc.bind(ctx);
        ctx.arc = function () { const s = performance.now(); const r = oa.apply(this, arguments); cost += performance.now() - s; n++; return r; };
        setTimeout(() => { ctx.arc = oa; resolve({arcCalls: n, drawCostMs: Math.round(cost*100)/100}); }, 2000);
    })""")

    # 彩蛋模式帧率与每帧绘制耗时（数 drawImage）
    page.click("#brand-star")
    page.wait_for_timeout(1500)
    res["egg_mode"] = page.evaluate("""() => new Promise(resolve => {
        const ctx = document.getElementById('air-bg').getContext('2d');
        let frames = 0, imgs = 0, cost = 0;
        const od = ctx.drawImage.bind(ctx);
        const of = ctx.fillRect.bind(ctx);
        ctx.drawImage = function () { const s = performance.now(); const r = od.apply(this, arguments); cost += performance.now() - s; imgs++; return r; };
        ctx.fillRect = function () { frames++; return of.apply(this, arguments); };
        const t0 = performance.now();
        setTimeout(() => {
            ctx.drawImage = od; ctx.fillRect = of;
            const dt = (performance.now() - t0) / 1000;
            resolve({frames, imgs, seconds: Math.round(dt*100)/100, fps: Math.round(frames/dt),
                     totalDrawCostMs: Math.round(cost*100)/100, avgDrawPerFrameMs: Math.round(cost/frames*1000)/1000});
        }, 3000);
    })""")
    res["raf_ceiling_in_egg"] = page.evaluate(raf)

    # 星空画面统计：连通团（星星）的数量与大小分布 + 亮度直方图
    res["star_field"] = page.evaluate("""() => {
        const cv = document.getElementById('air-bg');
        const W = cv.width, H = cv.height;
        const d = cv.getContext('2d').getImageData(0, 0, W, H).data;
        const seen = new Uint8Array(W * H);
        const lum = i => d[i*4]*0.299 + d[i*4+1]*0.587 + d[i*4+2]*0.114;
        let blobs = [], hist = new Array(8).fill(0);
        for (let i = 0; i < W*H; i++) hist[Math.min(7, Math.floor(lum(i)/32))]++;
        const thr = 60;
        for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
            const i = y*W + x;
            if (seen[i] || lum(i) < thr) continue;
            let stack = [i], size = 0, maxl = 0, minx = x, maxx = x, miny = y, maxy = y;
            seen[i] = 1;
            while (stack.length) {
                const k = stack.pop(), kx = k % W, ky = (k - kx) / W;
                size++; maxl = Math.max(maxl, lum(k));
                minx = Math.min(minx, kx); maxx = Math.max(maxx, kx);
                miny = Math.min(miny, ky); maxy = Math.max(maxy, ky);
                const nb = [k-1, k+1, k-W, k+W];
                for (const q of nb) {
                    if (q < 0 || q >= W*H || seen[q]) continue;
                    if (Math.abs((q % W) - kx) > 1) continue;
                    if (lum(q) >= thr) { seen[q] = 1; stack.push(q); }
                }
            }
            blobs.push({size, maxl: Math.round(maxl), w: maxx-minx+1, h: maxy-miny+1});
        }
        blobs.sort((a,b) => b.size - a.size);
        return {canvasSize: [W, H], blobCount: blobs.length,
                biggest: blobs.slice(0, 6),
                sizeBuckets: {tiny: blobs.filter(b=>b.size<30).length, small: blobs.filter(b=>b.size>=30&&b.size<200).length,
                              mid: blobs.filter(b=>b.size>=200&&b.size<900).length, big: blobs.filter(b=>b.size>=900).length},
                hist32: hist};
    }""")
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/egg2_starfield.png")
    br.close()

print(json.dumps(res, ensure_ascii=False, indent=1))
