# -*- coding: utf-8 -*-
"""验证：登录页卡片能否透出背后的粒子球（用像素方差判断，不用肉眼）"""
import subprocess, io
from playwright.sync_api import sync_playwright
from PIL import Image

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18987
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1280, 'height': 900})
    pg = ctx.new_page()
    pg.goto('http://127.0.0.1:%d/air-login' % PORT, wait_until='load', timeout=45000)
    pg.wait_for_timeout(3500)   # 等粒子跑起来
    print('卡片计算样式:', pg.evaluate("""() => {
        const cs = getComputedStyle(document.querySelector('.login-card'));
        const r = document.querySelector('.login-card').getBoundingClientRect();
        return {bg: cs.backgroundImage, backdrop: cs.backdropFilter,
                rect: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]};
    }"""))
    pg.screenshot(path='.tools/login_glass_check.png')
    b.close()

img = Image.open('.tools/login_glass_check.png').convert('L')
w, h = img.size
# 卡片大致位置（视口居中）；取卡片内部一块，避开文字/输入框（取上部留白区）
cx, cy = w // 2, 0
box = (cx - 130, 150, cx + 130, 205)          # 卡片内的空白带
card = img.crop(box)
pix = list(card.getdata())
mean = sum(pix) / len(pix)
var = sum((v - mean) ** 2 for v in pix) / len(pix)
print('卡片内部空白区：均值 %.1f  标准差 %.2f  (有球透出来 => 标准差明显 > 1)' % (mean, var ** 0.5))
# 对照：卡片外的背景区
out = img.crop((30, 150, 290, 205))
opix = list(out.getdata())
omean = sum(opix) / len(opix)
ovar = sum((v - omean) ** 2 for v in opix) / len(opix)
print('卡片外背景区：  均值 %.1f  标准差 %.2f' % (omean, ovar ** 0.5))
