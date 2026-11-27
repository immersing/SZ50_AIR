(function(){
'use strict';

// 彻底清除历史遗留的浏览器端本地缓存，确保随身 Wi-Fi 后端数据库为全系统唯一权威真值源（SSOT）
try {
  localStorage.removeItem('air_device_notes');
} catch (e) {}

function getStoredNote() { return ''; }
function setStoredNote() { /* 纯空操作：前端严禁私自维护影子数据库 */ }

function deviceTitle(d){
 if(d.note && d.note.trim()) return d.note.trim();
 if(d.source === 'usb') return '我的电脑 (USB)';
 return '未备注设备';
}


const list = document.getElementById('devices');
const statusLine = document.getElementById('status');
const refreshButton = document.getElementById('refresh');
let busy=false,dirty=false,holdUntil=0,lastData=null,trafficByMac={},globalProxyEnabled=false;
const cardMap=new Map();

function el(tag,text,cls){
 const n=document.createElement(tag);
 if(text!==undefined)n.textContent=text;
 if(cls)n.className=cls;
 return n;
}
function duration(seconds){
 if(seconds===null||seconds===undefined)return '未知';
 return `${Math.floor(seconds/3600)} 小时 ${Math.floor(seconds%3600/60)} 分`;
}
function fmtBytes(n){
 n=Number(n)||0;
 if(n<=0)return '0 B';
 const u=['B','KB','MB','GB','TB'];
 let i=0,v=n;
 while(v>=1024&&i<u.length-1){v/=1024;i++;}
 return `${v>=100||i===0?v.toFixed(0):v.toFixed(1)} ${u[i]}`;
}
function fmtRate(bps){
 const b=(Number(bps)||0)/8;
 if(b<=0)return '0 B/s';
 if(b<1024)return Math.round(b)+' B/s';
 if(b<1048576)return (b/1024).toFixed(1)+' KB/s';
 return (b/1048576).toFixed(2)+' MB/s';
}
function fmtAxisRate(bps){
 bps=Number(bps)||0;
 if(bps<=0)return '0 B/s';
 const mb=bps/8000000;
 if(mb>=1)return (mb>=10?mb.toFixed(1):mb.toFixed(2))+' MB/s';
 if(mb>=0.01)return Number(mb.toFixed(3))+' MB/s';
 return ((bps/8)/1024).toFixed(1)+' KB/s';
}
function niceRateMax(bps){
 bps=Number(bps)||0;
 const MIN_BPS=400000;
 if(bps<=MIN_BPS)return MIN_BPS;
 const mb=bps/8000000,power=10**Math.floor(Math.log10(mb)),ratio=mb/power;
 const niceMb=(ratio<=1?1:ratio<=2?2:ratio<=5?5:10)*power;
 return Math.round(niceMb*8000000);
}

function speedChart(samples){
 const panel=el('section',undefined,'speed-panel'),head=el('div',undefined,'speed-head');
 const rateText=el('div',undefined,'speed-rate-badges');
 head.append(el('strong','实时网速'),rateText);
 panel.append(head);
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
 svg.setAttribute('viewBox','0 0 600 146');svg.setAttribute('preserveAspectRatio','xMidYMid meet');svg.setAttribute('role','img');svg.setAttribute('aria-label','最近30次直连与代理上下行网速');
 const defs=document.createElementNS(svg.namespaceURI,'defs');
 defs.innerHTML='<linearGradient id="downDirectGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#2563eb" stop-opacity="0.14"/><stop offset="100%" stop-color="#2563eb" stop-opacity="0"/></linearGradient><linearGradient id="upDirectGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#10b981" stop-opacity="0.14"/><stop offset="100%" stop-color="#10b981" stop-opacity="0"/></linearGradient>';
 svg.append(defs);
 const axisLabels=[];
 for(const y of [14,72,130]){
  const grid=document.createElementNS(svg.namespaceURI,'line'),label=document.createElementNS(svg.namespaceURI,'text');
  grid.setAttribute('x1','74');grid.setAttribute('x2','592');grid.setAttribute('y1',String(y));grid.setAttribute('y2',String(y));
  grid.setAttribute('class','speed-grid');
  label.setAttribute('x','68');label.setAttribute('y',String(y+4));label.setAttribute('text-anchor','end');label.setAttribute('class','speed-axis');
  svg.append(grid,label);axisLabels.push(label);
 }
 const pathDirectDown=document.createElementNS(svg.namespaceURI,'path');pathDirectDown.setAttribute('class','speed-area-down');pathDirectDown.setAttribute('fill','url(#downDirectGrad)');
 const pathDirectUp=document.createElementNS(svg.namespaceURI,'path');pathDirectUp.setAttribute('class','speed-area-up');pathDirectUp.setAttribute('fill','url(#upDirectGrad)');
 svg.append(pathDirectDown,pathDirectUp);

 const lineDirectDown=document.createElementNS(svg.namespaceURI,'path');lineDirectDown.setAttribute('class','speed-line-direct-down');lineDirectDown.setAttribute('fill','none');
 const lineProxyDown=document.createElementNS(svg.namespaceURI,'path');lineProxyDown.setAttribute('class','speed-line-proxy-down');lineProxyDown.setAttribute('fill','none');
 const lineDirectUp=document.createElementNS(svg.namespaceURI,'path');lineDirectUp.setAttribute('class','speed-line-direct-up');lineDirectUp.setAttribute('fill','none');
 const lineProxyUp=document.createElementNS(svg.namespaceURI,'path');lineProxyUp.setAttribute('class','speed-line-proxy-up');lineProxyUp.setAttribute('fill','none');
 svg.append(lineDirectDown,lineProxyDown,lineDirectUp,lineProxyUp);

 function getCurvePath(pts, k = 0.18, clampMaxY = 130, clampMinY = 14) {
  if (!pts || !pts.length) return '';
  if (pts.length === 1) return `M ${pts[0].x.toFixed(1)},${pts[0].y.toFixed(1)}`;
  if (pts.length === 2) return `M ${pts[0].x.toFixed(1)},${pts[0].y.toFixed(1)} L ${pts[1].x.toFixed(1)},${pts[1].y.toFixed(1)}`;
  let d = `M ${pts[0].x.toFixed(1)},${pts[0].y.toFixed(1)}`;
  for (let i = 0; i < pts.length - 1; i++) {
   const p0 = pts[Math.max(0, i - 1)];
   const p1 = pts[i];
   const p2 = pts[i + 1];
   const p3 = pts[Math.min(pts.length - 1, i + 2)];

   let cp1x = p1.x + (p2.x - p0.x) * k;
   let cp1y = p1.y + (p2.y - p0.y) * k;
   let cp2x = p2.x - (p3.x - p1.x) * k;
   let cp2y = p2.y - (p3.y - p1.y) * k;

   if (clampMaxY !== null) {
    cp1y = Math.min(clampMaxY, cp1y);
    cp2y = Math.min(clampMaxY, cp2y);
   }
   if (clampMinY !== null) {
    cp1y = Math.max(clampMinY, cp1y);
    cp2y = Math.max(clampMinY, cp2y);
   }

   d += ` C ${cp1x.toFixed(1)},${cp1y.toFixed(1)} ${cp2x.toFixed(1)},${cp2y.toFixed(1)} ${p2.x.toFixed(1)},${p2.y.toFixed(1)}`;
  }
  return d;
 }

 const dotDirectDown=document.createElementNS(svg.namespaceURI,'circle');dotDirectDown.setAttribute('r','3');dotDirectDown.setAttribute('class','speed-dot dot-direct-down');
 const dotProxyDown=document.createElementNS(svg.namespaceURI,'circle');dotProxyDown.setAttribute('r','3');dotProxyDown.setAttribute('class','speed-dot dot-proxy-down');
 const dotDirectUp=document.createElementNS(svg.namespaceURI,'circle');dotDirectUp.setAttribute('r','3');dotDirectUp.setAttribute('class','speed-dot dot-direct-up');
 const dotProxyUp=document.createElementNS(svg.namespaceURI,'circle');dotProxyUp.setAttribute('r','3');dotProxyUp.setAttribute('class','speed-dot dot-proxy-up');
 svg.append(dotDirectDown,dotProxyDown,dotDirectUp,dotProxyUp);

 const guideLine=document.createElementNS(svg.namespaceURI,'line');
 guideLine.setAttribute('y1','14');guideLine.setAttribute('y2','130');guideLine.setAttribute('stroke','#94a3b8');guideLine.setAttribute('stroke-width','1');guideLine.setAttribute('stroke-dasharray','3 3');
 guideLine.style.display='none';guideLine.style.pointerEvents='none';

 const hoverDDown=document.createElementNS(svg.namespaceURI,'circle');hoverDDown.setAttribute('r','4.5');hoverDDown.setAttribute('fill','#2563eb');hoverDDown.setAttribute('stroke','#fff');hoverDDown.setAttribute('stroke-width','2');hoverDDown.style.display='none';hoverDDown.style.pointerEvents='none';
 const hoverPDown=document.createElementNS(svg.namespaceURI,'circle');hoverPDown.setAttribute('r','4.5');hoverPDown.setAttribute('fill','#8b5cf6');hoverPDown.setAttribute('stroke','#fff');hoverPDown.setAttribute('stroke-width','2');hoverPDown.style.display='none';hoverPDown.style.pointerEvents='none';
 const hoverDUp=document.createElementNS(svg.namespaceURI,'circle');hoverDUp.setAttribute('r','4.5');hoverDUp.setAttribute('fill','#10b981');hoverDUp.setAttribute('stroke','#fff');hoverDUp.setAttribute('stroke-width','2');hoverDUp.style.display='none';hoverDUp.style.pointerEvents='none';
 const hoverPUp=document.createElementNS(svg.namespaceURI,'circle');hoverPUp.setAttribute('r','4.5');hoverPUp.setAttribute('fill','#f59e0b');hoverPUp.setAttribute('stroke','#fff');hoverPUp.setAttribute('stroke-width','2');hoverPUp.style.display='none';hoverPUp.style.pointerEvents='none';
 svg.append(guideLine,hoverDDown,hoverPDown,hoverDUp,hoverPUp);

 const hitRect=document.createElementNS(svg.namespaceURI,'rect');
 hitRect.setAttribute('x','0');hitRect.setAttribute('y','0');hitRect.setAttribute('width','600');hitRect.setAttribute('height','146');hitRect.setAttribute('fill','transparent');hitRect.setAttribute('pointer-events','all');hitRect.style.cursor='crosshair';
 svg.append(hitRect);

 const tooltip=el('div',undefined,'speed-tooltip');
 panel.append(svg,tooltip);

 const legend=el('div',undefined,'speed-legend');
 legend.innerHTML='<span class="legend-item"><span class="legend-bar bar-direct-down"></span>直连下载</span><span class="legend-item"><span class="legend-bar bar-proxy-down"></span>代理下载</span><span class="legend-item"><span class="legend-bar bar-direct-up"></span>直连上传</span><span class="legend-item"><span class="legend-bar bar-proxy-up"></span>代理上传</span><small class="legend-hint"></small>';
 const legendSmall=legend.querySelector('.legend-hint');
 panel.append(legend);

 let lastSampleCount=0,lastSampleAt=null,cachedSamples=[],cachedPts=[];

 function showHover(clientX){
  if(!cachedSamples.length||!cachedPts.length)return;
  const rect=svg.getBoundingClientRect();
  const relX=Math.max(0,Math.min(1,(clientX-rect.left)/rect.width));
  const svgX=relX*600;

  let closestIdx=0,minDist=Infinity;
  cachedPts.forEach((p,i)=>{
   const d=Math.abs(p.dDown.x-svgX);
   if(d<minDist){minDist=d;closestIdx=i;}
  });

  const pt=cachedPts[closestIdx];
  const s=cachedSamples[closestIdx];

  guideLine.setAttribute('x1',pt.dDown.x.toFixed(1));
  guideLine.setAttribute('x2',pt.dDown.x.toFixed(1));
  guideLine.style.display='';

  hoverDDown.setAttribute('cx',pt.dDown.x.toFixed(1));hoverDDown.setAttribute('cy',pt.dDown.y.toFixed(1));hoverDDown.style.display='';
  hoverPDown.setAttribute('cx',pt.pDown.x.toFixed(1));hoverPDown.setAttribute('cy',pt.pDown.y.toFixed(1));hoverPDown.style.display='';
  hoverDUp.setAttribute('cx',pt.dUp.x.toFixed(1));hoverDUp.setAttribute('cy',pt.dUp.y.toFixed(1));hoverDUp.style.display='';
  hoverPUp.setAttribute('cx',pt.pUp.x.toFixed(1));hoverPUp.setAttribute('cy',pt.pUp.y.toFixed(1));hoverPUp.style.display='';

  const timeStr=s.at?new Date(s.at).toLocaleTimeString():'';
  const dDownStr=fmtRate(s.direct_down_bps!==undefined?s.direct_down_bps:(s.down_bps||0));
  const dUpStr=fmtRate(s.direct_up_bps!==undefined?s.direct_up_bps:(s.up_bps||0));
  const pDownStr=fmtRate(s.proxy_down_bps||0);
  const pUpStr=fmtRate(s.proxy_up_bps||0);

  tooltip.innerHTML=`
   <div style="color:#94a3b8;font-size:10px;font-family:monospace;margin-bottom:2px;">${timeStr}</div>
   <div style="display:flex;gap:10px;font-size:11px;font-weight:600;">
    <span>直连: <b style="color:#38bdf8;">↓${dDownStr}</b> <b style="color:#34d399;">↑${dUpStr}</b></span>
    <span>代理: <b style="color:#c084fc;">↓${pDownStr}</b> <b style="color:#fbbf24;">↑${pUpStr}</b></span>
   </div>
  `;
  tooltip.style.display='block';
  const pixelX=(pt.dDown.x/600)*rect.width;
  const clampX=Math.max(110,Math.min(rect.width-110,pixelX));
  tooltip.style.left=clampX+'px';
 }

 function hideHover(){
  guideLine.style.display='none';
  hoverDDown.style.display='none';
  hoverPDown.style.display='none';
  hoverDUp.style.display='none';
  hoverPUp.style.display='none';
  tooltip.style.display='none';
 }

 hitRect.onpointermove=e=>showHover(e.clientX);
 hitRect.onpointerdown=e=>showHover(e.clientX);
 hitRect.onpointerleave=hideHover;
 hitRect.ontouchstart=e=>{if(e.touches.length)showHover(e.touches[0].clientX);};
 hitRect.ontouchmove=e=>{if(e.touches.length)showHover(e.touches[0].clientX);};

 function update(curSamples){
  cachedSamples=curSamples;
  const last=curSamples[curSamples.length-1]||{};
  const isNewSample=curSamples.length>1&&(curSamples.length>lastSampleCount||(last.at&&last.at!==lastSampleAt));
  lastSampleCount=curSamples.length;
  lastSampleAt=last.at;

  const dDown=last.direct_down_bps!==undefined?last.direct_down_bps:(last.down_bps||0);
  const pDown=last.proxy_down_bps||0;
  const dUp=last.direct_up_bps!==undefined?last.direct_up_bps:(last.up_bps||0);
  const pUp=last.proxy_up_bps||0;

  rateText.innerHTML=`<div class="rate-badge-group"><span class="rate-badge rate-direct" title="直连上下行"><span class="badge-tag">直连</span> <span class="rate-val val-blue">↓${fmtRate(dDown)}</span> <span class="rate-val val-green">↑${fmtRate(dUp)}</span></span><span class="rate-badge rate-proxy" title="代理上下行"><span class="badge-tag">代理</span> <span class="rate-val val-purple">↓${fmtRate(pDown)}</span> <span class="rate-val val-orange">↑${fmtRate(pUp)}</span></span></div>`;

  const scale=niceRateMax(Math.max(0,...curSamples.flatMap(s=>[s.direct_down_bps!==undefined?s.direct_down_bps:(s.down_bps||0),s.proxy_down_bps||0,s.direct_up_bps!==undefined?s.direct_up_bps:(s.up_bps||0),s.proxy_up_bps||0])));
  if(axisLabels.length>=3){
   axisLabels[0].textContent=fmtAxisRate(scale);
   axisLabels[1].textContent=fmtAxisRate(scale/2);
   axisLabels[2].textContent=fmtAxisRate(0);
  }
  if(curSamples.length>0){
   const getX=i=>curSamples.length===1?74:74+i*518/(curSamples.length-1);
   const getY=val=>130-(Number(val)||0)*116/scale;

   const ptsDDown=curSamples.map((s,i)=>({x:getX(i),y:getY(s.direct_down_bps!==undefined?s.direct_down_bps:(s.down_bps||0))}));
   const ptsPDown=curSamples.map((s,i)=>({x:getX(i),y:getY(s.proxy_down_bps||0)}));
   const ptsDUp=curSamples.map((s,i)=>({x:getX(i),y:getY(s.direct_up_bps!==undefined?s.direct_up_bps:(s.up_bps||0))}));
   const ptsPUp=curSamples.map((s,i)=>({x:getX(i),y:getY(s.proxy_up_bps||0)}));

   cachedPts=curSamples.map((s,i)=>({dDown:ptsDDown[i],pDown:ptsPDown[i],dUp:ptsDUp[i],pUp:ptsPUp[i]}));

   const curveDDown=getCurvePath(ptsDDown,0.18,130,14);
   const curvePDown=getCurvePath(ptsPDown,0.18,130,14);
   const curveDUp=getCurvePath(ptsDUp,0.18,130,14);
   const curvePUp=getCurvePath(ptsPUp,0.18,130,14);

   pathDirectDown.setAttribute('d',curveDDown?`${curveDDown} L ${ptsDDown[ptsDDown.length-1].x.toFixed(1)},130 L ${ptsDDown[0].x.toFixed(1)},130 Z`:'');
   pathDirectDown.style.display='';
   pathDirectUp.setAttribute('d',curveDUp?`${curveDUp} L ${ptsDUp[ptsDUp.length-1].x.toFixed(1)},130 L ${ptsDUp[0].x.toFixed(1)},130 Z`:'');
   pathDirectUp.style.display='';

   lineDirectDown.setAttribute('d',curveDDown);
   lineProxyDown.setAttribute('d',curvePDown);
   lineDirectUp.setAttribute('d',curveDUp);
   lineProxyUp.setAttribute('d',curvePUp);

   const lastDDown=ptsDDown[ptsDDown.length-1];
   const lastPDown=ptsPDown[ptsPDown.length-1];
   const lastDUp=ptsDUp[ptsDUp.length-1];
   const lastPUp=ptsPUp[ptsPUp.length-1];

   dotDirectDown.setAttribute('cx',lastDDown.x.toFixed(1));dotDirectDown.setAttribute('cy',lastDDown.y.toFixed(1));dotDirectDown.style.display='';
   dotProxyDown.setAttribute('cx',lastPDown.x.toFixed(1));dotProxyDown.setAttribute('cy',lastPDown.y.toFixed(1));dotProxyDown.style.display='';
   dotDirectUp.setAttribute('cx',lastDUp.x.toFixed(1));dotDirectUp.setAttribute('cy',lastDUp.y.toFixed(1));dotDirectUp.style.display='';
   dotProxyUp.setAttribute('cx',lastPUp.x.toFixed(1));dotProxyUp.setAttribute('cy',lastPUp.y.toFixed(1));dotProxyUp.style.display='';

   if(isNewSample){
    for(const el of [lineDirectDown,lineProxyDown,lineDirectUp,lineProxyUp,pathDirectDown,pathDirectUp]){
     el.classList.remove('speed-slide');
     void el.clientWidth;
     el.classList.add('speed-slide');
    }
    for(const dot of [dotDirectDown,dotProxyDown,dotDirectUp,dotProxyUp]){
     dot.classList.remove('speed-dot-enter');
     void dot.clientWidth;
     dot.classList.add('speed-dot-enter');
    }
   }
   legendSmall.textContent=`${curSamples.length}/30 点 · 每 2 秒`;
  }else{
   pathDirectDown.style.display='none';
   pathDirectUp.style.display='none';
   lineDirectDown.setAttribute('d','');
   lineProxyDown.setAttribute('d','');
   lineDirectUp.setAttribute('d','');
   lineProxyUp.setAttribute('d','');
   dotDirectDown.style.display='none';
   dotProxyDown.style.display='none';
   dotDirectUp.style.display='none';
   dotProxyUp.style.display='none';
   legendSmall.textContent='正在采集首个样本';
  }
 }
 update(samples);
 return {panel,update};
}

async function request(path,options){
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),12000);
 try{
  const response=await fetch(path,{...options,signal:controller.signal,cache:'no-store'});
  if(!response.ok)throw new Error(response.status===401?'登录已过期，请刷新管理页面重新登录':`请求失败（${response.status}）`);
  return await response.json();
 }finally{clearTimeout(timer);}
}

function field(title,value,placeholder){
 const label=el('label',title),input=el('input');
 input.type='number';input.min='0';input.step='1';input.inputMode='numeric';
 input.value=value?String(value):'';input.placeholder=placeholder;
 label.append(input);
 return {label,input};
}
function detail(title,value){
 const box=el('div',undefined,'detail-item');
 box.append(el('span',title),el('strong',value));
 return box;
}
function markClean(fields){for(const f of fields)delete f.dataset.dirty;dirty=Boolean(list.querySelector('[data-dirty]'));}

function limitPanel(d,t){
 const panel=el('section',undefined,'limits-panel'),heading=el('div',undefined,'limits-heading');
 const hasLimit=Boolean((t.limit_down_kbps&&t.limit_down_kbps>0)||(t.limit_up_kbps&&t.limit_up_kbps>0)||(t.quota_mb&&t.quota_mb>0));
 const headingLeft=el('div',undefined,'limits-heading-left');
 headingLeft.innerHTML='<svg class="limits-toggle-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="9 18 15 12 9 6"></polyline></svg><strong>速率与配额</strong>';
 const summaryText=hasLimit?
   `已限速 (${t.limit_down_kbps?fmtRate(t.limit_down_kbps*1000):'不限'} / ${t.limit_up_kbps?fmtRate(t.limit_up_kbps*1000):'不限'})`:
   '点击展开设置 (默认不限速)';
 const summarySpan=el('span',summaryText,'limits-status-summary');
 heading.append(headingLeft,summarySpan);

 if(!hasLimit){
  panel.classList.add('is-collapsed');
 }
 heading.addEventListener('click',()=>{
  panel.classList.toggle('is-collapsed');
 });
 panel.append(heading);

 const form=el('form',undefined,'device-limits'),
       down=field('下行限速 · MB/s',t.limit_down_kbps?Number(t.limit_down_kbps)/8000:0,'不限'),
       up=field('上行限速 · MB/s',t.limit_up_kbps?Number(t.limit_up_kbps)/8000:0,'不限'),
       quota=field('流量配额 · MB',t.quota_mb,'不限'),
       save=el('button','应用配额','save-button'),
       kick=el('button','强制下线','kick-button'),
       out=el('output','', 'form-output');
 down.input.step=up.input.step='0.001';save.type='submit';kick.type='button';out.setAttribute('aria-live','polite');
 if(!d.online){kick.disabled=true;kick.title='离线设备无法强制断开';}
 const fields=[down.input,up.input,quota.input];
 form.append(down.label,up.label,quota.label,save,kick,out);
 const collect=()=>({limit_down_kbps:Math.max(0,Math.round((Number(down.input.value)||0)*8000)),limit_up_kbps:Math.max(0,Math.round((Number(up.input.value)||0)*8000)),quota_mb:Math.max(0,Math.floor(Number(quota.input.value)||0))});
 fields.forEach(f=>f.addEventListener('input',()=>{dirty=true;f.dataset.dirty='true';}));
 form.addEventListener('submit',async event=>{
  event.preventDefault();save.disabled=true;out.textContent='正在应用…';
  try{
   const values=collect();
   await request('/air-api/traffic',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({mac:d.mac,...values})});
   Object.assign(t,values);
   if(values.quota_mb===0)t.blocked=false;
   markClean(fields);out.textContent='设置已生效';holdUntil=Date.now()+3000;
  }catch(error){out.textContent=error.message||'保存失败，请重试';}
  finally{save.disabled=false;}
 });
 kick.addEventListener('click',async()=>{
  if(!d.online){out.textContent='设备已离线';return;}
  if(!await airConfirm({title:`确定让“${d.note||d.mac}”立即断开 Wi-Fi？保存过密码的设备可能自动重连。`,confirmText:'强制下线'}))return;
  kick.disabled=true;kick.textContent='正在下线…';
  try{
   await request('/air-api/devices/kick',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mac:d.mac})});
   d.online=false;d.connected_seconds=null;d.addresses=[];holdUntil=Date.now()+3000;
   statusLine.textContent=`${d.note||d.mac} 已强制下线；设备可能自动重连。`;
   render(lastData);
  }catch(error){out.textContent=error.message||'下线失败，请重试';kick.disabled=false;kick.textContent='强制下线';}
 });
 const limitsBody=el('div',undefined,'limits-body'), limitsInner=el('div',undefined,'limits-body-inner');
 limitsInner.append(form);
 limitsBody.append(limitsInner);
 panel.append(limitsBody);return {panel,fields};
}

function noteForm(d){
 const form=el('form',undefined,'device-note'),label=el('label','设备备注'),input=el('input'),actions=el('div',undefined,'note-actions'),save=el('button','保存备注'),output=el('output');
 input.id='note-'+d.mac.replaceAll(':','');label.htmlFor=input.id;input.value=d.note||'';input.maxLength=64;input.placeholder='例如：客厅电视';
 label.append(input);save.type='submit';actions.append(save);output.setAttribute('aria-live','polite');
 input.addEventListener('input',()=>{dirty=true;input.dataset.dirty='true';});
 
 const reset=el('button','清零流量','quiet-button');
 reset.type='button';
 reset.addEventListener('click',async()=>{
  if(!await airConfirm({title:`确定清零“${d.note||d.mac}”的累计流量？此操作不可撤销。`,confirmText:'清零'}))return;
  reset.disabled=true;output.textContent='正在清零…';
  try{
   await request('/air-api/traffic',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({mac:d.mac,reset:true})});
   const curT=trafficByMac[d.mac];
   if(curT){curT.down_bytes=0;curT.up_bytes=0;curT.proxy_down_bytes=0;curT.proxy_up_bytes=0;curT.blocked=false;}
   output.textContent='流量已清零';holdUntil=Date.now()+3000;render(lastData);
  }catch(error){output.textContent=error.message||'清零失败';}
  finally{reset.disabled=false;}
 });
 actions.append(reset);

 let remove=null;
 function updateOnline(online){
  form.closest('.device-card')?.classList.toggle('is-offline', !online);
  if(online){
   if(remove){remove.remove();remove=null;}
  }else{
   if(!remove){
    remove=el('button','删除记录','delete-button');remove.type='button';
    remove.addEventListener('click',async()=>{
     if(!await airConfirm({title:`删除“${d.note||d.mac}”的历史记录、累计流量和全部限速设置？此操作无法撤销。`,confirmText:'删除'}))return;
     remove.disabled=true;output.textContent='正在删除…';
     try{
      const body=JSON.stringify({mac:d.mac}),options={method:'DELETE',headers:{'Content-Type':'application/json'},body};
      await request('/air-api/traffic',options);
      await request('/air-api/devices',options);
      delete trafficByMac[d.mac];
      lastData.devices=lastData.devices.filter(item=>item.mac!==d.mac);
      dirty=false;render(lastData);
     }catch(error){output.textContent=error.message||'删除失败，请重试';remove.disabled=false;}
    });
    actions.append(remove);
   }
  }
 }
 updateOnline(d.online);
 form.append(label,actions,output);
 form.addEventListener('submit',async event=>{
  event.preventDefault();save.disabled=true;output.textContent='正在保存…';
  try{
   const noteVal=input.value.trim();
   await request('/air-api/devices',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({mac:d.mac,note:noteVal})});
   d.note=noteVal;
   form.closest('.device-card').querySelector('h2').textContent=deviceTitle(d);
   const sub=form.closest('.device-card').querySelector('.device-identity');
   if(sub){
    sub.textContent=d.mac;
   }
   delete input.dataset.dirty;dirty=Boolean(list.querySelector('[data-dirty]'));
   output.textContent='已保存';
   statusLine.textContent=`设备备注已更新为「${noteVal||d.mac}」`;
   statusLine.classList.remove('error');
   render(lastData);
  }catch(error){output.textContent=error.message||'保存失败';}
  finally{save.disabled=false;}
 });
 return {form,input,save,output,updateOnline};
}
function blockedNotice(d,t){
 const box=el('div',undefined,'blocked-note'),copy=el('span','该设备已达到流量配额，当前处于低速停用状态。'),button=el('button','恢复使用','restore-button');
 button.type='button';
 button.addEventListener('click',async()=>{
  button.disabled=true;button.textContent='正在恢复…';
  try{
   await request('/air-api/traffic',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({mac:d.mac,unblock:true})});
   t.down_bytes=0;t.up_bytes=0;t.proxy_down_bytes=0;t.proxy_up_bytes=0;t.blocked=false;
   render(lastData);
  }catch(error){copy.textContent=error.message||'恢复失败，请重试';button.disabled=false;button.textContent='恢复使用';}
 });
 box.append(copy,button);return box;
}

function createCard(d,t,stale){
 const card=el('article',undefined,'device-card'+(t.blocked?' is-blocked':''));
 card.dataset.mac=d.mac;
 const head=el('header',undefined,'device-head'),title=el('div',undefined,'device-title');
 const h2=el('h2',deviceTitle(d));
 const subTitle=el('p',d.mac,'device-identity');
 title.append(h2,subTitle);

 const headActions=el('div',undefined,'device-head-actions');
 const proxyCtrl=el('div',undefined,'device-proxy-ctrl'+(globalProxyEnabled?'':' is-disabled'));
 const proxyLabel=el('span','代理','device-proxy-txt');
 const proxySwitch=el('label',undefined,'device-proxy-switch');
 const proxyInput=el('input');
 proxyInput.type='checkbox';
 proxyInput.className='device-proxy-input';
 proxyInput.checked=t.proxy_enabled!==false;
 proxyInput.disabled=!globalProxyEnabled;
 const proxySlider=el('span',undefined,'device-proxy-slider');
 proxySwitch.append(proxyInput,proxySlider);
 proxySwitch.title=globalProxyEnabled?(proxyInput.checked?'点击关闭此设备代理通道（切换为原生直连）':'点击开启此设备代理通道'):'总代理未开启，需先在“代理设置”页面开启总代理';
 proxyCtrl.append(proxyLabel,proxySwitch);

 proxyInput.addEventListener('change',async()=>{
  if(!globalProxyEnabled)return;
  proxyInput.disabled=true;
  holdUntil=Date.now()+3000;
  const targetState=proxyInput.checked;
  try{
   await request('/air-api/traffic',{
    method:'PUT',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({mac:d.mac,proxy_enabled:targetState})
   });
   t.proxy_enabled=targetState;
   proxySwitch.title=targetState?'点击关闭此设备代理通道（切换为原生直连）':'点击开启此设备代理通道';
   statusLine.textContent=`${d.note||d.mac} 代理通道已${targetState?'开启':'关闭（直连）'}`;
  }catch(e){
   proxyInput.checked=!targetState;
   statusLine.textContent=`修改代理失败: ${e.message}`;
  }finally{
   proxyInput.disabled=!globalProxyEnabled;
  }
 });

 const state=t.blocked?'已停用':stale?'状态未知':d.online?'在线':'离线';
 const chip=el('span',state,'status-chip '+(t.blocked?'blocked':(!d.online||stale)?'offline':''));
 headActions.append(proxyCtrl,chip);
 head.append(title,headActions);
 card.append(head);

 // 简略模式下的紧凑实时网速胶囊条
 const compactPill=el('div',undefined,'compact-speed-pill');
 const compactDown=el('span',undefined,'compact-speed-item compact-speed-down');
 compactDown.innerHTML='<span>↓</span> <strong class="compact-down-val">0 B/s</strong>';
 const compactUp=el('span',undefined,'compact-speed-item compact-speed-up');
 compactUp.innerHTML='<span>↑</span> <strong class="compact-up-val">0 B/s</strong>';
 compactPill.append(compactDown,compactUp);
 card.append(compactPill);

 const traffic=el('section',undefined,'traffic-panel traffic-panel-compact');
 const statDown=el('div',undefined,'traffic-col traffic-col-down');
 const downHead=el('div',undefined,'traffic-col-head');
 const downLabel=el('span','累计下载','traffic-col-title');
 const downStrong=el('strong',fmtBytes(t.down_bytes),'traffic-col-total');
 downHead.append(downLabel,downStrong);

 const directDownBytes=Math.max(0,(t.down_bytes||0)-(t.proxy_down_bytes||0));
 const downSub=el('div',undefined,'traffic-col-sub');
 const directDownWrap=el('span',undefined,'sub-stat stat-direct-down');
 directDownWrap.title='直连下载流量';
 const directDownVal=el('strong',fmtBytes(directDownBytes));
 directDownWrap.append(el('span','直连: '),directDownVal);

 const proxyDownWrap=el('span',undefined,'sub-stat stat-proxy-down');
 proxyDownWrap.title='代理下载流量';
 const proxyDownStrong=el('strong',fmtBytes(t.proxy_down_bytes||0));
 proxyDownWrap.append(el('span','代理: '),proxyDownStrong);
 downSub.append(directDownWrap,proxyDownWrap);
 statDown.append(downHead,downSub);

 const statUp=el('div',undefined,'traffic-col traffic-col-up');
 const upHead=el('div',undefined,'traffic-col-head');
 const upLabel=el('span','累计上传','traffic-col-title');
 const upStrong=el('strong',fmtBytes(t.up_bytes),'traffic-col-total');
 upHead.append(upLabel,upStrong);

 const directUpBytes=Math.max(0,(t.up_bytes||0)-(t.proxy_up_bytes||0));
 const upSub=el('div',undefined,'traffic-col-sub');
 const directUpWrap=el('span',undefined,'sub-stat stat-direct-up');
 directUpWrap.title='直连上传流量';
 const directUpVal=el('strong',fmtBytes(directUpBytes));
 directUpWrap.append(el('span','直连: '),directUpVal);

 const proxyUpWrap=el('span',undefined,'sub-stat stat-proxy-up');
 proxyUpWrap.title='代理上传流量';
 const proxyUpStrong=el('strong',fmtBytes(t.proxy_up_bytes||0));
 proxyUpWrap.append(el('span','代理: '),proxyUpStrong);
 upSub.append(directUpWrap,proxyUpWrap);
 statUp.append(upHead,upSub);

 traffic.append(statDown,statUp);
 card.append(traffic);
 const chart=speedChart(t.samples||[]);
 card.append(chart.panel);
 const details=el('div',undefined,'device-details');
 const ipDetail=detail('IPv4 地址',t.ip||'暂不可用');
 const durDetail=detail('在线时长',d.online&&!stale?duration(d.connected_seconds):'—');
 const lastDetail=detail('最后在线',new Date(d.last_seen).toLocaleString());
 details.append(ipDetail,durDetail,lastDetail);
 card.append(details);
 let blockedBox=null;
 if(t.blocked){blockedBox=blockedNotice(d,t);card.append(blockedBox);}
 let limitCtrl=null,trackWarn=null;
 if(t.ip){limitCtrl=limitPanel(d,t);card.append(limitCtrl.panel);}
 else{trackWarn=el('p','暂无可用 IPv4 地址，当前无法统计或限速。','track-warning');card.append(trackWarn);}
 const noteCtrl=noteForm(d);
 card.append(noteCtrl.form);

 function update(curD,curT,curStale){
  if(!noteCtrl.input.dataset.dirty&&document.activeElement!==noteCtrl.input){
   h2.textContent=deviceTitle(curD);
   subTitle.textContent=curD.mac;
   noteCtrl.input.value=curD.note||'';
  }
  const state=curT.blocked?'已停用':curStale?'状态未知':curD.online?'在线':'离线';
  chip.textContent=state;
  chip.className='status-chip '+(curT.blocked?'blocked':(!curD.online||curStale)?'offline':'');
  card.classList.toggle('is-blocked',Boolean(curT.blocked));

  proxyInput.disabled=!globalProxyEnabled;
  proxyInput.checked=curT.proxy_enabled!==false;
  proxyCtrl.classList.toggle('is-disabled',!globalProxyEnabled);
  proxySwitch.title=globalProxyEnabled?(proxyInput.checked?'点击关闭此设备代理通道（切换为原生直连）':'点击开启此设备代理通道'):'总代理未开启，需先在“代理设置”页面开启总代理';

  const curDirectDown=Math.max(0,(curT.down_bytes||0)-(curT.proxy_down_bytes||0));
  const curDirectUp=Math.max(0,(curT.up_bytes||0)-(curT.proxy_up_bytes||0));
  downStrong.textContent=fmtBytes(curT.down_bytes);
  directDownVal.textContent=fmtBytes(curDirectDown);
  proxyDownStrong.textContent=fmtBytes(curT.proxy_down_bytes||0);
  upStrong.textContent=fmtBytes(curT.up_bytes);
  directUpVal.textContent=fmtBytes(curDirectUp);
  proxyUpStrong.textContent=fmtBytes(curT.proxy_up_bytes||0);

  // 更新紧凑胶囊网速
  const lastSample=curT.samples&&curT.samples.length?curT.samples[curT.samples.length-1]:{};
  const liveDown=(lastSample.direct_down_bps!==undefined?lastSample.direct_down_bps:(lastSample.down_bps||0))+(lastSample.proxy_down_bps||0);
  const liveUp=(lastSample.direct_up_bps!==undefined?lastSample.direct_up_bps:(lastSample.up_bps||0))+(lastSample.proxy_up_bps||0);
  const downValEl=compactDown.querySelector('.compact-down-val');
  const upValEl=compactUp.querySelector('.compact-up-val');
  if(downValEl)downValEl.textContent=fmtRate(liveDown);
  if(upValEl)upValEl.textContent=fmtRate(liveUp);
  compactDown.classList.toggle('is-active',liveDown>1024);
  compactUp.classList.toggle('is-active',liveUp>1024);

  chart.update(curT.samples||[]);
  ipDetail.querySelector('strong').textContent=curT.ip||'暂不可用';
  durDetail.querySelector('strong').textContent=curD.online&&!curStale?duration(curD.connected_seconds):'—';
  lastDetail.querySelector('strong').textContent=new Date(curD.last_seen).toLocaleString();
  if(curT.blocked&&!blockedBox){
   blockedBox=blockedNotice(curD,curT);
   card.insertBefore(blockedBox,limitCtrl?limitCtrl.panel:trackWarn);
  }else if(!curT.blocked&&blockedBox){
   blockedBox.remove();blockedBox=null;
  }
  if(curT.ip&&!limitCtrl){
   if(trackWarn){trackWarn.remove();trackWarn=null;}
   limitCtrl=limitPanel(curD,curT);
   card.insertBefore(limitCtrl.panel,noteCtrl.form);
  }else if(!curT.ip&&!trackWarn){
   if(limitCtrl){limitCtrl.panel.remove();limitCtrl=null;}
   trackWarn=el('p','暂无可用 IPv4 地址，当前无法统计或限速。','track-warning');
   card.insertBefore(trackWarn,noteCtrl.form);
  }
  noteCtrl.updateOnline(curD.online);
 }
 return {card,update};
}

function render(data){
 lastData=data;
 const stale=Boolean(data.error)||!data.sampled_at||Date.now()-Date.parse(data.sampled_at)>45000,online=data.devices.filter(d=>d.online).length;
 const proxySummary=globalProxyEnabled?'<span class="summary-proxy-tag on">总代理已开</span>':'<span class="summary-proxy-tag off">总代理已关</span>';
 const sumEl=document.getElementById('summary');
 if(sumEl)sumEl.innerHTML=stale?'状态暂不可用':`${online} 台在线 · ${data.devices.length} 台已记录 · ${proxySummary}`;
 if(statusLine){
  statusLine.textContent=stale?(data.error||'等待首次采样'):'更新于 '+new Date(data.sampled_at).toLocaleTimeString();
  statusLine.classList.toggle('error',stale||data.storage_warning);
 }
 if(!list)return;
 if(!data.devices.length){
  cardMap.clear();
  list.replaceChildren(el('p',stale?'等待设备数据…':'暂未发现已关联的 Wi-Fi 设备。','empty-state'));
  return;
 }
 const empty=list.querySelector('.empty-state');if(empty)empty.remove();
 const currentMacs=new Set(data.devices.map(d=>d.mac));
 for(const [mac,ctrl] of cardMap){
  if(!currentMacs.has(mac)){ctrl.card.remove();cardMap.delete(mac);}
 }
 data.devices.forEach((d,index)=>{
   // 备注以随身 Wi-Fi 后端数据库为唯一权威数据源，绝不在未经用户点击时私自发起 PUT 回写
   if(!d.note){
    d.note='';
   }
  const t=trafficByMac[d.mac]||{};
  let ctrl=cardMap.get(d.mac);
  if(!ctrl){
   ctrl=createCard(d,t,stale);
   cardMap.set(d.mac,ctrl);
  }else{
   ctrl.update(d,t,stale);
  }
  if(list.children[index]!==ctrl.card){
   list.insertBefore(ctrl.card,list.children[index]||null);
  }
 });
 updateSnifferDeviceOptions(data.devices);
}

async function load(){
 if(busy||dirty||Date.now()<holdUntil||(list&&list.contains(document.activeElement)))return;
 busy=true;if(refreshButton)refreshButton.disabled=true;
 try{
  const [deviceData,trafficData,proxyData]=await Promise.all([
     request('/air-api/devices'),
     request('/air-api/traffic'),
     request('/air-api/proxy').catch(()=>({enabled:false}))
   ]);
   globalProxyEnabled=Boolean(proxyData&&proxyData.enabled);
   trafficByMac={};
   for(const c of trafficData.clients||[])trafficByMac[c.mac]=c;
   if(trafficData.error)deviceData.error=trafficData.error;
   if(trafficData.sampled_at&&(!deviceData.sampled_at||Date.parse(trafficData.sampled_at)<Date.parse(deviceData.sampled_at)))deviceData.sampled_at=trafficData.sampled_at;
   render(deviceData);
 }catch(error){
  if(lastData)render({...lastData,error:'连接暂不可用，保留上次记录'});
  else{cardMap.clear();if(list)list.replaceChildren(el('p','读取失败，请稍后重试。','empty-state'));}
  if(statusLine){
   statusLine.textContent=error.message||'读取失败';
   statusLine.classList.add('error');
  }
  const sumEl=document.getElementById('summary');
  if(sumEl)sumEl.textContent='连接暂不可用';
 }finally{
  busy=false;if(refreshButton)refreshButton.disabled=false;
 }
}

if(refreshButton){
 refreshButton.addEventListener('click',()=>{if(dirty){statusLine.textContent='请先保存已修改的内容，再刷新。';return;}load();});
}

// 清理未备注的设备记录
const cleanUnnoted=el('button','清理未备注记录');
cleanUnnoted.type='button';cleanUnnoted.id='clean-unnoted';cleanUnnoted.className='refresh-button';
cleanUnnoted.setAttribute('aria-label','清理所有未备注的设备记录');
if(refreshButton&&refreshButton.parentElement)refreshButton.parentElement.insertBefore(cleanUnnoted,refreshButton);
cleanUnnoted.addEventListener('click',async()=>{
 if(dirty){statusLine.textContent='请先保存已修改的内容，再清理。';return;}
 if(!await airConfirm({title:'清理所有「未备注」的设备记录？已备注的记录和当前在线的设备会保留。',confirmText:'清理'}))return;
 cleanUnnoted.disabled=true;cleanUnnoted.textContent='正在清理…';
 try{
  const res=await request('/air-api/devices/unnoted',{method:'DELETE'});
  statusLine.textContent=res.cleared>0?`已清理 ${res.cleared} 条未备注记录`:'没有可清理的未备注记录';
  statusLine.classList.remove('error');
  await load();
 }catch(error){statusLine.textContent=error.message||'清理失败';statusLine.classList.add('error');}
 finally{cleanUnnoted.disabled=false;cleanUnnoted.textContent='清理未备注记录';}
});

/* ==========================================================================
   5. 详细模式 / 简略模式 切换与控制
   ========================================================================== */
let viewMode=localStorage.getItem('air_devices_view_mode')||'detailed';
function applyViewMode(mode, triggerAnimation = true){
 const isChanged = (viewMode !== mode);
 viewMode = mode;
 try{ localStorage.setItem('air_devices_view_mode', mode); }catch(e){}
 if(list){
  list.classList.toggle('is-compact', mode === 'compact');
  if (triggerAnimation && isChanged) {
   list.classList.remove('is-mode-switching');
   requestAnimationFrame(() => list.classList.add('is-mode-switching'));
  }
 }
 const btnDetailed=document.getElementById('btn-view-detailed');
 const btnCompact=document.getElementById('btn-view-compact');
 if(btnDetailed){
  btnDetailed.classList.toggle('is-active',mode==='detailed');
  btnDetailed.classList.toggle('active',mode==='detailed');
 }
 if(btnCompact){
  btnCompact.classList.toggle('is-active',mode==='compact');
  btnCompact.classList.toggle('active',mode==='compact');
 }
}
const btnDetailed=document.getElementById('btn-view-detailed');
const btnCompact=document.getElementById('btn-view-compact');
if(btnDetailed)btnDetailed.addEventListener('click',()=>applyViewMode('detailed', true));
if(btnCompact)btnCompact.addEventListener('click',()=>applyViewMode('compact', true));
applyViewMode(viewMode, false);

/* ==========================================================================
   6. 顶部 Tab 切换：设备列表 vs 流量嗅探与抓包（全宽顶格平分无衬底）
   ========================================================================== */
let activeTab=localStorage.getItem('air_devices_active_tab')||'list';
const tabBtnList=document.getElementById('tab-btn-dev-list');
const tabBtnSniffer=document.getElementById('tab-btn-dev-sniffer');
const paneList=document.getElementById('dev-pane-list');
const paneSniffer=document.getElementById('dev-pane-sniffer');

function switchDevTab(tab, animate = true){
 const isChanged = (activeTab !== tab);
 activeTab = tab;
 try{localStorage.setItem('air_devices_active_tab',tab);}catch(e){}
 if(tabBtnList){
  tabBtnList.classList.toggle('is-active',tab==='list');
  tabBtnList.classList.toggle('active',tab==='list');
 }
 if(tabBtnSniffer){
  tabBtnSniffer.classList.toggle('is-active',tab==='sniffer');
  tabBtnSniffer.classList.toggle('active',tab==='sniffer');
 }
 const targetPane = (tab === 'list') ? paneList : paneSniffer;
 const otherPane = (tab === 'list') ? paneSniffer : paneList;
 if (otherPane) {
  otherPane.classList.remove('is-active', 'pane-slide-enter');
 }
 if (targetPane) {
  targetPane.classList.remove('pane-slide-enter');
  targetPane.classList.add('is-active');
  if (animate && isChanged) {
   requestAnimationFrame(() => targetPane.classList.add('pane-slide-enter'));
  }
 }
 if(tab==='sniffer'){
  loadSniffer();
 }
}
if(tabBtnList)tabBtnList.addEventListener('click',()=>switchDevTab('list', true));
if(tabBtnSniffer)tabBtnSniffer.addEventListener('click',()=>switchDevTab('sniffer', true));
switchDevTab(activeTab, false);

/* ==========================================================================
   7. 流量嗅探与抓包 第二界面逻辑
   ========================================================================== */
let snifferRunning=true,snifferLoading=false,allSniffRecords=[],allTopDomains=[];
const snifferDot=document.getElementById('sniffer-status-dot');
const snifferBtnToggle=document.getElementById('btn-sniffer-toggle');
const snifferToggleText=document.getElementById('sniffer-toggle-text');
const snifferBtnClear=document.getElementById('btn-sniffer-clear');
const snifferBtnRefresh=document.getElementById('btn-sniffer-refresh');
const snifferDeviceFilter=document.getElementById('sniffer-device-filter');
const snifferProtoFilter=document.getElementById('sniffer-proto-filter');
const snifferPacketFilter=document.getElementById('sniffer-packet-filter');
const snifferRequireDomainChk=document.getElementById('sniffer-require-domain-chk');
const snifferFilterHint=document.getElementById('sniffer-filter-hint');
const snifferSearchInput=document.getElementById('sniffer-search-input');
const snifferSearchClear=document.getElementById('sniffer-search-clear');

const snifferStatCount=document.getElementById('sniffer-stat-count');
const snifferStatDomains=document.getElementById('sniffer-stat-domains');
const snifferStatConns=document.getElementById('sniffer-stat-conns');
const snifferTopDomainsTags=document.getElementById('sniffer-top-domains-tags');
const snifferRecordsTbody=document.getElementById('sniffer-records-tbody');
const snifferRefreshHint=document.getElementById('sniffer-refresh-hint');

// 常见网站识别标签
function getDomainSiteName(domain){
 if(!domain)return '';
 const d=domain.toLowerCase();
 if(d.includes('wechat.com')||d.includes('weixin.qq.com')||d.includes('qpic.cn'))return '微信';
 if(d.includes('qq.com')||d.includes('tencent.com'))return '腾讯';
 if(d.includes('douyin.com')||d.includes('snssdk.com')||d.includes('bytedance.com')||d.includes('amemv.com'))return '抖音/字节';
 if(d.includes('kuaishou.com')||d.includes('yximgs.com'))return '快手';
 if(d.includes('bilibili.com')||d.includes('hdslb.com'))return '哔哩哔哩';
 if(d.includes('taobao.com')||d.includes('alipay.com')||d.includes('alicdn.com')||d.includes('tmall.com'))return '阿里/淘宝';
 if(d.includes('jd.com')||d.includes('360buyimg.com'))return '京东';
 if(d.includes('baidu.com')||d.includes('bdimg.com'))return '百度';
 if(d.includes('apple.com')||d.includes('icloud.com')||d.includes('mzstatic.com'))return 'Apple';
 if(d.includes('xiaomi.com')||d.includes('miui.com')||d.includes('mi.com'))return '小米';
 if(d.includes('huawei.com')||d.includes('dbankcdn.com'))return '华为';
 if(d.includes('google.com')||d.includes('gstatic.com')||d.includes('youtube.com')||d.includes('googlevideo.com'))return 'Google';
 if(d.includes('microsoft.com')||d.includes('live.com')||d.includes('bing.com'))return '微软';
 if(d.includes('github.com')||d.includes('githubusercontent.com'))return 'GitHub';
 if(d.includes('zhihu.com'))return '知乎';
 if(d.includes('weibo.com')||d.includes('sinaimg.cn'))return '微博';
 return '';
}

let cachedSnifferDevices = [];

function updateSnifferDeviceOptions(devices){
 if(!snifferDeviceFilter)return;
 cachedSnifferDevices = devices || [];
 const currentVal=snifferDeviceFilter.value;
 const opts=['<option value="">全部设备</option>'];
 const addedKeys=new Set();

 (devices||[]).forEach(d=>{
  const key = (d.mac || d.ip || '').toLowerCase();
  if(!key || addedKeys.has(key)) return;
  addedKeys.add(key);

  const name = d.name || (typeof deviceTitle === 'function' ? deviceTitle(d) : key);
  opts.push(`<option value="${key}">${name}</option>`);
 });

 snifferDeviceFilter.innerHTML=opts.join('');
 if(addedKeys.has(currentVal)) {
  snifferDeviceFilter.value=currentVal;
 }
}


function updateSnifferSearchClearBtn() {
 if (!snifferSearchClear || !snifferSearchInput) return;
 if (snifferSearchInput.value.trim().toLowerCase() === 'admin') {
  snifferSearchInput.value = '';
 }
 const val = snifferSearchInput.value.trim();
 snifferSearchClear.style.display = (val.length > 0) ? 'inline-flex' : 'none';
}
function renderSnifferTopDomains(topDomains){
 if(!snifferTopDomainsTags)return;
 const validTop = (topDomains || []).filter(item => item && item.domain && item.domain !== '192.168.0.1' && !item.domain.startsWith('192.168.0.'));
 if(!validTop.length){
  snifferTopDomainsTags.innerHTML='<span style="color:#94a3b8;font-size:11px;">暂无访问域名统计</span>';
  return;
 }
 const frag=document.createDocumentFragment();
 validTop.slice(0,18).forEach(item=>{
  const chip=el('button',undefined,'top-domain-chip');
  chip.type='button';
  const siteName=getDomainSiteName(item.domain);
  const titleText=siteName?`[${siteName}] ${item.domain}`:item.domain;
  chip.title=`点击筛选此域名 · 捕获 ${item.count} 次访问`;
  chip.innerHTML=`<span>${titleText}</span><span class="top-domain-count">${item.count}</span>`;
  chip.addEventListener('click',()=>{
   if(snifferSearchInput){
    snifferSearchInput.value=item.domain;
    updateSnifferSearchClearBtn();
    syncSnifferFilterToBackend();
    renderFilteredSnifferTable();
   }
  });
  frag.append(chip);
 });
 snifferTopDomainsTags.replaceChildren(frag);
}

let syncFilterTimer = null;
function syncSnifferFilterToBackend(){
 if (syncFilterTimer) clearTimeout(syncFilterTimer);
 syncFilterTimer = setTimeout(async ()=>{
  const device = (snifferDeviceFilter ? snifferDeviceFilter.value : '').trim();
  const protocol = (snifferProtoFilter ? snifferProtoFilter.value : '').trim();
  const packet_type = (snifferPacketFilter ? snifferPacketFilter.value : '').trim();
  const require_domain = Boolean(snifferRequireDomainChk && snifferRequireDomainChk.checked);
  const keyword = (snifferSearchInput ? snifferSearchInput.value : '').trim();

  const isFiltering = Boolean(device || protocol || (packet_type && packet_type !== 'all') || require_domain || keyword);
  if (snifferFilterHint) {
   snifferFilterHint.style.display = isFiltering ? 'inline-block' : 'none';
   if (isFiltering) {
    let desc = [];
    if (require_domain) desc.push('已知Host');
    if (protocol) desc.push(protocol);
    if (packet_type && packet_type !== 'all') desc.push(packet_type);
    if (keyword) desc.push('“' + keyword + '”');
    snifferFilterHint.textContent = `源头过滤: ${desc.length ? desc.join('·') : '生效中'}`;
   }
  }

  try {
   await request('/air-api/devices/sniff/filter', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
     device,
     protocol,
     packet_type,
     require_domain,
     keyword
    })
   });
  } catch(e) {}
 }, 300);
}

function filterRecords(records){
 const selectedDevKey=(snifferDeviceFilter?snifferDeviceFilter.value:'').trim().toLowerCase();
 const selectedProto=(snifferProtoFilter?snifferProtoFilter.value:'').trim().toUpperCase();
 const selectedPkt=(snifferPacketFilter?snifferPacketFilter.value:'').trim().toLowerCase();
 const requireDomain=Boolean(snifferRequireDomainChk && snifferRequireDomainChk.checked);
 const kw=(snifferSearchInput?snifferSearchInput.value:'').trim().toLowerCase();

 let devMatchSet = null;
 if(selectedDevKey) {
  devMatchSet = new Set();
  devMatchSet.add(selectedDevKey);
  const targetDev = (cachedSnifferDevices||[]).find(d => 
   (d.mac && d.mac.toLowerCase() === selectedDevKey) || 
   (d.ip && d.ip.toLowerCase() === selectedDevKey)
  );
  if(targetDev) {
   if(targetDev.mac) devMatchSet.add(targetDev.mac.toLowerCase());
   if(targetDev.ip) devMatchSet.add(targetDev.ip.toLowerCase());
   if(Array.isArray(targetDev.addresses)) {
    targetDev.addresses.forEach(a => { if(a) devMatchSet.add(a.toLowerCase()); });
   }
  }
 }

 return records.filter(r=>{
  // 排除与路由器后台自身 (192.168.0.1) 的连接与域名
  if (r.dst_ip === '192.168.0.1' || r.client_ip === '192.168.0.1' || r.domain === '192.168.0.1') {
   return false;
  }

  // 1. 过滤未解析出 Host 的记录
  if(requireDomain && (!r.domain || !r.domain.trim())){
   return false;
  }

  if(devMatchSet){
   const rMac = (r.client_mac || '').toLowerCase();
   const rIp = (r.client_ip || '').toLowerCase();
   const hit = (rMac && devMatchSet.has(rMac)) || (rIp && devMatchSet.has(rIp));
   if(!hit) return false;
  }
  if(selectedProto&&(!r.protocol||r.protocol.toUpperCase()!==selectedProto))return false;

  if(selectedPkt==='raw'){
   if(!r.raw_hex)return false;
  }else if(selectedPkt==='payload'){
   if(!r.raw_hex||!r.bytes||r.bytes<=0)return false;
  }else if(selectedPkt==='conntrack'){
   if(r.raw_hex)return false;
  }

  if(kw){
   const inDomain=(r.domain||'').toLowerCase().includes(kw);
   const inSrc=(r.client_ip||'').toLowerCase().includes(kw)||(r.client_name||'').toLowerCase().includes(kw);
   const inDst=(r.dst_ip||'').toLowerCase().includes(kw);
   const inPort=String(r.dst_port||'').includes(kw);
   const inSummary=(r.pkt_summary||'').toLowerCase().includes(kw);
   const inHex=(r.raw_hex||'').toLowerCase().includes(kw);
   if(!inDomain&&!inSrc&&!inDst&&!inPort&&!inSummary&&!inHex)return false;
  }
  return true;
 });
}

function renderFilteredSnifferTable(){
 if(!snifferRecordsTbody)return;
 const filtered=filterRecords(allSniffRecords);
 if(!filtered.length){
  snifferRecordsTbody.innerHTML='<tr><td colspan="6" class="sniffer-empty-cell">未找到匹配的抓包流水记录</td></tr>';
  return;
 }
 const rows=filtered.slice(0,150).map(r=>{
  const protoCls='proto-'+(r.protocol||'tcp').toLowerCase();
  const timeStr=r.time||(r.timestamp?new Date(r.timestamp*1000).toLocaleTimeString():'—');
  const siteName=getDomainSiteName(r.domain);
  const siteBadge=siteName?`<span class="site-badge" style="background:#eff6ff;color:#2563eb;padding:1px 5px;border-radius:4px;font-size:10px;margin-right:5px;font-weight:700;">${siteName}</span>`:'';
  const domainDisplay=r.domain?`${siteBadge}${r.domain}`:'<span style="color:#94a3b8;font-style:italic;">未解析出 Host/SNI</span>';
  const srcDisplay=r.client_name&&r.client_name!==r.client_ip?`<b>${r.client_name}</b><br><small style="color:#64748b;font-family:monospace;">${r.client_ip}</small>`:`<span style="font-family:monospace;font-weight:600;">${r.client_ip||'—'}</span>`;
  const dstDisplay=`<span style="font-family:monospace;">${r.dst_ip||'—'}:${r.dst_port||'—'}</span>`;

  return `<tr>
   <td style="color:#64748b;font-family:monospace;font-size:11px;">${timeStr}</td>
   <td>${srcDisplay}</td>
   <td><span class="sniffer-proto-badge ${protoCls}">${r.protocol||'TCP'}</span></td>
   <td class="sniffer-domain-cell" title="${r.domain||''}">${domainDisplay}</td>
   <td>${dstDisplay}</td>
   <td style="white-space:nowrap;">
    <button type="button" class="sniffer-btn sniffer-btn-raw" style="padding:2px 7px;font-size:11px;margin-right:4px;" onclick="window.__airShowRawPacket(${r.id})">报文</button>
    <button type="button" class="sniffer-btn" style="padding:2px 7px;font-size:11px;" onclick="window.__airFilterSnifferDomain('${r.domain||r.dst_ip}')">过滤</button>
   </td>
  </tr>`;
 });
 snifferRecordsTbody.innerHTML=rows.join('');
}

window.__airFilterSnifferDomain=function(keyword){
 if(!keyword||!snifferSearchInput)return;
 snifferSearchInput.value=keyword;
 updateSnifferSearchClearBtn();
 renderFilteredSnifferTable();
};

function formatHexDump(hexStr) {
 if (!hexStr || hexStr.length < 2) return '<div style="color:#94a3b8;padding:8px;">无可用原始报文 Hex 数据</div>';
 const bytes = [];
 for (let i = 0; i < hexStr.length; i += 2) {
  bytes.push(parseInt(hexStr.substr(i, 2), 16));
 }
 let lines = [];
 for (let i = 0; i < bytes.length; i += 16) {
  const offset = i.toString(16).padStart(4, '0') + ':';
  const chunk = bytes.slice(i, i + 16);
  let hex1 = [], hex2 = [];
  for (let j = 0; j < 8; j++) {
   hex1.push(j < chunk.length ? chunk[j].toString(16).padStart(2, '0') : '  ');
  }
  for (let j = 8; j < 16; j++) {
   hex2.push(j < chunk.length ? chunk[j].toString(16).padStart(2, '0') : '  ');
  }
  const hexPart = hex1.join(' ') + '   ' + hex2.join(' ');
  let asciiPart = '';
  for (let j = 0; j < chunk.length; j++) {
   const b = chunk[j];
   if (b >= 32 && b <= 126) {
    if (b === 60) asciiPart += '&lt;';
    else if (b === 62) asciiPart += '&gt;';
    else if (b === 38) asciiPart += '&amp;';
    else asciiPart += String.fromCharCode(b);
   } else {
    asciiPart += '.';
   }
  }
  lines.push(`<div class="hexdump-line"><span class="hexdump-offset">${offset}</span>  <span class="hexdump-bytes">${hexPart}</span>  <span class="hexdump-ascii">${asciiPart}</span></div>`);
 }
 return lines.join('');
}

function dissectPacket(hexStr, r) {
 if (!hexStr || hexStr.length < 28) {
  return '<div class="tree-node"><span class="tree-node-title">▸ 连接元数据</span><div class="tree-node-leaf">该记录来自 Linux 内核连接跟踪采样或报文长度不足</div></div>';
 }
 const bytes = [];
 for (let i = 0; i < hexStr.length; i += 2) {
  bytes.push(parseInt(hexStr.substr(i, 2), 16));
 }
 const dstMac = bytes.slice(0, 6).map(b => b.toString(16).padStart(2, '0')).join(':');
 const srcMac = bytes.slice(6, 12).map(b => b.toString(16).padStart(2, '0')).join(':');
 const etherType = (bytes[12] << 8) | bytes[13];
 const etherTypeStr = etherType === 0x0800 ? 'IPv4 (0x0800)' : (etherType === 0x86dd ? 'IPv6 (0x86dd)' : '0x' + etherType.toString(16).padStart(4, '0'));

 let html = '';
 html += `<div class="tree-node">
  <div class="tree-node-title">▾ Frame &amp; Ethernet II (以太网数据链路层)</div>
  <div class="tree-node-leaf">源 MAC (Source): <b>${srcMac}</b></div>
  <div class="tree-node-leaf">目标 MAC (Destination): <b>${dstMac}</b></div>
  <div class="tree-node-leaf">封装协议类型 (Type): ${etherTypeStr}</div>
  <div class="tree-node-leaf">捕获截断长度: ${bytes.length} 字节 (总流量: ${r.bytes || bytes.length} 字节)</div>
 </div>`;

 let transOffset = 14;
 let ipProto = 0;
 let srcIpStr = r.client_ip;
 let dstIpStr = r.dst_ip;

 if (etherType === 0x0800 && bytes.length >= 34) {
  const ihl = (bytes[14] & 0x0f) * 4;
  const totLen = (bytes[16] << 8) | bytes[17];
  const ttl = bytes[22];
  ipProto = bytes[23];
  srcIpStr = bytes.slice(26, 30).join('.');
  dstIpStr = bytes.slice(30, 34).join('.');
  transOffset = 14 + ihl;
  const protoName = ipProto === 6 ? 'TCP (6)' : (ipProto === 17 ? 'UDP (17)' : String(ipProto));

  html += `<div class="tree-node">
   <div class="tree-node-title">▾ Internet Protocol Version 4 (网络层 IPv4)</div>
   <div class="tree-node-leaf">源 IP (Source): <b>${srcIpStr}</b></div>
   <div class="tree-node-leaf">目标 IP (Destination): <b>${dstIpStr}</b></div>
   <div class="tree-node-leaf">首部长度 (IHL): ${ihl} 字节 | 报文总长度: ${totLen} 字节</div>
   <div class="tree-node-leaf">生存时间 (TTL): ${ttl} | 传输层协议: <b>${protoName}</b></div>
  </div>`;
 } else if (etherType === 0x86dd && bytes.length >= 54) {
  ipProto = bytes[20];
  const hopLimit = bytes[21];
  transOffset = 54;
  const protoName = ipProto === 6 ? 'TCP (6)' : (ipProto === 17 ? 'UDP (17)' : String(ipProto));

  html += `<div class="tree-node">
   <div class="tree-node-title">▾ Internet Protocol Version 6 (网络层 IPv6)</div>
   <div class="tree-node-leaf">源 IP (Source): <b>${srcIpStr}</b></div>
   <div class="tree-node-leaf">目标 IP (Destination): <b>${dstIpStr}</b></div>
   <div class="tree-node-leaf">下一报头 (Next Header): <b>${protoName}</b> | 跳数限制 (Hop Limit): ${hopLimit}</div>
  </div>`;
 }

 if (ipProto === 6 && bytes.length >= transOffset + 20) {
  const srcPort = (bytes[transOffset] << 8) | bytes[transOffset + 1];
  const dstPort = (bytes[transOffset + 2] << 8) | bytes[transOffset + 3];
  const seq = ((bytes[transOffset + 4] << 24) | (bytes[transOffset + 5] << 16) | (bytes[transOffset + 6] << 8) | bytes[transOffset + 7]) >>> 0;
  const ack = ((bytes[transOffset + 8] << 24) | (bytes[transOffset + 9] << 16) | (bytes[transOffset + 10] << 8) | bytes[transOffset + 11]) >>> 0;
  const tcpHdrLen = (bytes[transOffset + 12] >> 4) * 4;
  const flags = bytes[transOffset + 13];
  const flagList = [];
  if (flags & 0x20) flagList.push('URG');
  if (flags & 0x10) flagList.push('ACK');
  if (flags & 0x08) flagList.push('PSH');
  if (flags & 0x04) flagList.push('RST');
  if (flags & 0x02) flagList.push('SYN');
  if (flags & 0x01) flagList.push('FIN');
  const windowSize = (bytes[transOffset + 14] << 8) | bytes[transOffset + 15];

  html += `<div class="tree-node">
   <div class="tree-node-title">▾ Transmission Control Protocol (传输层 TCP)</div>
   <div class="tree-node-leaf">端口: <b>${srcPort}</b> ➔ <b>${dstPort}</b></div>
   <div class="tree-node-leaf">序列号 (Seq): ${seq} | 确认号 (Ack): ${ack}</div>
   <div class="tree-node-leaf">标志位 (Flags): <b>[${flagList.join(', ')}]</b> (0x${flags.toString(16).padStart(2, '0')})</div>
   <div class="tree-node-leaf">窗口大小 (Window): ${windowSize} | TCP 首部长度: ${tcpHdrLen} 字节</div>
  </div>`;
 } else if (ipProto === 17 && bytes.length >= transOffset + 8) {
  const srcPort = (bytes[transOffset] << 8) | bytes[transOffset + 1];
  const dstPort = (bytes[transOffset + 2] << 8) | bytes[transOffset + 3];
  const udpLen = (bytes[transOffset + 4] << 8) | bytes[transOffset + 5];

  html += `<div class="tree-node">
   <div class="tree-node-title">▾ User Datagram Protocol (传输层 UDP)</div>
   <div class="tree-node-leaf">端口: <b>${srcPort}</b> ➔ <b>${dstPort}</b></div>
   <div class="tree-node-leaf">UDP 长度: ${udpLen} 字节</div>
  </div>`;
 }

 if (r.domain || r.pkt_summary) {
  html += `<div class="tree-node">
   <div class="tree-node-title">▾ Application &amp; Metadata (应用层与反查分析)</div>
   ${r.domain ? `<div class="tree-node-leaf">解析域名/SNI/Host: <b style="color:#2563eb;">${r.domain}</b></div>` : ''}
   ${r.pkt_summary ? `<div class="tree-node-leaf">报文摘要标记: <b>${r.pkt_summary}</b></div>` : ''}
   <div class="tree-node-leaf">会话状态: <span class="sniffer-proto-badge proto-${(r.protocol||'tcp').toLowerCase()}">${r.state || 'ACTIVE'}</span></div>
  </div>`;
 }

 return html;
}

window.__airShowRawPacket = function(recordId) {
 const r = (allSniffRecords || []).find(x => x.id === recordId);
 if (!r) {
  airToast('未找到该条抓包记录', 'error');
  return;
 }

 const existingModal = document.getElementById('air-raw-packet-modal-root');
 if (existingModal) existingModal.remove();

 const backdrop = document.createElement('div');
 backdrop.id = 'air-raw-packet-modal-root';
 backdrop.className = 'raw-pkt-modal-backdrop';

 const hasHex = Boolean(r.raw_hex && r.raw_hex.length >= 2);
 const hexDumpHtml = hasHex ? formatHexDump(r.raw_hex) :
  `<div style="padding:16px;color:#94a3b8;line-height:1.6;">
    <div style="font-weight:700;color:#f59e0b;margin-bottom:6px;">ℹ️ 该记录为 Linux 内核连接跟踪表 (nf_conntrack) 轮询采样条目</div>
    内核连接跟踪表仅驻留网络会话四元组与收发字节计数，不保存链路层原始二进制帧。<br>
    当终端重新握手或底层 Raw Socket 捕获到出站明文/TLS 首包时，即可在此查看 16 进制 Raw Hex 对照。
   </div>`;

 const treeHtml = hasHex ? dissectPacket(r.raw_hex, r) :
  `<div class="tree-node">
    <div class="tree-node-title">▾ Linux Kernel Conntrack Session (内核会话元数据)</div>
    <div class="tree-node-leaf">来源设备: <b>${r.client_name || r.client_ip}</b> (${r.client_ip})</div>
    <div class="tree-node-leaf">目标端点: <b>${r.dst_ip}:${r.dst_port}</b></div>
    <div class="tree-node-leaf">协议类型: <b>${r.protocol}</b> | 会话状态: <b>${r.state}</b></div>
    <div class="tree-node-leaf">反查主机名: <b>${r.domain || '未解析出域名 (未命中 DNS 学习)'}</b></div>
    <div class="tree-node-leaf">连接累计流量: <b>${r.bytes} 字节</b></div>
   </div>`;

 const modalInner = `
  <div class="raw-pkt-modal" role="dialog" aria-modal="true">
   <div class="raw-pkt-header">
    <div class="raw-pkt-title">
     <span class="sniffer-proto-badge proto-${(r.protocol||'tcp').toLowerCase()}">${r.protocol}</span>
     <h3>原始网络报文数据分析 · #${r.id}</h3>
    </div>
    <button type="button" class="raw-pkt-close" id="btn-raw-pkt-close" aria-label="关闭">✕</button>
   </div>
   <div class="raw-pkt-body">
    <div class="raw-pkt-info-grid">
     <div class="raw-pkt-info-item">
      <span class="raw-pkt-info-label">抓取时间</span>
      <span class="raw-pkt-info-val">${r.time || '—'}</span>
     </div>
     <div class="raw-pkt-info-item">
      <span class="raw-pkt-info-label">来源内网设备</span>
      <span class="raw-pkt-info-val">${r.client_name ? `${r.client_name} (${r.client_ip})` : r.client_ip}</span>
     </div>
     <div class="raw-pkt-info-item">
      <span class="raw-pkt-info-label">目标网络端点</span>
      <span class="raw-pkt-info-val">${r.dst_ip}:${r.dst_port}</span>
     </div>
     <div class="raw-pkt-info-item">
      <span class="raw-pkt-info-label">分析域名 / Host</span>
      <span class="raw-pkt-info-val" style="color:#2563eb;">${r.domain || '未命中 Host / SNI'}</span>
     </div>
     ${r.pkt_summary ? `
     <div class="raw-pkt-info-item" style="grid-column: 1 / -1;">
      <span class="raw-pkt-info-label">报文结构摘要</span>
      <span class="raw-pkt-info-val" style="color:#059669;">${r.pkt_summary}</span>
     </div>` : ''}
    </div>

    <div class="raw-pkt-section-title">
     <span>协议分层解析树 (Packet Dissection)</span>
    </div>
    <div class="raw-tree-box">
     ${treeHtml}
    </div>

    <div class="raw-pkt-section-title">
     <span>Wireshark 十六进制与 ASCII 对照视图 (Raw Hex Dump)</span>
     ${hasHex ? `<span style="font-size:11px;font-weight:normal;color:#64748b;">截取前 ${r.raw_hex.length / 2} 字节</span>` : ''}
    </div>
    <div class="raw-hex-container" id="raw-pkt-hex-content">
     ${hexDumpHtml}
    </div>
   </div>
   <div class="raw-pkt-footer">
    ${hasHex ? `<button type="button" class="sniffer-btn" id="btn-raw-pkt-copy-hex" style="padding:6px 12px;font-size:12px;">复制 Hex 文本</button>` : ''}
    <button type="button" class="sniffer-btn" id="btn-raw-pkt-copy-json" style="padding:6px 12px;font-size:12px;">复制记录 JSON</button>
    <button type="button" class="sniffer-btn" id="btn-raw-pkt-done" style="padding:6px 14px;font-size:12px;background:#3b82f6;color:#ffffff;border-color:#2563eb;">关闭</button>
   </div>
  </div>
 `;

 backdrop.innerHTML = modalInner;
 document.body.appendChild(backdrop);

 function closeModal() {
  document.removeEventListener('keydown', handleKey);
  backdrop.remove();
 }

 function handleKey(e) {
  if (e.key === 'Escape') closeModal();
 }
 document.addEventListener('keydown', handleKey);

 backdrop.addEventListener('click', (e) => {
  if (e.target === backdrop) closeModal();
 });

 const btnClose = backdrop.querySelector('#btn-raw-pkt-close');
 if (btnClose) btnClose.addEventListener('click', closeModal);

 const btnDone = backdrop.querySelector('#btn-raw-pkt-done');
 if (btnDone) btnDone.addEventListener('click', closeModal);

 const btnCopyHex = backdrop.querySelector('#btn-raw-pkt-copy-hex');
 if (btnCopyHex && r.raw_hex) {
  btnCopyHex.addEventListener('click', async () => {
   try {
    await navigator.clipboard.writeText(r.raw_hex);
    btnCopyHex.textContent = '已复制 Hex！';
    setTimeout(() => { btnCopyHex.textContent = '复制 Hex 文本'; }, 1500);
   } catch(e) {
    airToast('复制失败，请手动选取复制', 'error');
   }
  });
 }

 const btnCopyJson = backdrop.querySelector('#btn-raw-pkt-copy-json');
 if (btnCopyJson) {
  btnCopyJson.addEventListener('click', async () => {
   try {
    await navigator.clipboard.writeText(JSON.stringify(r, null, 2));
    btnCopyJson.textContent = '已复制 JSON！';
    setTimeout(() => { btnCopyJson.textContent = '复制记录 JSON'; }, 1500);
   } catch(e) {
    airToast('复制失败，请手动选取复制', 'error');
   }
  });
 }
};

function updateSnifferRunningUI(running){
 snifferRunning=running;
 if(snifferDot)snifferDot.classList.toggle('is-running',running);
 if(snifferBtnToggle)snifferBtnToggle.classList.toggle('is-paused',!running);
 if(snifferToggleText)snifferToggleText.textContent=running?'暂停抓包':'继续抓包';
 if(snifferRefreshHint)snifferRefreshHint.textContent=running?'● 自动更新中 (每 2 秒)':'⏸ 已暂停抓包';
}

async function loadSniffer(){
 if(snifferLoading)return;
 snifferLoading=true;
 if(snifferRefreshHint&&snifferRunning)snifferRefreshHint.textContent='● 正在同步抓包数据…';
 try{
  const data=await request('/air-api/devices/sniff');
  updateSnifferRunningUI(Boolean(data.running));
  if(snifferStatCount)snifferStatCount.textContent=data.total_captured||data.total_records||0;
  if(snifferStatDomains)snifferStatDomains.textContent=data.unique_domains||(data.top_domains?data.top_domains.length:0);
  if(snifferStatConns)snifferStatConns.textContent=data.active_conns||0;

  allSniffRecords=Array.isArray(data.records)?data.records:[];
  allTopDomains=Array.isArray(data.top_domains)?data.top_domains:[];

  if(Array.isArray(data.devices)&&data.devices.length){
   updateSnifferDeviceOptions(data.devices);
  }
  renderSnifferTopDomains(allTopDomains);
  renderFilteredSnifferTable();
 }catch(err){
  if(snifferRefreshHint)snifferRefreshHint.textContent='同步失败: '+(err.message||'网络错误');
 }finally{
  snifferLoading=false;
 }
}

if(snifferBtnToggle){
 snifferBtnToggle.addEventListener('click',async()=>{
  const target=!snifferRunning;
  snifferBtnToggle.disabled=true;
  try{
   const res=await request('/air-api/devices/sniff',{
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({running:target})
   });
   const actualState=res&&res.running!==undefined?Boolean(res.running):target;
   updateSnifferRunningUI(actualState);
   if(actualState){
    await loadSniffer();
   }
  }catch(e){
   airToast('切换抓包状态失败: '+e.message, 'error');
  }finally{
   snifferBtnToggle.disabled=false;
  }
 });
}

if(snifferBtnClear){
 snifferBtnClear.addEventListener('click',async()=>{
  if(!await airConfirm({title:'确定清空所有捕获的局域网流量访问记录？',confirmText:'清空'}))return;
  snifferBtnClear.disabled=true;
  try{
   await request('/air-api/devices/sniff',{method:'DELETE'});
   allSniffRecords=[];
   allTopDomains=[];
   renderSnifferTopDomains([]);
   renderFilteredSnifferTable();
   if(snifferStatCount)snifferStatCount.textContent='0';
   if(snifferStatDomains)snifferStatDomains.textContent='0';
   if(snifferStatConns)snifferStatConns.textContent='0';
  }catch(e){
   airToast('清空记录失败: '+e.message, 'error');
  }finally{
   snifferBtnClear.disabled=false;
  }
 });
}

if(snifferBtnRefresh){
 snifferBtnRefresh.addEventListener('click',()=>{loadSniffer();});
}
if(snifferDeviceFilter){
 snifferDeviceFilter.addEventListener('change',()=>{
  syncSnifferFilterToBackend();
  renderFilteredSnifferTable();
 });
}
if(snifferProtoFilter){
 snifferProtoFilter.addEventListener('change',()=>{
  syncSnifferFilterToBackend();
  renderFilteredSnifferTable();
 });
}
if(snifferPacketFilter){
 snifferPacketFilter.addEventListener('change',()=>{
  syncSnifferFilterToBackend();
  renderFilteredSnifferTable();
 });
}
if(snifferRequireDomainChk){
 snifferRequireDomainChk.addEventListener('change',()=>{
  syncSnifferFilterToBackend();
  renderFilteredSnifferTable();
 });
}
if(snifferSearchInput){
 snifferSearchInput.addEventListener('input',()=>{
  updateSnifferSearchClearBtn();
  syncSnifferFilterToBackend();
  renderFilteredSnifferTable();
 });
}
if(snifferSearchClear){
 snifferSearchClear.addEventListener('click',(e)=>{
  e.stopPropagation();
  if(snifferSearchInput){
   snifferSearchInput.value='';
   snifferSearchInput.focus();
  }
  updateSnifferSearchClearBtn();
  syncSnifferFilterToBackend();
  renderFilteredSnifferTable();
 });
}

// 首次拉取与全局页面激活恢复
window.airStart_devices=function(){
 try{
  if (snifferSearchInput && snifferSearchInput.value.trim().toLowerCase() === 'admin') {
   snifferSearchInput.value = '';
   if (snifferSearchClear) snifferSearchClear.style.display = 'none';
  }
  const savedTab=localStorage.getItem('air_devices_active_tab')||'list';
  const savedMode=localStorage.getItem('air_devices_view_mode')||'detailed';
  switchDevTab(savedTab);
  applyViewMode(savedMode);
  if(savedTab==='sniffer')loadSniffer();
  else load();
 }catch(e){}
};
window.airStart_devices();

// 定时器：根据活跃 Tab 智能更新
setInterval(()=>{
 const _s=document.getElementById('devices-section');
 if((_s&&_s.hidden)||document.hidden)return;
 if(activeTab==='sniffer'){
  if(snifferRunning)loadSniffer();
 }else{
  load();
 }
},2000);

document.addEventListener('visibilitychange',()=>{
 if(!document.hidden){
  if(activeTab==='sniffer')loadSniffer();
  else load();
 }
});
})();
