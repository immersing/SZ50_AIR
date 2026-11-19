
# -*- coding: utf-8 -*-
"""本轮改动 ①②③：容器宽度对齐 + 网速子卡间距 + 流量条件两列"""
def load(p):
    raw = open(p,'rb').read(); return raw.decode('utf-8'), (b'\r\n' in raw)
def save(p,t,crlf):
    open(p,'wb').write((t.replace('\n','\r\n') if crlf else t).encode('utf-8'))

# ① 三页容器宽度 1120 → 1340（与 .content-wrapper 一致；只改宽度，列数保持两列）
print('=== ① 容器宽度对齐其它页 ===')
for f, sec in [('ui/air-page-sim.css','#clashweb-section'), ('ui/air-page-wifi.css','#usbmodeweb-section'),
               ('ui/air-page-liuliang.css','#tfcweb-section')]:
    t, crlf = load(f)
    add = "\n/* 内容区宽度与其它页的 .content-wrapper(1340px) 对齐 —— 原来 .air-inner .container 是 1120px，\n   2K 屏下左右各少 110px，看起来「卡片区域明显不对齐、比别的页窄」。 */\n%s .container{max-width:1340px}\n" % sec
    assert ('%s .container{max-width:1340px}' % sec) not in t
    t = t.rstrip('\n') + '\n' + add
    save(f, t, crlf)
    print('   ok  %-24s %s' % (f.replace('ui/',''), sec))

# ② 网络与SIM：去掉分隔线，改为加大两个子卡的间距
print()
print('=== ② 网速两子卡：删分隔线 + 间距 16px → 44px ===')
f = 'ui/air-page-sim.css'
t, crlf = load(f)
old = '/* 代理通道 / 非代理直连 之间的分隔线（用户要求：不要显眼） */\n.sim-speed-subcard.proxy-chart-subcard{border-left:1px solid #eef2f8}\n'
assert t.count(old) == 1, '分隔线规则匹配 %d 次' % t.count(old)
t = t.replace(old, '/* 代理与非代理之间不加分隔线，改为拉开间距（用户要求：两条曲线/图例之间空间大一点） */\n', 1)
add = ('#clashweb-section .stats-box.sim-speed-box{column-gap:44px}\n'
       '#clashweb-section .sim-speed-subcard.proxy-chart-subcard{border-left:0}\n')
assert 'column-gap:44px' not in t
t = t.rstrip('\n') + '\n' + add
save(f, t, crlf)
print('   ok  分隔线已删，间距改为 44px')

# ③ 流量管理：流量条件整行 + 条件项两列（H2 跨两列）
print()
print('=== ③ 流量条件：独占一行 + 内部一行两列 ===')
f = 'ui/air-page-liuliang.css'
t, crlf = load(f)
add = ("/* 流量条件卡片：整行 + 条件项一行两列（用户要的版式：概览整行 → 条件两列 → 图表两列） */\n"
       "#tfcweb-section .container > .setting-group{grid-column:1/-1;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 34px;align-items:start}\n"
       "#tfcweb-section .container > .setting-group > h2{grid-column:1/-1}\n")
assert 'setting-group{grid-column:1/-1;display:grid' not in t
t = t.rstrip('\n') + '\n' + add
save(f, t, crlf)
print('   ok  流量条件整行 + 两列')

# 版本号
print()
print('=== 版本号 ===')
p = 'ui/index.html'
t = open(p, encoding='utf-8').read()
for a, b in [('air-page-sim.css?v=1.7','air-page-sim.css?v=1.8'),
             ('air-page-wifi.css?v=1.6','air-page-wifi.css?v=1.7'),
             ('air-page-liuliang.css?v=1.8','air-page-liuliang.css?v=1.9')]:
    assert t.count(a) == 1, a
    t = t.replace(a, b, 1)
open(p,'w',encoding='utf-8').write(t)
assert 'air-page-liuliang.css?v=1.9' in t
print('   ok  index.html 三个版本号已升')
