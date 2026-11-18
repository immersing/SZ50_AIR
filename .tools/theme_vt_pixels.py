# -*- coding: utf-8 -*-
"""像素级验证：View Transitions 的交叉淡化是「整屏均匀推进」，没有局部提前到位 / 停滞。
做法：取三张帧 —— A 稳定浅色、M 过渡 ~30%、B 稳定深色。
      逐像素按「离 A 近 / 离 B 近 / 居中」分类，并按 16×16 网格统计块的进度，
      找出「进度明显偏离全局」的块（= 说明不是均匀淡化）。
用法： py -3.13 -W ignore .tools/theme_vt_pixels.py
"""
import time
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

PORT = 8099
OUT = Path(__file__).resolve().parent


def shot(pg, name):
    p = OUT / name
    pg.screenshot(path=str(p))
    return np.asarray(Image.open(p).convert("RGB")).astype(np.int16)


def main():
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=False, args=["--start-maximized"])
        ctx = b.new_context(no_viewport=True)
        pg = ctx.new_page()
        pg.goto("http://127.0.0.1:%d/index.html" % PORT, wait_until="load")
        pg.evaluate("() => localStorage.setItem('air-theme','light')")
        pg.reload(wait_until="load")
        time.sleep(2.5)

        A = shot(pg, "_vt_A_light.png")
        pg.click("#theme-toggle-btn")
        time.sleep(0.12)
        M = shot(pg, "_vt_M_mid.png")
        time.sleep(1.2)
        B = shot(pg, "_vt_B_dark.png")
        b.close()

    print("尺寸:", A.shape)
    print("整屏平均亮度  浅=%.1f  中途=%.1f  深=%.1f" % (A.mean(), M.mean(), B.mean()))

    dA = np.abs(M - A).max(axis=2)      # 与浅色的距离
    dB = np.abs(M - B).max(axis=2)      # 与深色的距离
    dAB = np.abs(B - A).max(axis=2)     # 该像素「真的变了多少」
    changed = dAB > 12                  # 只统计切换前后确实不同的像素
    n = int(changed.sum())
    print("切换前后确有变化的像素: %d (%.0f%%)" % (n, 100.0 * n / changed.size))
    if n == 0:
        return
    nearA = int(((dA <= 6) & changed).sum())
    nearB = int(((dB <= 6) & changed).sum())
    mid = n - nearA - nearB
    print("  仍停在浅色(A) : %6d (%.1f%%)" % (nearA, 100.0 * nearA / n))
    print("  已到深色(B)   : %6d (%.1f%%)" % (nearB, 100.0 * nearB / n))
    print("  处于中间态    : %6d (%.1f%%)" % (mid, 100.0 * mid / n))

    # 分块进度（每块算「相对浅色的推进度」）
    H, W = dAB.shape
    gs = 16
    prog = np.where(changed, dA / np.maximum(dAB, 1), np.nan).astype(np.float32)
    blocks = []
    for i in range(0, H - gs + 1, gs):
        for j in range(0, W - gs + 1, gs):
            blk = prog[i:i + gs, j:j + gs]
            ok = ~np.isnan(blk)
            if ok.sum() < blk.size * 0.5:
                continue
            blocks.append((float(blk[ok].mean()), i, j))
    if blocks:
        arr = np.array([x[0] for x in blocks])
        print("\n分块推进度（0=还没动, 1=已到位）: 均值 %.3f  标准差 %.3f  min %.3f  max %.3f"
              % (arr.mean(), arr.std(), arr.min(), arr.max()))
        # 明显偏离全局的块（>25% 偏差且块内像素够多）
        odd = [x for x in blocks if abs(x[0] - arr.mean()) > 0.25]
        print("  偏离全局 >25%% 的块: %d / %d" % (len(odd), len(blocks)))
        for p, i, j in sorted(odd, key=lambda t: -abs(t[0] - arr.mean()))[:8]:
            print("     (x=%4d,y=%4d) 进度 %.2f" % (j, i, p))
    print("\n（提示：整屏均匀淡化时，分块进度应彼此接近、且都落在 0~1 之间）")


if __name__ == "__main__":
    main()
