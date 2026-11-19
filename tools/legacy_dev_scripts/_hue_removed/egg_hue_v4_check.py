# -*- coding: utf-8 -*-
"""验收本轮四项：
① 变色保留 5 秒后自动还原 ② 背景有油画笔触质感（不再是死纯色）③ 鼠标掠过星星会被「选中」（放大提亮）④ 新剪影素材已生效"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}

SAMPLE_BG = """() => {
    const cv = document.getElementById('air-bg');
    const g = cv.getContext('2d');
    const out = [];
    for (let i = 0; i < 24; i++) {
        const x = Math.round(cv.width * (0.08 + (i % 6) * 0.14));
        const y = Math.round(cv.height * (0.12 + Math.floor(i / 6) * 0.12));
        const d = g.getImageData(x, y, 1, 1).data;
        out.push([d[0], d[1], d[2]]);
    }
    return out;
}"""


def std_of(samples):
    import statistics
    rs = [s[0] for s in samples]
    return round(statistics.pstdev(rs), 2)


def hold(page, x, y, ms=660):
    page.mouse.move(x, y)
    page.mouse.down()
    page.wait_for_timeout(ms)
    page.mouse.up()


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:140]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star")
    page.wait_for_timeout(3600)

    R["剪影素材"] = page.evaluate("() => { const s = __airBgState(); return { loaded: s.girlLoaded, size: s.girlSize }; }")

    # ② 鼠标掠过：先把鼠标移到某颗星上，读它的 rad/a 变化
    st = page.evaluate("() => __airBgState().sample")
    star = st[0]
    page.mouse.move(10, 10)
    page.wait_for_timeout(600)
    before = page.evaluate("() => __airBgState().sample[0]")
    page.mouse.move(star["x"], star["y"])
    page.wait_for_timeout(900)
    after = page.evaluate("() => __airBgState().sample[0]")
    R["鼠标掠过_第一颗星"] = {"绘制半径_前": before.get("rad"), "绘制半径_后": after.get("rad"),
                              "半径比": round((after.get("rad") or 0.01) / max(0.01, before.get("rad") or 0.01), 2),
                              "亮度_前": before.get("a"), "亮度_后": after.get("a"),
                              "hover值_前": before.get("hv"), "hover值_后": after.get("hv")}

    # ① 长按变色（用这颗星）→ 检查油画质感 → 等 5.5 秒看是否自动还原
    hold(page, star["x"], star["y"], 660)
    page.wait_for_timeout(1500)
    s1 = page.evaluate("() => __airBgState().huePick")
    bg1 = page.evaluate(SAMPLE_BG)
    R["变色后"] = {"huePick": s1, "背景采样前3个": bg1[:3], "R通道标准差": std_of(bg1)}
    page.screenshot(path=OUT + "hue_oil.png")

    page.wait_for_timeout(5200)                      # 越过 5 秒
    s2 = page.evaluate("() => __airBgState().huePick")
    bg2 = page.evaluate(SAMPLE_BG)
    R["5秒后"] = {"huePick": s2, "背景采样前3个": bg2[:3]}
    page.screenshot(path=OUT + "hue_auto_off.png")

    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
