# -*- coding: utf-8 -*-
"""从 air-dark.css 提取「深色规则里出现过」的选择器，评估把它并成 :is(...) 后能覆盖多少元素。
目的：兜底 transition 从 `*`（1452 个元素）缩到「真正有深色覆盖规则的元素」。
用法： py -3.13 -W ignore .tools/theme_union_probe.py
"""
import json
import os
import re
import time

from playwright.sync_api import sync_playwright

BASE = os.path.join("C:\\Users\\19835\\Desktop", "SZ50_AIR_远程工具", "ui")
PORT = 8099


def extract():
    raw = open(os.path.join(BASE, "air-dark.css"), encoding="utf-8").read()
    s = re.sub(r'/\*.*?\*/', ' ', raw, flags=re.S)      # 先剥掉注释，避免把注释文本当选择器
    blocks = re.findall(r'([^{}]+)\{([^{}]*)\}', s)
    sels = set()
    skipped = {"bare": 0, "pseudo": 0, "combinator": 0}
    for sel, body in blocks:
        if 'data-theme="dark"' not in sel:
            continue
        for one in sel.split(","):
            one = one.strip()
            if 'data-theme="dark"' not in one:
                continue
            rel = re.sub(r'html\[data-theme="dark"\]', "", one).strip()
            if not rel:
                skipped["bare"] += 1
                continue
            if "::before" in rel or "::after" in rel:
                skipped["pseudo"] += 1
                continue
            if rel[0] in ">+~":
                skipped["combinator"] += 1
                rel = rel.lstrip(">+~ ").strip()   # 宽松处理：多覆盖无害
            if not rel:
                skipped["bare"] += 1
                continue
            sels.add(rel)
    return sorted(sels), skipped


def main():
    sels, skipped = extract()
    print("提取到深色规则选择器 %d 个（跳过 %s）" % (len(sels), skipped))
    union = ":is(%s)" % ",".join(sels)
    print("并集选择器长度: %d 字符" % len(union))
    print("前 12 个:", sels[:12])

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 1440, "height": 900})
        pg.goto("http://127.0.0.1:%d/index.html" % PORT, wait_until="load")
        time.sleep(2.0)
        n_all = pg.evaluate("() => document.querySelectorAll('*').length")
        n_union = pg.evaluate("(u) => document.querySelectorAll(u).length", union)
        print("\nDOM 元素总数          : %d" % n_all)
        print("并集匹配的元素数      : %d  (%.0f%% of DOM)" % (n_union, 100.0 * n_union / n_all))
        # 并集之外的元素里，有没有「自身 class 与颜色有关」的
        rest = pg.evaluate("""(u) => {
          const inSet = new Set([...document.querySelectorAll(u)]);
          const out = [];
          for (const e of document.querySelectorAll('*')) {
            if (!inSet.has(e)) out.push(e.tagName.toLowerCase() + (typeof e.className === 'string' && e.className ? '.' + e.className.split(' ')[0] : ''));
          }
          const c = {};
          for (const x of out) c[x] = (c[x] || 0) + 1;
          return Object.entries(c).sort((a, b) => b[1] - a[1]).slice(0, 20);
        }""", union)
        print("\n未被覆盖的元素的 tag/首类 top20:")
        for k, v in rest:
            print("   %-34s %5d" % (k, v))
        b.close()


if __name__ == "__main__":
    main()
