# -*- coding: utf-8 -*-
"""测温区：11 个迷你折线 → 1 张多线图（+ 图例显示各点当前温度）
   不动 air-trend.js 的 draw()（它含网格/刻度/popover，改它有回归风险），
   改为用 AirTrend 暴露的 node() / getCurvePath() 在同一个 svg 里画多条线。
"""
import io, re, sys

def load(p):
    raw = io.open(p, 'r', encoding='utf-8', newline='').read()
    return raw, raw.replace('\r\n', '\n'), (raw.count('\n') - raw.count('\r\n'))

def save(p, s, lf):
    io.open(p, 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n') if lf == 0 else s)

raw, s, lf = load('ui/air-monitor.js')

# 1) 用多线实现替换 drawTemperatures
old = re.search(r'function drawTemperatures\(stale=false\)\{.*?\n\}', s, re.S)
if not old:
    print('!! 找不到 drawTemperatures')
    sys.exit(1)
new = '''function drawTemperatures(stale=false){
 const latest=samples[samples.length-1];
 for(const s of samples)for(const key of Object.keys(s.temperatures||{}))sensorKeys.add(key);
 const keys=[...sensorKeys].sort((a,b)=>Number((a.match(/thermal_zone(\\d+)/)||[])[1]||0)-Number((b.match(/thermal_zone(\\d+)/)||[])[1]||0));
 const list=document.getElementById('temperature-trends');
 let row=sensorRows.get('__multi__');
 if(!row){
  row=AirTrend.row('全部测温点', colors[0]);
  row.row.dataset.sensor='__multi__';
  if(row.value)row.value.textContent='';
  list.append(row.row);
  sensorRows.set('__multi__',row);
 }
 drawMultiTrend(row.svg,samples,keys,colors);
 // 图例：每个测温点一行（名称 + 当前温度），颜色与线对应
 let legend=document.getElementById('temp-legend');
 if(!legend){
  legend=document.createElement('div');
  legend.id='temp-legend';
  legend.className='temp-legend';
  list.append(legend);
 }
 legend.innerHTML=keys.map((key,i)=>{
  const value=latest?.temperatures[key];
  const text=(!stale&&available(value))?value.toFixed(1)+' °C':'—';
  return '<span class="temp-legend-item"><i style="background:'+colors[i%colors.length]+'"></i>'
       +sensorLabel(key)+'<b>'+text+'</b></span>';
 }).join('');
}
/* 一张 svg 画多条线：用 AirTrend 的 node/getCurvePath，自己算线性映射 */
function drawMultiTrend(svg,samples,keys,colors){
 const tail=samples.slice(-30);
 const w=Math.max(160,Math.round(svg.clientWidth))||300, h=72;
 svg.setAttribute('viewBox','0 0 '+w+' '+h);
 svg.removeAttribute('preserveAspectRatio');
 svg.replaceChildren();
 let lo=Infinity,hi=-Infinity;
 for(const s of tail)for(const k of keys){const v=s.temperatures?.[k];if(AirTrend.valid(v)){if(v<lo)lo=v;if(v>hi)hi=v;}}
 if(!isFinite(lo))return;
 const pad=Math.max(0.5,(hi-lo)*0.15); lo-=pad; hi+=pad;
 const X=i=>6+(w-12)*(tail.length<=1?0.5:i/(tail.length-1));
 const Y=v=>h-8-(h-16)*(hi===lo?0.5:(v-lo)/(hi-lo));
 for(let ci=0;ci<keys.length;ci++){
  const k=keys[ci], pts=[];
  tail.forEach((s,i)=>{const v=s.temperatures?.[k];if(AirTrend.valid(v))pts.push({x:X(i),y:Y(v)});});
  if(!pts.length)continue;
  svg.append(AirTrend.node('path',{d:AirTrend.getCurvePath(pts),fill:'none',stroke:colors[ci%colors.length],
    'stroke-width':1.6,'stroke-linecap':'round','stroke-linejoin':'round'}));
 }
}
'''
s = s[:old.start()] + new + s[old.end():]
save('ui/air-monitor.js', s, lf)
print('ok  air-monitor.js：测温区改为一张多线图 + 图例')

# 2) 样式（图例 + 多线图高度）
raw2, c, lcf = load('ui/air-monitor.css')
if 'temp-legend' not in c:
    c = c.rstrip('\n') + '''
/* 测温区多线图 + 图例（替代原先 11 张迷你图） */
.trend-row[data-sensor="__multi__"]{align-items:flex-start}
.temp-legend{display:flex;flex-wrap:wrap;gap:8px 18px;margin:10px 2px 2px}
.temp-legend-item{display:inline-flex;align-items:center;gap:6px;font-size:11px;color:#5b6b86}
.temp-legend-item i{width:9px;height:9px;border-radius:3px;display:inline-block}
.temp-legend-item b{color:#2c3e5c;font-weight:600;font-variant-numeric:tabular-nums}
'''
    save('ui/air-monitor.css', c, lcf)
    print('ok  air-monitor.css：图例样式')
raw3, s3, lf3 = load('ui/index.html')
s3 = s3.replace('air-monitor.js?v=2.22', 'air-monitor.js?v=2.23').replace('air-monitor.css?v=2.26', 'air-monitor.css?v=2.27')
save('ui/index.html', s3, lf3)
print('ok  版本号更新')
