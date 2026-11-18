# -*- coding: utf-8 -*-
"""修正批一：用「相邻 section 边界」定位，重做 monitor/devices/proxyweb/chargeweb 四个内联段

上一版的正则踩了两个坑：
  · 提取 main 用非贪婪 (.*?) —— 页面内部有嵌套 </main> 就提前截断
  · 替换 section 用非贪婪 —— 代理页内容里自带 <section class="proxy-card">，闭合标签插错位置
本版：提取用贪婪，替换用「下一个 section 起点」作为右边界。
"""
import io, re, sys

fails = []


def load(p):
    raw = io.open(p, 'r', encoding='utf-8', newline='').read()
    return raw, raw.replace('\r\n', '\n'), (raw.count('\n') - raw.count('\r\n'))


def save(p, s, lf_only):
    io.open(p, 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n') if lf_only == 0 else s)


# 顺序：section 名 → (内联页文件名, 标题, 副标题, 去掉的页头正则, 下一个 section 的 id)
PLAN = [
    ('monitor-section', 'monitor', '状态监测', '资源状态与温度历史', r'<header class="air-page-header">.*?</header>', 'devices-section', 'monitor'),
    ('devices-section', 'devices', '连接设备', '在线状态、IP 与设备备注', r'<header class="devices-hero">.*?</header>', 'proxyweb-section', 'devices'),
    ('proxyweb-section', 'proxy', '代理设置', '透明代理与节点管理', r'<header class="proxy-hero">.*?</header>', 'chargeweb-section', 'proxy'),
    ('chargeweb-section', 'charge', '电池设置', '智能充电规则与电池健康', r'<header class="air-page-header">.*?</header>', 'atweb-section', 'charge'),
]

raw, s, lf = load('ui/index.html')
print('=== 重做内联段（按相邻 section 边界定位）===')
for sec, page, title, sub, hero_re, next_sec, jsname in PLAN:
    _, src, _ = load('ui/inner-pages/%s.html' % page)
    m = re.search(r'<main[^>]*>(.*)</main>', src, re.S)          # 贪婪：取最后一个 </main>
    if not m:
        fails.append('%s 提取失败' % page)
        continue
    body = re.sub(hero_re, '', m.group(1), count=1, flags=re.S).strip()
    if page == 'charge':   # charge 页后续由 air-charge.js 挂载，去掉空页头
        body = re.sub(r'<header class="air-page-header">.*?</header>', '', body, count=1, flags=re.S).strip()

    start = s.find('<section id="%s" hidden>' % sec)
    end = s.find('<section id="%s"' % next_sec)
    if start < 0 or end < 0 or end <= start:
        # 特殊情况：chargeweb 的下一个可能是别的；退一步找它自己的闭合
        fails.append('%s 边界定位失败 (start=%d end=%d)' % (sec, start, end))
        continue
    new = ('<section id="%s" hidden><div class="panel-heading"><h2>%s</h2><p>%s</p></div>'
           '<main class="%s-shell">%s</main></section>\n' % (sec, title, sub, jsname, body))
    s = s[:start] + new + s[end:]
    print('  ok  %-18s 段长 %-6d（%s）' % (sec, len(body), title))

# 校验：JS 引用的元素是否都在
print()
print('=== 校验 JS 元素引用 ===')
for sec, page, *_ in PLAN:
    i = s.find('<section id="%s" hidden>' % sec)
    j = s.find('<section id="', i + 10)
    seg = s[i:j] if j > i else s[i:]
    _, js, _ = load('ui/air-%s.js' % page)
    refs = sorted(set(re.findall(r"(?:getElementById|querySelector)\('#?([A-Za-z0-9_-]+)'", js)))
    ids = set(re.findall(r'id="([^"]+)"', seg))
    miss = [r for r in refs if r not in ids and r != sec]
    print('  %-16s 段长 %-6d 缺失: %s' % (sec, len(seg), miss if miss else '无 ✓'))

if fails:
    print()
    print('!! 失败：')
    for f in fails:
        print('   -', f)
    sys.exit(1)

save('ui/index.html', s, lf)
print()
print('index.html: %d 字符' % len(s))
