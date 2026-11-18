# -*- coding: utf-8 -*-
"""验收新增项：① 真实星座匹配 ② 再次点击取消选择 ③ 鼠标掠过高亮 ④ 长曝光时星点沿轨道运动"""
import json
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}


def click(page, x, y):
    page.mouse.move(x, y)
    page.wait_for_timeout(60)
    page.mouse.down()
    page.wait_for_timeout(80)
    page.mouse.up()
    page.wait_for_timeout(220)


def constel(page):
    return page.evaluate("""() => { const s = __airBgState();
        return { pts: s.constelPts, name: s.constelName }; }""")


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:160]))
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)
    page.click("#theme-toggle-btn")
    page.wait_for_timeout(600)
    page.evaluate("() => document.documentElement.requestFullscreen && document.documentElement.requestFullscreen()")
    page.wait_for_timeout(1200)
    page.click("#brand-star")
    page.wait_for_timeout(4200)

    # ① + ② 依次点 4 颗星（每颗点前现读坐标，避免漂移），再点掉一颗看是否取消
    coords = []
    for k in range(4):
        st = page.evaluate("() => __airBgState().sample")
        s = st[k]
        coords.append((s["x"], s["y"]))
        click(page, s["x"], s["y"])
            # noqa
    c1 = constel(page)
    R["点 4 颗"] = c1
    page.screenshot(path=OUT + "constel_real.png")
    # 再点第一次点过的那颗 → 应取消
    click(page, coords[0][0], coords[0][1])
    c2 = constel(page)
    R["再点第一颗（取消）"] = c2

    # ③ 掠过高亮
    st2 = page.evaluate("() => __airBgState().sample")
    star = st2[0]
    page.mouse.move(20, 20)
    page.wait_for_timeout(700)
    before = page.evaluate("() => __airBgState().sample[0]")
    page.mouse.move(star["x"], star["y"])
    page.wait_for_timeout(800)
    after = page.evaluate("() => __airBgState().sample[0]")
    R["掠过高亮"] = {"rad_前": before.get("rad"), "rad_后": after.get("rad"),
                     "a_前": before.get("a"), "a_后": after.get("a")}

    # ④ 长曝光时星点沿轨道运动：比较同样时长的位移量
    def drift(ms):
        p0 = page.evaluate("() => __airBgState().sample[0]")
        page.wait_for_timeout(ms)
        p1 = page.evaluate("() => __airBgState().sample[0]")
        return round(((p1["x"] - p0["x"]) ** 2 + (p1["y"] - p0["y"]) ** 2) ** 0.5, 2)
    page.mouse.move(720, 430)
    page.wait_for_timeout(600)
    R["常态位移(1s)"] = drift(1000)
    page.mouse.down()
    page.wait_for_timeout(3000)                       # 进入长曝光
    R["长曝光位移(1s)"] = drift(1000)
    R["expoK"] = page.evaluate("() => __airBgState().expoK")
    page.mouse.up()
    page.wait_for_timeout(800)

    R["报错"] = errs[:4]
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
