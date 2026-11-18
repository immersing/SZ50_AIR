# -*- coding: utf-8 -*-
"""批二：系统设置（clashui）从 iframe 改成内联
   这页比较特殊：自带 10.5KB 内联样式 + 8.9KB 内联脚本，且 HTML 用了内联事件属性
   → 样式抽成 air-system.css、脚本抽成 air-system.js（加 IIFE 隔离顶层声明 + 暴露内联事件用的函数）
"""
import io, re, sys

fails = []

def load(p):
    raw = io.open(p, 'r', encoding='utf-8', newline='').read()
    return raw, raw.replace('\r\n', '\n'), (raw.count('\n') - raw.count('\r\n'))

def save(p, s, lf):
    io.open(p, 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n') if lf == 0 else s)

raw, src, lf = load('ui/inner-pages/system.html')

# ---------- 1) 抽出内联样式 ----------
st = re.search(r'<style[^>]*>(.*?)</style>', src, re.S)
css = st.group(1).strip()
save('ui/air-system.css', css + '\n', lf)
print('ok  ui/air-system.css（%d 字节）' % len(css))

# ---------- 2) 抽出内联脚本（第 2 个；第 1 个只是给内嵌页加 class，不需要） ----------
scripts = re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', src, re.S)
js = scripts[1].strip()
fn_names = ['toggleSFP', 'showConfirmation', 'hideConfirmation']
expose = ''.join('window.%s=%s;' % (n, n) for n in fn_names if re.search(r'function\s+%s\s*\(' % n, js))
wrapped = ('/* 系统设置页逻辑（从内联脚本抽出）：包一层 IIFE 避免与其它分页脚本的顶层声明冲突；\n'
           '   HTML 里用了 onchange/onclick 内联事件，所以把用到的函数挂到 window 上。 */\n'
           '(function(){\n' + js + '\n' + expose + '\n})();\n')
save('ui/air-system.js', wrapped, lf)
print('ok  ui/air-system.js（%d 字节，暴露：%s）' % (len(wrapped), expose))

# ---------- 3) 取出要内联的 DOM（去掉页头 h1） ----------
b = re.search(r'<body[^>]*>(.*)</body>', src, re.S)
body = b.group(1)
body = re.sub(r'<script[^>]*>.*?</script>', '', body, flags=re.S)      # 去掉脚本（已抽成文件）
shell = re.search(r'<div class="air-system-shell">(.*)</div>\s*$', body, re.S)
inner = shell.group(1) if shell else body
inner = re.sub(r'<h1[^>]*>.*?</h1>', '', inner, count=1, flags=re.S).strip()   # 用主界面页头
inner = re.sub(r'<header[^>]*>.*?</header>', '', inner, count=1, flags=re.S).strip()

# ---------- 4) 替换 index.html 的 clashui-section ----------
raw2, s, lf2 = load('ui/index.html')
start = s.find('<section id="clashui-section" hidden>')
end = s.find('</section>', start)
if start < 0 or end < 0:
    print('!! 找不到 clashui-section')
    sys.exit(1)
new = ('<section id="clashui-section" hidden><div class="panel-heading"><h2>系统设置</h2>'
       '<p>设备运行与系统管理</p></div><div class="air-system-shell air-inner">' + inner + '</div></section>')
s = s[:start] + new + s[end + len('</section>'):]

# 引入 air-system.css
if 'air-system.css' not in s:
    s = s.replace('</head>', '<link rel="stylesheet" href="/air-system.css?v=1.0"></head>', 1)
    print('ok  index.html 引入 air-system.css')

# 加入按需加载映射
if 'air-system.js' not in s:
    p = 'ui/air-ui.js'; r, u, lfu = load(p)
    if 'clashui:' not in u:
        u = u.replace('chargeweb:"air-charge.js?v=2.16"', 'chargeweb:"air-charge.js?v=2.16",clashui:"air-system.js?v=1.0"', 1)
        save(p, u, lfu)
        print('ok  air-ui.js 加入 clashui 的脚本映射')
save('ui/index.html', s, lf2)
print('ok  clashui-section 已内联（%d 字符）' % len(inner))

if fails:
    print('!! %s' % fails)
new_len = len(s)
print()
print('index.html: %d 字符' % new_len)
