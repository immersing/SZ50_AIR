# -*- coding: utf-8 -*-
"""验收：① AudiyContext 建立成功 ② 音频仍在播放 ③ 节拍能量有读数 ④ 时段系数 ⑤ 银河带 ⑥ 帧率"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {}
FPS = """() => new Promise(res => { let n = 0; const t0 = performance.now();
    (function l(){ n++; if (performance.now() - t0 < 1800) requestAnimationFrame(l); else res(Math.round(n/1.8)); })(); })"""
with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:160]))
    page.goto(BASE, wait_until="load"); page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn"); page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star"); page.wait_for_timeout(3000)
    # 彩蛋里点一下让音频解锁
    page.mouse.click(700, 400)
    page.wait_for_timeout(2500)
    seq = []
    for k in range(6):
        page.wait_for_timeout(500)
        d = page.evaluate("""() => { const s = __airBgState(); return { e: s.musicEnergy, ok: s.musicOK, p: s.musicPaused,
            t: s.worldTone, m: s.moonPhase }; }""")
        seq.append(d)
    R["音乐能量序列"] = [q["e"] for q in seq]
    R["musicOK"] = seq[0]["ok"]
    R["音频是否在播放"] = (not seq[0]["p"]) if seq[0]["p"] is not None else "无 audio 元素"
    R["能量是否非零"] = "是" if any(q["e"] > 0.01 for q in seq) else "否（可能还没播到有鼓点的段落）"
    R["时段"] = seq[-1]["t"]
    R["月相"] = seq[-1]["m"]
    # 银河带：带内 vs 带外
    band = page.evaluate("""() => { const cv = document.getElementById('air-bg'); const g = cv.getContext('2d');
        const W = cv.width, H = cv.height; const st = __airBgState(); const b = st.band;
        const ang = b.ang, ux = Math.cos(ang), uy = Math.sin(ang), nx = -uy, ny = ux;
        const cx = b.cx * W, cy = b.cy * H; let inS = 0, outS = 0;
        const lum = (x, y) => { const d = g.getImageData(Math.round(x), Math.round(y), 1, 1).data;
            return d[0]*0.299 + d[1]*0.587 + d[2]*0.114; };
        for (let k = -2; k <= 2; k++) { const bx = cx + ux*k*W*0.16, by = cy + uy*k*W*0.16;
            inS += lum(bx, by); outS += lum(bx + nx*H*0.34, by + ny*H*0.34); }
        return { in: Math.round(inS/5), out: Math.round(outS/5), w: b.w, cy: b.cy }; }""")
    R["银河带"] = {"带内": band["in"], "带外": band["out"], "差": band["in"] - band["out"], "半宽": band["w"], "位置cy": band["cy"]}
    R["帧率"] = page.evaluate(FPS)
    R["报错"] = errs[:4]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
