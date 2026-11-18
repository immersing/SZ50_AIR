# -*- coding: utf-8 -*-
"""批一：把「连接设备 / 代理设置 / 电池设置」从 iframe 改成内联

统一做法（见 .tools/integration_progress.md）：
  HTML 内联到 section；补 CSS 引用；JS 用「切到该页时动态加载」（零改造 + 天然按需）；
  顶层声明有冲突的文件加 IIFE 包裹；轮询条件加 section 可见性判断。
"""
import io, re, sys

fails = []


def load(p):
    raw = io.open(p, 'r', encoding='utf-8', newline='').read()
    return raw, raw.replace('\r\n', '\n'), (raw.count('\n') - raw.count('\r\n'))


def save(p, s, lf_only):
    io.open(p, 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n') if lf_only == 0 else s)


# ============ 1) 提取三个内联页的 main 内容（去掉在内嵌时就被隐藏的页头） ============
print('=== 提取内联 DOM ===')
PAGES = [('devices', 'devices-section', r'<header class="devices-hero">.*?</header>'),
         ('proxy', 'proxyweb-section', r'<header class="proxy-hero">.*?</header>'),
         ('charge', 'chargeweb-section', r'<header class="air-page-header">.*?</header>')]
bodies = {}
for name, sec, hero_re in PAGES:
    _, src, _ = load('ui/inner-pages/%s.html' % name)
    m = re.search(r'<main[^>]*>(.*?)</main>', src, re.S)
    if not m:
        fails.append('%s 找不到 main' % name)
        continue
    body = m.group(1)
    body2 = re.sub(hero_re, '', body, count=1, flags=re.S)
    bodies[name] = body2.strip()
    print('  ok  %s：%d 字符（去掉页头%s）' % (name, len(bodies[name]), '✓' if len(body2) != len(body) else '（无页头）'))

if fails:
    print('!! 提取失败：%s' % fails)
    sys.exit(1)

# ============ 2) index.html：替换三个 section + 补 CSS ============
print()
print('=== ui/index.html ===')
raw, s, lf = load('ui/index.html')
for name, sec, _ in PAGES:
    old = ('<section id="%s" hidden><div class="panel-heading"><h2>%s</h2></div>'
           '<div class="info-card frame-card"><iframe id="%s" data-target="/html/%s.html" title="%s" height="800"></iframe></div></section>')
    # 依次尝试几种标题写法
    done = False
    for title in ('连接设备', '代理设置', '电池设置'):
        cand = old % (sec, title, name if name != 'proxy' else 'proxyweb', name, title)
        if s.count(cand) == 1:
            new = '<section id="%s" hidden><div class="panel-heading"><h2>%s</h2></div><main class="%s-shell">%s</main></section>' % (
                sec, title, {'devices': 'devices', 'proxy': 'proxy', 'charge': 'charge'}[name], bodies[name])
            s = s.replace(cand, new, 1)
            print('  ok  %s-section 已内联（%s）' % (sec, title))
            done = True
            break
    if not done:
        # 退一步：只按 iframe 定位替换
        pat = re.compile(r'<section id="%s" hidden>(.*?)</section>' % sec, re.S)
        m = pat.search(s)
        if m:
            head = re.search(r'<div class="panel-heading">.*?</div>', m.group(1), re.S)
            title = re.search(r'<h2>(.*?)</h2>', head.group(0)).group(1) if head else ''
            new = '<section id="%s" hidden>%s<main class="%s-shell">%s</main></section>' % (
                sec, head.group(0) if head else '', name, bodies[name])
            s = s[:m.start()] + new + s[m.end():]
            print('  ok  %s-section 已内联（按 iframe 定位，标题=%s）' % (sec, title))
        else:
            fails.append('%s-section 未找到' % sec)

# 补 CSS 引用（主界面原先没有引入这三页的样式）
add_css = ''
for cssf in ('air-devices.css', 'air-proxy.css', 'air-charge.css'):
    if cssf not in s:
        add_css += '<link rel="stylesheet" href="/%s?v=2.2">' % cssf
if add_css:
    s = s.replace('</head>', add_css + '</head>', 1)
    print('  ok  补入样式表：%s' % add_css.replace('<link rel="stylesheet" href="/', '').replace('"></link>', ''))
save('ui/index.html', s, lf)
print('     index.html: %d -> %d 字节' % (len(raw), len(s)))

# ============ 3) air-devices.js：IIFE 包裹 + 轮询可见性 ============
print()
print('=== ui/air-devices.js ===')
raw, s, lf = load('ui/air-devices.js')
if not s.lstrip().startswith('(function'):
    s = "(function(){\n" + s.rstrip('\n') + "\n})();\n"
    print('  ok  加 IIFE 包裹（避免与 air-monitor.js 的顶层 render 等重名冲突）')
old_poll = "setInterval(()=>{if(!document.hidden)load();},2000);"
new_poll = "setInterval(()=>{const _s=document.getElementById('devices-section');if((!_s||!_s.hidden)&&!document.hidden)load();},2000);"
if s.count(old_poll) == 1:
    s = s.replace(old_poll, new_poll, 1)
    print('  ok  轮询只在「连接设备」可见时请求')
else:
    fails.append('devices 轮询锚点 %d' % s.count(old_poll))
save('ui/air-devices.js', s, lf)
print('     air-devices.js: %d -> %d 字节' % (len(raw), len(s)))

# ============ 4) air-proxy.js：轮询可见性 ============
print()
print('=== ui/air-proxy.js ===')
raw, s, lf = load('ui/air-proxy.js')
old_poll2 = "setInterval(loadStatus, 15000);"
new_poll2 = "setInterval(function(){const _s=document.getElementById('proxyweb-section');if((!_s||!_s.hidden)&&!document.hidden)loadStatus();},15000);"
if s.count(old_poll2) == 1:
    s = s.replace(old_poll2, new_poll2, 1)
    print('  ok  轮询只在「代理设置」可见时请求')
else:
    fails.append('proxy 轮询锚点 %d' % s.count(old_poll2))
save('ui/air-proxy.js', s, lf)

# ============ 5) air-ui.js：切页时动态加载对应脚本 ============
print()
print('=== ui/air-ui.js ===')
raw, s, lf = load('ui/air-ui.js')
if 'airPageJs' not in s:
    s = ('var airFrameLru=[];var airPageJs={devices:"air-devices.js?v=2.21",proxyweb:"air-proxy.js?v=1.2",'
         'chargeweb:"air-charge.js?v=2.16"};\n' + s.split('var airFrameLru=[];\n', 1)[-1])
    hook = "if(window['airStart_'+name]){try{window['airStart_'+name]();}catch(e){}}"
    newhook = (hook + "var _pj=airPageJs[name];"
               "if(_pj&&!window['__airPj_'+name]){window['__airPj_'+name]=1;"
               "var _sc=document.createElement('script');_sc.src='/'+_pj;document.body.appendChild(_sc);}")
    if s.count(hook) == 1:
        s = s.replace(hook, newhook, 1)
        print('  ok  切页时按需注入子页面脚本')
    else:
        fails.append('air-ui 钩子锚点 %d' % s.count(hook))
save('ui/air-ui.js', s, lf)

if fails:
    print()
    print('!! 有问题：')
    for f in fails:
        print('   -', f)
    sys.exit(1)
print()
print('批一内联完成（连接设备 / 代理设置 / 电池设置）')
