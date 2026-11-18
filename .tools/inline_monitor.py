# -*- coding: utf-8 -*-
"""试点：把「状态监测」从 iframe 内嵌改成主界面内联（取消这一层的嵌套）

做法（后续页面照搬）：
  1) 内联页面的 HTML 到对应 section（去掉骨架 head/body、去掉被隐藏的页头）
  2) CSS 复用主界面已引用的同名样式表（air-monitor.css / air-trend.css 已在 index.html 里）
  3) JS 改为「按需启动」：暴露 window.airStart_<name>()，由 air-ui.js 在切到该页时调用一次；
     独立页面（无 <name>-section 元素）仍自动启动，保持兼容
  4) 轮询里判断"本 section 是否可见"，切走了就不请求
"""
import io, sys

fails = []


def load(p):
    raw = io.open(p, 'r', encoding='utf-8', newline='').read()
    return raw, raw.replace('\r\n', '\n'), (raw.count('\n') - raw.count('\r\n'))


def save(p, s, lf_only):
    io.open(p, 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n') if lf_only == 0 else s)


# ============ 1) air-monitor.js：改为按需启动 ============
print('=== ui/air-monitor.js ===')
raw, s, lf = load('ui/air-monitor.js')
old_tail = """document.getElementById('monitor-refresh').addEventListener('click',refreshMonitor);
refreshMonitor();
setInterval(()=>{if(!document.hidden)refreshMonitor();},5000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refreshMonitor();});"""
new_tail = """/* 按需启动：在主界面里由 showSection 调一次；独立页面（没有 monitor-section）自动启动。
   轮询时会判断本 section 是否可见 —— 切到别的分页就不再请求。 */
window.airStart_monitor=function(){
 if(window.__airMonitorStarted)return;
 window.__airMonitorStarted=true;
 const btn=document.getElementById('monitor-refresh');
 if(btn)btn.addEventListener('click',refreshMonitor);
 refreshMonitor();
 setInterval(function(){
  const sec=document.getElementById('monitor-section');
  if((!sec||!sec.hidden)&&!document.hidden)refreshMonitor();
 },5000);
 document.addEventListener('visibilitychange',function(){if(!document.hidden)refreshMonitor();});
};
if(!document.getElementById('monitor-section'))window.airStart_monitor();"""
if s.count(old_tail) == 1:
    s = s.replace(old_tail, new_tail, 1)
    print('  ok  air-monitor.js 改为按需启动')
else:
    fails.append('air-monitor 末尾锚点 %d' % s.count(old_tail))
save('ui/air-monitor.js', s, lf)
print('     air-monitor.js: %d -> %d 字节' % (len(raw), len(s)))

# ============ 2) index.html：section 内联 + 引入 JS ============
print()
print('=== ui/index.html ===')
raw, s, lf = load('ui/index.html')

old_sec = ('<section id="monitor-section" hidden><div class="panel-heading"><h2>设备监测</h2></div>'
           '<div class="info-card frame-card"><iframe id="monitor" data-target="/html/monitor.html" '
           'title="设备监测" height="800"></iframe></div></section>')
new_sec = ('<section id="monitor-section" hidden>'
           '<div class="panel-heading"><h2>状态监测</h2><p>资源状态与温度历史</p></div>'
           '<main class="monitor-shell">'
           '<div class="monitor-toolbar"><span id="monitor-status" role="status">读取中</span>'
           '<button id="monitor-refresh" type="button">刷新</button></div>'
           '<p id="battery-alert" role="status" hidden></p>'
           '<div class="monitor-grid">'
           '<article class="monitor-card"><h2>CPU</h2><strong id="cpu-value">—</strong>'
           '<div id="cpu-chart" class="monitor-chart-box"></div></article>'
           '<article class="monitor-card"><h2>可用内存 / 总量</h2><strong id="ram-value">—</strong>'
           '<div id="ram-chart" class="monitor-chart-box"></div></article>'
           '<article class="monitor-card"><h2>可用存储 / 总量</h2><strong id="disk-value">—</strong></article>'
           '<article class="monitor-card"><h2>运行时间</h2><strong id="uptime-value">—</strong></article>'
           '</div>'
           '<article class="monitor-card chart-card"><h2>温度</h2><div id="temperature-trends"></div></article>'
           '</main></section>')
if s.count(old_sec) == 1:
    s = s.replace(old_sec, new_sec, 1)
    print('  ok  monitor-section 改为内联 DOM（去掉 iframe）')
else:
    fails.append('monitor-section 锚点 %d' % s.count(old_sec))

old_js = '<script src="/air-trend.js?v=2.15"></script>'
if s.count(old_js) == 1:
    s = s.replace(old_js, '<script src="/air-trend.js?v=2.15"></script><script src="/air-monitor.js?v=2.21"></script>', 1)
    print('  ok  引入 air-monitor.js')
else:
    fails.append('air-trend 脚本锚点 %d' % s.count(old_js))
save('ui/index.html', s, lf)
print('     index.html: %d -> %d 字节' % (len(raw), len(s)))

# ============ 3) air-ui.js：切页时触发对应启动钩子 ============
print()
print('=== ui/air-ui.js ===')
raw, s, lf = load('ui/air-ui.js')
old_hook = "document.getElementById('page-location');loc.textContent=airSections[name][0];"
if s.count(old_hook) == 1:
    s = s.replace(old_hook,
                  "if(window['airStart_'+name]){try{window['airStart_'+name]();}catch(e){}}"
                  "document.getElementById('page-location');loc.textContent=airSections[name][0];", 1)
    print('  ok  showSection 触发 airStart_<name>()')
else:
    fails.append('showSection 锚点 %d' % s.count(old_hook))
save('ui/air-ui.js', s, lf)
raw, s2, lf = load('ui/index.html')
if 'air-ui.js?v=2.16' in s2:
    save('ui/index.html', s2.replace('air-ui.js?v=2.16', 'air-ui.js?v=2.17'), lf)
    print('  ok  air-ui.js -> v2.17')

# ============ 4) 补一条 CSS：内联后 .monitor-shell 在主界面里的宽度 ============
print()
print('=== ui/air-monitor.css ===')
raw, s, lf = load('ui/air-monitor.css')
extra = ('\n/* 内联到主界面后：容器不再需要自己的宽度限制与内距（主界面已提供） */'
         '.main-content .monitor-shell{max-width:none;width:100%;margin:0;padding:0}\n')
if '.main-content .monitor-shell' not in s:
    s = s.rstrip('\n') + extra
    save('ui/air-monitor.css', s, lf)
    print('  ok  补充主界面内联时的容器规则')
raw, s2, lf = load('ui/index.html')
s2 = s2.replace('air-monitor.css?v=2.25', 'air-monitor.css?v=2.26')
save('ui/index.html', s2, lf)
print('  ok  air-monitor.css -> 2.26')

if fails:
    print()
    print('!! 有问题：')
    for f in fails:
        print('   -', f)
    sys.exit(1)
print()
print('「状态监测」内联试点完成')
