# -*- coding: utf-8 -*-
"""批三：三个原厂大页（网络与SIM / 流量管理 / WiFi设置）从 iframe 改成内联

结构一致：body 26~34KB + 单独的内联 style + 内联 script(20~27KB)。
做法：
  1. body 内联进 section（去掉页头、去掉 script 标签）
  2. 内联 style → ui/air-page-<key>.css
  3. 内联 script → ui/air-page-<key>.js，并做两件事：
       · 包 IIFE（这些脚本有几十个顶层声明，不隔离必与其它页冲突）
       · 拦截 DOMContentLoaded 的注册 —— 脚本是动态加载的，那时该事件早已过去，
         拦截后改为"立即执行"（这是上一轮系统设置页卡在"读取中…"的根因）
  4. index.html 引用 CSS、切页时动态加载 JS
"""
import io, re, sys

fails = []


def load(p):
    raw = io.open(p, 'r', encoding='utf-8', newline='').read()
    return raw, raw.replace('\r\n', '\n'), (raw.count('\n') - raw.count('\r\n'))


def save(p, s, lf):
    io.open(p, 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n') if lf == 0 else s)


#（section, 源页, 标题, 副标题, 文件 key, 下一个 section）
PLAN = [
    ('clashweb-section', 'sim', '网络与 SIM', '网络模式与 SIM 卡槽', 'sim', 'usbmodeweb-section'),
    ('usbmodeweb-section', 'z50_air_wifi', 'Wi-Fi 设置', '无线连接与热点配置', 'wifi', 'tfcweb-section'),
    ('tfcweb-section', 'liuliang', '流量管理', '流量使用与统计配置', 'liuliang', 'clashui-section'),
]

WRAP_HEAD = '''/* %s 页逻辑（从原内联脚本抽出）
   · IIFE 隔离：这些脚本有几十个顶层声明，不隔离会和其它分页/主界面冲突
   · DOMContentLoaded 拦截：脚本是「切到该页时才动态加载」的，那时该事件早已触发，
     拦截后改为立即执行，否则页面会停在初始的"读取中"状态 */
(function(){
  var _ael = document.addEventListener.bind(document), _wrap = true;
  document.addEventListener = function(t, fn, o){
    if (_wrap && t === 'DOMContentLoaded') {
      if (document.readyState === 'loading') { return _ael(t, fn, o); }
      try { fn(); } catch (e) { console.error('[page-init]', e); }
      return;
    }
    return _ael(t, fn, o);
  };
'''


def wrap(js, key):
    return WRAP_HEAD % key + js.rstrip() + '''
  document.addEventListener = _ael; _wrap = false;
})();
'''


raw_i, idx, lf_i = load('ui/index.html')
print('=== 逐页内联 ===')
for sec, page, title, sub, key, nxt in PLAN:
    _, src, lf = load('ui/inner-pages/%s.html' % page)

    st = re.search(r'<style[^>]*>(.*?)</style>', src, re.S)
    css = (st.group(1) if st else '').strip()
    scripts = re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', src, re.S)
    js = scripts[1] if len(scripts) > 1 else ''

    b = re.search(r'<body[^>]*>(.*)</body>', src, re.S)
    body = b.group(1) if b else ''
    body = re.sub(r'<script[^>]*>.*?</script>', '', body, flags=re.S)          # 脚本已抽出
    body = re.sub(r'<style[^>]*>.*?</style>', '', body, flags=re.S)
    body = re.sub(r'<header[^>]*air-page-header[^>]*>.*?</header>', '', body, count=1, flags=re.S)
    body = body.strip()

    if not css or not js or not body:
        fails.append('%s 提取不完整 css=%d js=%d body=%d' % (page, len(css), len(js), len(body)))
        continue

    save('ui/air-page-%s.css' % key, css + '\n', lf)
    save('ui/air-page-%s.js' % key, wrap(js, key), lf)
    print('  ok  %-12s body %-6d  css %-6d  js %-6d' % (page, len(body), len(css), len(js)))

    # 替换 section（用下一个 section 起点做右边界，避免内容里的嵌套标签干扰）
    start = idx.find('<section id="%s" hidden>' % sec)
    end = idx.find('<section id="%s"' % nxt)
    if start < 0 or end <= start:
        fails.append('%s 边界定位失败' % sec)
        continue
    new = ('<section id="%s" hidden><div class="panel-heading"><h2>%s</h2><p>%s</p></div>'
           '<main class="%s-shell air-inner">%s</main></section>\n' % (sec, title, sub, key, body))
    idx = idx[:start] + new + idx[end:]

# 引用 CSS + wifi 页的外部脚本
css_links = ''
for k in ('sim', 'wifi', 'liuliang'):
    if 'air-page-%s.css' % k not in idx:
        css_links += '<link rel="stylesheet" href="/air-page-%s.css?v=1.0">' % k
if css_links:
    idx = idx.replace('</head>', css_links + '</head>', 1)
    print('  ok  引入 3 个页面样式表')

# wifi 页依赖的外部脚本
for dep in ('air-wifi-radar.css', 'air-security.js', 'air-wifi-radar.js'):
    if dep not in idx:
        if dep.endswith('.css'):
            idx = idx.replace('</head>', '<link rel="stylesheet" href="/%s?v=2.27">' % dep + '</head>', 1)
        else:
            idx = idx.replace('</body>', '<script src="/%s?v=2.12"></script>' % dep + '</body>', 1)
        print('  ok  引入依赖 %s' % dep)

save('ui/index.html', idx, lf_i)

# 切页时动态加载三页脚本
_, ui_js, lf_u = load('ui/air-ui.js')
if 'air-page-sim.js' not in ui_js:
    old = 'clashui:"air-system.js?v=1.5"'
    new = ('clashui:"air-system.js?v=1.5",clashweb:"air-page-sim.js?v=1.0",'
           'usbmodeweb:"air-page-wifi.js?v=1.0",tfcweb:"air-page-liuliang.js?v=1.0"')
    if ui_js.count(old) != 1:
        fails.append('airPageJs 锚点 %d' % ui_js.count(old))
    else:
        ui_js = ui_js.replace(old, new, 1)
        save('ui/air-ui.js', ui_js, lf_u)
        print('  ok  airPageJs 加入三个页面的脚本映射')

if fails:
    print()
    print('!! 问题：')
    for f in fails:
        print('   -', f)
    sys.exit(1)
print()
print('批三内联完成；index.html 现在 %d 字符' % len(idx))
