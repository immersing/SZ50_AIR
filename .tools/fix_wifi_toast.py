# -*- coding: utf-8 -*-
"""WiFi 页三个问题的修复：
 ① 「读取失败」：JS 里 wifiIcon.className=... 没有容错，而 #wifi-icon 元素在内联时随页头一起丢了
    → 抛 TypeError → Promise 链中断 → 显示"读取失败"，后面的信道选项填充也不再执行。
 ② 「信道不可选」：同源 —— 初始化中断，channel-select 的 option 没被填上。
 ③ 「按钮不对应」：id="toast"/"toast-text" 在 sim / wifi / liuliang 三页各有一份，
    getElementById('toast') 永远返回第一份（网络与SIM 页的）→ 其它页的提示跑到别页去了。
    做法：给每页的 toast 独立 id（sim 保持 toast，wifi→wifi-toast，liuliang→liu-toast），
    JS 引用与 CSS 选择器同步。
"""
import re

def load(p):
    raw = open(p, 'rb').read()
    return raw.decode('utf-8'), (b'\r\n' in raw)

def save(p, t, crlf):
    open(p, 'wb').write((t.replace('\n', '\r\n') if crlf else t).encode('utf-8'))

# ---------- ① wifi 页 JS：wifiIcon 容错 ----------
print('=== ① wifi 页 JS 的 wifiIcon 容错 ===')
p = 'ui/air-page-wifi.js'
t, crlf = load(p)
n = len(re.findall(r'(?<!if \()wifiIcon\.className', t))
t2 = re.sub(r'(?m)^(\s*)wifiIcon\.className', r'\1if (wifiIcon) wifiIcon.className', t)
# 已有的 if (wifiIcon) 写法不要重复加
t2 = t2.replace('if (wifiIcon) if (wifiIcon) ', 'if (wifiIcon) ')
save(p, t2, crlf)
back, _ = load(p)
print('   加了容错的调用:', len(re.findall(r'if \(wifiIcon\) wifiIcon\.className', back)), '处')
assert 'if (wifiIcon) if (wifiIcon)' not in back

# ---------- ② toast id 改名 ----------
print()
print('=== ② toast id 改名（消除跨页冲突） ===')
p = 'ui/index.html'
t, crlf = load(p)
s_wifi = t.find('id="usbmodeweb-section"')
s_liu = t.find('id="tfcweb-section"')
s_end = t.find('id="clashui-section"')
assert 0 < s_wifi < s_liu < s_end, 'section 顺序异常'

def patch_range(t, a, b, pairs, label):
    seg = t[a:b]
    for old, new in pairs:
        c = seg.count(old)
        assert c == 1, '!! %s 里 %r 出现 %d 次' % (label, old, c)
        seg = seg.replace(old, new, 1)
    return t[:a] + seg + t[b:]

t = patch_range(t, s_wifi, s_liu, [('id="toast-text"', 'id="wifi-toast-text"'),
                                   ('id="toast"', 'id="wifi-toast"')], 'wifi 页')
t = patch_range(t, s_liu, s_end, [('id="toast-text"', 'id="liu-toast-text"'),
                                  ('id="toast"', 'id="liu-toast"')], 'liuliang 页')
save(p, t, crlf)
back, _ = load(p)
for k, want in [('id="wifi-toast"', 1), ('id="liu-toast"', 1), ('id="toast"', 1)]:
    got = back.count(k + '>')
    print('   %-18s %d 处' % (k, got))
assert back.count('id="wifi-toast"') == 1 and back.count('id="liu-toast"') == 1

# JS 引用
for f, pref in [('ui/air-page-wifi.js', 'wifi-toast'), ('ui/air-page-liuliang.js', 'liu-toast')]:
    t, crlf = load(f)
    a = len(re.findall(r"getElementById\(\s*['\"]toast['\"]\s*\)", t))
    b = len(re.findall(r"getElementById\(\s*['\"]toast-text['\"]\s*\)", t))
    t = re.sub(r"getElementById\(\s*['\"]toast-text['\"]\s*\)", "getElementById('%s-text')" % pref, t)
    t = re.sub(r"getElementById\(\s*['\"]toast['\"]\s*\)", "getElementById('%s')" % pref, t)
    save(f, t, crlf)
    back, _ = load(f)
    assert "'toast'" not in back.replace("'%s'" % pref, '').replace('"toast"', '')
    print('   %-22s toast 引用 %d → %s，toast-text 引用 %d' % (f.replace('ui/', ''), a, pref, b))

# CSS 选择器
for f, sel in [('ui/air-page-sim.css', '#toast'), ('ui/air-page-wifi.css', '#wifi-toast'),
               ('ui/air-page-liuliang.css', '#liu-toast')]:
    t, crlf = load(f)
    hits = re.findall(r'(?m)^([ \t]*)\.toast\b', t)
    if not hits:
        print('   %-22s （无顶层 .toast 规则）' % f.replace('ui/', ''))
        continue
    t = re.sub(r'(?m)^([ \t]*)\.toast\b', lambda m: m.group(1) + sel, t)
    save(f, t, crlf)
    print('   %-22s %d 条 .toast 规则 → %s' % (f.replace('ui/', ''), len(hits), sel))
print('\n全部完成')
