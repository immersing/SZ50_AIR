# -*- coding: utf-8 -*-
"""按用户要求回滚三项：
   ① 温度折线恢复成 11 张迷你图（撤销多线合并）
   ② 粒子恢复跟随鼠标（含 iframe 内鼠标转发）
   ③ 粒子帧率统一为概览那一档（撤销"分页时降帧"）
   另外撤掉我加的 content-visibility / contain 等激进规则（可能影响显示），
   只保留与显示无关的温和优化（DPR、连线合并绘制）。
"""
import io, re, sys

fails = []

def load(p):
    raw = io.open(p, 'r', encoding='utf-8', newline='').read()
    return raw, raw.replace('\r\n', '\n'), (raw.count('\n') - raw.count('\r\n'))

def save(p, s, lf):
    io.open(p, 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n') if lf == 0 else s)

# ============ ① air-monitor.js：恢复 11 张迷你图 ============
raw, s, lf = load('ui/air-monitor.js')
m = re.search(r'function drawTemperatures\(stale=false\)\{.*?\n\}\n/\* 一张 svg 画多条线.*?\n\}\n', s, re.S)
if m:
    s = s[:m.start()] + '''function drawTemperatures(stale=false){
 const latest=samples[samples.length-1];
 for(const s of samples)for(const key of Object.keys(s.temperatures||{}))sensorKeys.add(key);
 const keys=[...sensorKeys].sort((a,b)=>Number((a.match(/thermal_zone(\\d+)/)||[])[1]||0)-Number((b.match(/thermal_zone(\\d+)/)||[])[1]||0));
 const list=document.getElementById('temperature-trends');
 keys.forEach((key,i)=>{
  let row=sensorRows.get(key);
  if(!row){
   row=AirTrend.row(sensorLabel(key),colors[i%colors.length]);
   row.row.dataset.sensor=key;
   sensorRows.set(key,row);
   list.append(row.row);
  }
  const value=latest?.temperatures[key];
  row.value.textContent=!stale&&available(value)?value.toFixed(1)+' °C':'—';
  AirTrend.draw(row.svg,samples,s=>s.temperatures[key],{color:colors[i%colors.length],span:4});
 });
}
''' + s[m.end():]
    print('ok  air-monitor.js：温度折线恢复为 11 张迷你图')
else:
    fails.append('温度区多线代码未找到（可能已回滚过）')
save('ui/air-monitor.js', s, lf)

# ============ ①b air-monitor.css：删掉图例样式 ============
raw, c, lcf = load('ui/air-monitor.css')
c2 = re.sub(r'\n/\* 测温区多线图 \+ 图例（替代原先 11 张迷你图） \*/.*$', '', c, flags=re.S)
if c2 != c:
    save('ui/air-monitor.css', c2, lcf)
    print('ok  air-monitor.css：图例样式已移除')

# ============ ②③ air-bg.js：恢复鼠标跟随 + 统一帧率 ============
raw, s, lf = load('ui/air-bg.js')
old = '''    // 后台里的粒子不跟随鼠标：自由漂浮（无光标吸引、无牵引线）。
    // 保持 -9999 让所有 near 计算为 0，粒子只做自身的随机漂移与近邻连线。
    var mx = -9999, my = -9999;'''
new = '''    var mx = -9999, my = -9999;
    window.addEventListener('mousemove', function (e) { mx = e.clientX; my = e.clientY; }, { passive: true });
    window.addEventListener('mouseleave', function () { mx = my = -9999; });
    // 内嵌 iframe 里的鼠标（air-embed.js 转发过来）：换算成主界面坐标后继续牵引粒子
    window.addEventListener('message', function (e) {
        var d = e.data;
        if (!d || d.type !== 'air-mouse' || typeof d.x !== 'number' || typeof d.y !== 'number') { return; }
        mx = d.x; my = d.y;
    });'''
if s.count(old) == 1:
    s = s.replace(old, new, 1)
    print('ok  air-bg.js：粒子恢复跟随鼠标（含 iframe 转发）')
else:
    fails.append('粒子鼠标段未找到 %d' % s.count(old))

if 'var autoMode = false;   // 后台不需要"光标"概念：粒子自由运动' in s:
    s = s.replace('var autoMode = false;   // 后台不需要"光标"概念：粒子自由运动',
                  "var autoMode = (window.matchMedia && window.matchMedia('(hover: none)').matches) || reduced;", 1)
    print('ok  air-bg.js：恢复无鼠标设备的自动巡游')

# 帧率统一：去掉"分页时降帧"
s = re.sub(r'\n\s*var FRAME_MS_IDLE = [^\n]*\n\s*function curFrameMs\(\) \{.*?\n\s*\}\n', '\n', s, flags=re.S)
s = s.replace('if (now - lastFrame < curFrameMs()) { return; }', 'if (now - lastFrame < FRAME_MS) { return; }')
print('ok  air-bg.js：帧率统一为概览那一档（撤销分页降帧）')
save('ui/air-bg.js', s, lf)

# ============ 撤掉激进规则（content-visibility / contain），只留温和优化 ============
raw, s, lf = load('ui/air-inner.css')
before = s
s = re.sub(r'\n/\* 滚动性能：卡片自成一个重绘范围 \*/\n[^\n]*\n[^\n]*\n[^\n]*\n', '\n', s)
s = re.sub(r'\n/\* 状态监测页：图表容器各自隔离重绘范围；滚出视口的温度项跳过渲染 \*/\n[^\n]*\n[^\n]*\n[^\n]*\n', '\n', s)
s = re.sub(r'(?m)^\.air-inner \.monitor-card\{content-visibility:auto[^\n]*\n?', '', s)
s = re.sub(r'(?m)^\.air-inner \.monitor-chart-box\{contain:layout paint style\}\n?', '', s)
if s != before:
    save('ui/air-inner.css', s, lf)
    print('ok  air-inner.css：撤掉 content-visibility / contain 激进规则')
print()
print('剩余 content-visibility 次数:', s.count('content-visibility'), '| contain 次数:', s.count('contain:'))

if fails:
    print()
    print('!! 注意：')
    for f in fails:
        print('   -', f)

# 版本号
raw, s, lf = load('ui/index.html')
s = s.replace('air-monitor.js?v=2.23', 'air-monitor.js?v=2.24').replace('air-monitor.css?v=2.27', 'air-monitor.css?v=2.28')
s = s.replace('air-bg.js?v=11', 'air-bg.js?v=12').replace('air-inner.css?v=2.23', 'air-inner.css?v=2.24')
save('ui/index.html', s, lf)
print('ok  版本号已更新')
