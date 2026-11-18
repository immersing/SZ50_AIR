# -*- coding: utf-8 -*-
"""对照验证：常规态粒子仍跟随鼠标（与彩蛋态的不跟随形成对照），确保「退出后背景回原样」。"""
import json
from PIL import Image
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099/index.html"
OUT = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/"
R = {}


def center_luma(page, path):
    page.screenshot(path=path)
    im = Image.open(path).convert("L").crop((520, 250, 920, 650))
    px = list(im.getdata())
    return round(sum(px) / len(px), 3)


with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, color_scheme="light")
    page = ctx.new_page()
    page.goto(BASE, wait_until="load")
    page.wait_for_timeout(2600)

    # 常规态：鼠标停中心 → 粒子应被吸引聚集
    page.mouse.move(720, 450)
    page.wait_for_timeout(8000)
    R["常规态_鼠标在中心时中心区亮度"] = center_luma(page, OUT + "normal_mouse_center.png")
    # 常规态：鼠标挪到角落 → 中心区恢复
    page.mouse.move(120, 120)
    page.wait_for_timeout(9000)
    R["常规态_鼠标在角落时中心区亮度"] = center_luma(page, OUT + "normal_mouse_corner.png")
    R["常规态_egg标志"] = page.evaluate("() => __airBgState().egg")

    # 进彩蛋再退出，看是否回到「跟随鼠标」的常规逻辑
    page.click("#brand-star")
    page.wait_for_timeout(2000)
    page.click("#brand-star")
    page.wait_for_timeout(2500)
    page.mouse.move(720, 450)
    page.wait_for_timeout(8000)
    R["退出彩蛋后_鼠标在中心时中心区亮度"] = center_luma(page, OUT + "exit_mouse_center.png")
    R["退出彩蛋后_egg标志"] = page.evaluate("() => __airBgState().egg")
    R["退出彩蛋后_配色"] = page.evaluate("() => __airBgState().palette")
    br.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
