# -*- coding: utf-8 -*-
"""① iframe 驻留数限制（切走的老页面直接卸载，别让它们的轮询在后台白耗 CPU）
   ② 降级逻辑不再"加回模糊"（那是反向优化），只减粒子
"""
import io, sys

fails = []


def load(p):
    raw = io.open(p, 'r', encoding='utf-8', newline='').read()
    return raw, raw.replace('\r\n', '\n'), (raw.count('\n') - raw.count('\r\n'))


def save(p, s, lf_only):
    io.open(p, 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n') if lf_only == 0 else s)


# ---------- 1) air-ui.js：iframe LRU ----------
print('=== ui/air-ui.js ===')
raw, s, lf = load('ui/air-ui.js')
old = "if(frame&&frame.dataset.loadedVersion!=='2.14'){const source=new URL(frame.dataset.src,window.location.href);if(frame.dataset.target.startsWith('/')||frame.dataset.target==='8080')source.searchParams.set('ui','2.14');frame.src=source.href;frame.dataset.loadedVersion='2.14';}"
new = ("if(frame&&frame.dataset.loadedVersion!=='2.14'){const source=new URL(frame.dataset.src,window.location.href);"
       "if(frame.dataset.target.startsWith('/')||frame.dataset.target==='8080')source.searchParams.set('ui','2.14');"
       "frame.src=source.href;frame.dataset.loadedVersion='2.14';}"
       # 驻留上限：每个内嵌页都有自己的轮询与图表，长期堆在后台会持续吃 CPU
       "if(frame){const li=airFrameLru.indexOf(frame);if(li>=0)airFrameLru.splice(li,1);airFrameLru.push(frame);"
       "while(airFrameLru.length>3){const oldest=airFrameLru[0];"
       "if(oldest===frame){break;}airFrameLru.shift();"
       "if(!oldest.closest('.section-hidden')&&oldest.offsetParent===null){try{oldest.removeAttribute('src');oldest.dataset.loadedVersion='';}catch(e){}}}}")
if s.count(old) == 1:
    s = s.replace(old, new, 1)
    print('  ok  iframe 驻留数限制（最多 3 个，切走的卸载）')
else:
    fails.append('showSection 锚点 %d' % s.count(old))

# 在文件开头加 LRU 数组声明
if 'var airFrameLru' not in s:
    s = s.lstrip('\ufeff')
    s = 'var airFrameLru=[];\n' + s
    print('  ok  加入 airFrameLru 声明')
save('ui/air-ui.js', s, lf)
print('     air-ui.js: %d -> %d 字节' % (len(raw), len(s)))

# ---------- 2) air-ui.css：降级不再加回模糊 ----------
print()
print('=== ui/air-ui.css ===')
raw, s, lf = load('ui/air-ui.css')
old2 = 'html.air-lite .sidebar,html.air-lite .topbar{backdrop-filter:blur(10px) saturate(150%)!important;-webkit-backdrop-filter:blur(10px) saturate(150%)!important}'
new2 = 'html.air-lite .sidebar,html.air-lite .topbar{backdrop-filter:none!important;-webkit-backdrop-filter:none!important}'
if s.count(old2) == 1:
    s = s.replace(old2, new2, 1)
    print('  ok  降级不再加回模糊（避免反向优化）')
else:
    fails.append('降级样式锚点 %d' % s.count(old2))
save('ui/air-ui.css', s, lf)

# ---------- 3) 版本号 ----------
raw, s, lf = load('ui/index.html')
s = s.replace('air-ui.css?v=2.26', 'air-ui.css?v=2.27').replace('air-ui.js?v=2.15', 'air-ui.js?v=2.16')
save('ui/index.html', s, lf)
print('  ok  index.html -> air-ui.css?v=2.27 / air-ui.js?v=2.16')

if fails:
    print()
    print('!! 有问题：')
    for f in fails:
        print('   -', f)
    sys.exit(1)
print()
print('完成')
