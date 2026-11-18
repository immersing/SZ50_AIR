# -*- coding: utf-8 -*-
"""对比改前/改后的主题观感：① 计算值（颜色归一化后比）② 截图逐像素
用法： py -3.13 .tools/theme_diff.py
期望：计算值零差异（除新增按钮）；像素差异只出现在右上角工具栏那一小片。
"""
import json
import re
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
before = json.loads((ROOT / ".tools/_theme_before.json").read_text(encoding="utf-8"))
after = json.loads((ROOT / ".tools/_theme_after.json").read_text(encoding="utf-8"))

NUM = re.compile(r"-?\d*\.?\d+")
CTX = re.compile(r"rgba?\(([^)]*)\)|color\(srgb ([^)]*)\)|oklab\(([^)]*)\)")


def norm(text):
    """把计算值里所有颜色统一成 C(r,g,b,a)（0~255），其余数字保留一位小数。"""
    if not text:
        return ""

    def repl(m):
        if m.group(3) is not None:
            return "OKLAB"
        body = (m.group(1) or m.group(2) or "").strip()
        parts = [p for p in re.split(r"[ ,/]+", body) if p]
        if len(parts) < 3:
            return m.group(0)
        try:
            vals = [round(float(p) * 255, 1) if ("." in parts[0] or parts[0] in ("0", "1"))
                    else round(float(p), 1) for p in parts[:3]]
            a = round(float(parts[3]), 2) if len(parts) > 3 else 1.0
        except ValueError:
            return m.group(0)
        if a == 0:                                   # 全透明色：颜色分量无意义，统一化
            return "C(0,0,0,0)"
        return "C(%s,%s,%s,%s)" % (round(vals[0]), round(vals[1]), round(vals[2]), a)

    t = CTX.sub(repl, text)
    return NUM.sub(lambda m: str(round(float(m.group(0)), 1)), t)


diffs = 0
for mode in ("light", "dark"):
    for sel, arr in before[mode].items():
        arr2 = after[mode].get(sel, [])
        if len(arr) != len(arr2):
            print(f"[{mode}] {sel}: 元素数 {len(arr)} -> {len(arr2)}（新增按钮，正常）")
        for i, (ea, eb) in enumerate(zip(arr, arr2)):
            for k in ea:
                if k == "__rect" or k in ("backgroundColor", "color"):
                    continue                                  # 由像素对比兜住
                if norm(ea[k]) != norm(eb.get(k)):
                    diffs += 1
                    print(f"[{mode}] {sel}[{i}].{k}:\n   前 {ea[k][:150]}\n   后 {eb.get(k, '')[:150]}")
print("\n计算值差异（不含 rect/纯色）：", diffs)

# ---- 像素对比 ----
print("\n== 截图逐像素对比（canvas 已隐藏；差异应只在右上角工具栏）==")
for mode in ("light", "dark"):
    a = Image.open(ROOT / (".tools/_theme_before_%s.png" % mode)).convert("RGB")
    b = Image.open(ROOT / (".tools/_theme_after_%s.png" % mode)).convert("RGB")
    if a.size != b.size:
        print(f"[{mode}] 尺寸不同 {a.size} vs {b.size}")
        continue
    d = ImageChops.difference(a, b).convert("L")
    bbox = d.getbbox()
    data = list(d.getdata())
    tot = len(data)
    px6 = sum(1 for p in data if p > 6)
    px2 = sum(1 for p in data if p > 2)
    mx = max(data)
    print(f"[{mode}] 最大灰阶差 {mx}；>2 的像素 {px2}，>6 的 {px6} / {tot}  包围盒 {bbox}")
    if bbox:
        # 按列统计差异集中区
        w, h = d.size
        cols = [0] * w
        for x in range(0, w, 4):
            for y in range(0, h, 4):
                if d.getpixel((x, y)) > 6:
                    cols[x] += 1
        xs = [x for x, c in enumerate(cols) if c > 0]
        if xs:
            print(f"        差异列范围: x {min(xs)} ~ {max(xs)}（画面宽 {w}；工具栏在右侧）")
