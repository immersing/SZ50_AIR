# -*- coding: utf-8 -*-
"""核对：① 塔顶灯珠与光晕是否同心（比较灯珠正上方/正下方/左右 12px 的亮度对称性）
② 地平线暖光强度"""
import json
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:8099/index.html"
R = {}
S = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const W = cv.width, H = cv.height;
    const st = __airBgState();
    const tx = Math.round(st.towerX * W);
    const lum = (x, y) => { const d = g.getImageData(Math.round(x), Math.round(y), 1, 1).data;
        return Math.round(d[0]*0.299 + d[1]*0.587 + d[2]*0.114); };
    // 找灯珠：塔中心列上最高的亮像素（亮度>150）
    let lampY = null;
    for (let y = Math.round(H*0.70); y < Math.round(H*0.98); y++) {
        if (lum(tx, y) > 150) { lampY = y; break; }
    }
    let sym = null;
    if (lampY) {
        // 光晕对称性：灯珠上下/左右 14px 的亮度应接近（同心），差太多就是偏了
        sym = { 上: lum(tx, lampY - 14), 下: lum(tx, lampY + 14),
                左: lum(tx - 14, lampY), 右: lum(tx + 14, lampY) };
    }
    let warm = 0;
    for (let k = 0; k < 5; k++) {
        const d = g.getImageData(Math.round(W*(0.2+k*0.15)), Math.round(H*0.78), 1, 1).data;
        warm += (d[0] - d[2]);
    }
    return { towerX: st.towerX, lampY: lampY, sym: sym, 暖光_R减B: Math.round(warm/5), fade: st.fade };
}"""
with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:150]))
    page.goto(BASE, wait_until="load"); page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn"); page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star"); page.wait_for_timeout(4200)
    R = page.evaluate(S)
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/tower_lamp.png")
    R["报错"] = errs[:3]
    br.close()
print(json.dumps(R, ensure_ascii=False, indent=1))
