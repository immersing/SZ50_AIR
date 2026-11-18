# -*- coding: utf-8 -*-
"""生成「主题切换兜底过渡」的精确选择器并集，并写回 air-dark.css。
原理：兜底 transition 只需要加在「深色规则里出现过的元素」上（这些才是写死颜色、需要平滑的），
      而不是全站 `*`（其中大半只是继承 color、由 --air-mix 变量自动逐帧渐变）。
用法： py -3.13 -W ignore .tools/gen_theme_fade_union.py [--dry]
"""
import os
import re
import sys

BASE = os.path.join("C:\\Users\\19835\\Desktop", "SZ50_AIR_远程工具", "ui")
DARK = os.path.join(BASE, "air-dark.css")
SOURCES = ["air-dark.css", "air-role.css"]
DROP_PSEUDO = ("hover", "focus", "focus-visible", "focus-within", "active", "disabled", "checked")
NL = "\r\n"


def split_top(sel):
    """按顶层逗号切分选择器（忽略括号内的逗号）。"""
    out, depth, cur = [], 0, ""
    for ch in sel:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return out


def strip_trailing_pseudo(sel):
    """去掉结尾的状态伪类（:hover 等）——保留基础元素，多覆盖无害。"""
    while True:
        m = re.search(r":(%s)(\([^()]*\))?$" % "|".join(DROP_PSEUDO), sel)
        if not m:
            return sel
        sel = sel[:m.start()].strip()


def extract():
    sels = set()
    for f in SOURCES:
        raw = open(os.path.join(BASE, f), encoding="utf-8", newline="").read()
        s = re.sub(r"/\*.*?\*/", " ", raw, flags=re.S)
        for sel, _body in re.findall(r"([^{}]+)\{([^{}]*)\}", s):
            if 'data-theme="dark"' not in sel:
                continue
            for one in split_top(sel):
                one = one.strip()
                if 'data-theme="dark"' not in one:
                    continue
                rel = re.sub(r'html\[data-theme="dark"\]', "", one).strip()
                rel = strip_trailing_pseudo(rel)
                if not rel or "::" in rel or ":before" in rel or ":after" in rel:
                    continue
                if rel[0] in ">+~":
                    rel = rel.lstrip(">+~ ").strip()
                if not rel:
                    continue
                sels.add(rel)
    return sorted(sels)


def build():
    sels = extract()
    body = ("html.air-theme-fading :is(" + NL + "  "
            + ("," + NL + "  ").join(sels) + NL + ")")
    css = open(DARK, encoding="utf-8", newline="").read()
    old = "html.air-theme-fading *:not(body) {"
    assert css.count(old) == 1, "锚点不唯一: %d" % css.count(old)
    note = ("/* 兜底范围 = 全站深色规则里出现过的选择器并集（%d 项，由 "
            ".tools/gen_theme_fade_union.py 生成）。" + NL
            + "   只给「真的有深色覆盖规则（=写死颜色、需要平滑）」的元素加过渡，不再给全站 1452 个" + NL
            + "   元素白付动画成本（其中大半只是继承 color，已由 --air-mix 变量自动逐帧渐变）。" + NL
            + "   改了 air-dark.css / air-role.css 的深色规则后，重跑该脚本再生成。 */" + NL) % len(sels)
    css = css.replace(old, note + body + " {", 1)
    return css, sels


def main():
    css, sels = build()
    print("选择器并集 %d 项，文本 %d 字符" % (len(sels), len(",".join(sels))))
    if "--dry" in sys.argv:
        print("（dry run，未写入）")
        return
    open(DARK, "w", encoding="utf-8", newline="").write(css)
    print("已写入", DARK)


if __name__ == "__main__":
    main()
