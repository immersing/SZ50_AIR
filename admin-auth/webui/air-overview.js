/* One system response supplies the overview, temperatures and battery details. */
(function(){
 const set=(id,value)=>{const el=document.getElementById(id);if(el)el.textContent=value;};
 const numeric=value=>value!==null&&value!==undefined&&value!==''&&Number.isFinite(Number(value));
 const number=(value,divisor,unit,digits=0)=>numeric(value)?(Number(value)/divisor).toFixed(digits)+unit:'--';
 const names={Charging:'充电中',Discharging:'放电中',Full:'已充满','Not charging':'未充电',Unknown:'未知',Good:'良好',Overheat:'过热',Dead:'失效',Overvoltage:'过压',Cold:'过冷',Normal:'正常',High:'高',Low:'低',Critical:'极低','Li-ion':'锂离子'};
 const label=value=>value===null||value===undefined||value===''?'--':names[String(value).trim()]||String(value);
 const binary=(value,yes,no)=>value===1||value==='1'?yes:value===0||value==='0'?no:'--';
 function row(body,title,value){const tr=document.createElement('tr');for(const text of [title,value]){const td=document.createElement('td');td.textContent=text;tr.appendChild(td);}body.appendChild(tr);}

 function formatDuration(seconds){
  if(!numeric(seconds)||seconds<=0)return '—';
  const hrs=Math.floor(seconds/3600);
  const mins=Math.round((seconds%3600)/60);
  if(hrs>0){
   return mins>0?`约 ${hrs} 小时 ${mins} 分钟`:`约 ${hrs} 小时`;
  }
  return mins>0?`约 ${mins} 分钟`:'即将完成';
 }

 /* ================= 电池低电量 Windows 通知中心系统提醒 ================= */
 const batNotifyState = {
  lastNotifiedCap: null,
  lastNotifiedTime: 0,
  hasWarnedLow: false,
  hasWarnedCritical: false
 };

 function showToastTip(msg) {
  if (typeof window.showToast === 'function') {
   window.showToast(msg);
  } else {
   var tip = document.createElement('div');
   tip.style.cssText = 'position:fixed;bottom:24px;left:50%;transform:translateX(-50%);background:rgba(20,24,35,0.92);color:#e2e8f0;padding:8px 18px;border-radius:20px;font-size:13px;z-index:99999;box-shadow:0 8px 24px rgba(0,0,0,0.35);backdrop-filter:blur(8px);border:1px solid rgba(255,255,255,0.1);transition:opacity .3s;pointer-events:none;';
   tip.textContent = msg;
   document.body.appendChild(tip);
   setTimeout(function() {
    tip.style.opacity = '0';
    setTimeout(function() { if (tip.parentNode) tip.parentNode.removeChild(tip); }, 320);
   }, 3000);
  }
 }

 function isSecureEnv() {
  return !!(window.isSecureContext || window.location.protocol === 'https:' || window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1');
 }

 // 播放低电量提示蜂鸣音（无需 HTTPS，Web Audio 原生合成）
 function playLowBatteryBeep() {
  try {
   var AC = window.AudioContext || window.webkitAudioContext;
   if (!AC) return;
   var actx = new AC();
   var osc = actx.createOscillator();
   var gain = actx.createGain();
   osc.type = 'sine';
   osc.frequency.setValueAtTime(880, actx.currentTime);
   osc.frequency.setValueAtTime(659.25, actx.currentTime + 0.12);
   gain.gain.setValueAtTime(0.18, actx.currentTime);
   gain.gain.exponentialRampToValueAtTime(0.001, actx.currentTime + 0.42);
   osc.connect(gain);
   gain.connect(actx.destination);
   osc.start();
   osc.stop(actx.currentTime + 0.45);
  } catch (e) {}
 }

 // 网页标签页闪烁提醒（切换到其他网页或软件时亦能醒目看见）
 var titleBlinkTimer = null;
 var origDocTitle = document.title;
 function blinkTabTitle(cap) {
  if (titleBlinkTimer) clearInterval(titleBlinkTimer);
  var flag = true;
  var count = 0;
  titleBlinkTimer = setInterval(function() {
   document.title = flag ? ('[低电量 ' + cap + '%] ' + origDocTitle) : origDocTitle;
   flag = !flag;
   if (++count > 20) {
    clearInterval(titleBlinkTimer);
    titleBlinkTimer = null;
    document.title = origDocTitle;
   }
  }, 900);
 }

 // 网页顶部高质感低电量横幅
 function showBannerAlert(title, body) {
  var old = document.getElementById('air-low-bat-banner');
  if (old) old.remove();
  var b = document.createElement('div');
  b.id = 'air-low-bat-banner';
  b.style.cssText = 'position:fixed;top:20px;left:50%;transform:translateX(-50%);z-index:999999;background:rgba(20,24,35,0.94);border:1px solid rgba(239,68,68,0.5);box-shadow:0 12px 32px rgba(0,0,0,0.5), 0 0 16px rgba(239,68,68,0.3);border-radius:12px;padding:12px 20px;color:#fff;font-family:sans-serif;max-width:90vw;display:flex;align-items:center;gap:12px;backdrop-filter:blur(10px);cursor:pointer;';
  b.innerHTML = '<span style="color:#f87171;"><svg class="ui-ico"><use href="#i-battery"/></svg></span><div><div style="font-weight:600;font-size:14px;color:#fca5a5;">' + title + '</div><div style="font-size:12px;color:#cbd5e1;margin-top:2px;">' + body + '</div></div><span style="margin-left:12px;color:#94a3b8;font-size:16px;">✕</span>';
  b.onclick = function() { b.remove(); };
  document.body.appendChild(b);
  setTimeout(function() { if (b.parentNode) b.remove(); }, 12000);
 }

 // 非 HTTPS 下的开启说明弹窗
 function showHttpHelpModal() {
  var old = document.getElementById('air-http-help-modal');
  if (old) old.remove();
  var curOrigin = window.location.origin;
  var isEdge = navigator.userAgent.indexOf('Edg') !== -1;
  var flagUrl = isEdge ? 'edge://flags/#unsafely-treat-insecure-origin-as-secure' : 'chrome://flags/#unsafely-treat-insecure-origin-as-secure';
  var flagBrowser = isEdge ? 'Edge' : 'Chrome';

  var modal = document.createElement('div');
  modal.id = 'air-http-help-modal';
  modal.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,0.65);z-index:1000000;display:flex;align-items:center;justify-content:center;padding:16px;backdrop-filter:blur(4px);';
  modal.innerHTML = '<div style="background:#1e293b;border:1px solid rgba(255,255,255,0.15);border-radius:14px;max-width:480px;width:100%;padding:22px;color:#f1f5f9;box-shadow:0 20px 40px rgba(0,0,0,0.5);font-size:13px;line-height:1.6;">'
    + '<div style="font-size:16px;font-weight:600;margin-bottom:10px;color:#38bdf8;display:flex;align-items:center;gap:8px;"><span><svg class="ui-ico"><use href="#i-bell"/></svg></span>开启 Windows 系统通知权限说明</div>'
    + '<p style="color:#cbd5e1;margin-bottom:12px;">因设备运行在局域网（HTTP），现代浏览器（' + flagBrowser + '）默认限制了系统级 Toast 通知权限。您只需 10 秒即可解锁：</p>'
    + '<div style="background:#0f172a;padding:10px 12px;border-radius:8px;border:1px solid #334155;margin-bottom:10px;">'
    + '  <div style="color:#94a3b8;font-size:11px;">1. 在浏览器新标签页打开网址：</div>'
    + '  <div style="color:#38bdf8;font-weight:600;word-break:break-all;margin-top:2px;user-select:all;">' + flagUrl + '</div>'
    + '</div>'
    + '<div style="background:#0f172a;padding:10px 12px;border-radius:8px;border:1px solid #334155;margin-bottom:14px;">'
    + '  <div style="color:#94a3b8;font-size:11px;">2. 在该配置输入框填入当前设备地址：</div>'
    + '  <div style="color:#4ade80;font-weight:600;word-break:break-all;margin-top:2px;user-select:all;">' + curOrigin + '</div>'
    + '  <div style="color:#94a3b8;font-size:11px;margin-top:4px;">右侧下拉选 <b>Enabled</b>，点击右下角 <b>Relaunch (重启浏览器)</b> 即可！</div>'
    + '</div>'
    + '<p style="color:#94a3b8;font-size:12px;margin-bottom:16px;"><svg class="ui-ico"><use href="#i-bulb"/></svg> 即使未开启，页面内也已内置<b>蜂鸣警报</b>与<b>顶部高亮横幅</b>提醒。</p>'
    + '<div style="text-align:right;"><button id="air-close-help" style="background:#3b82f6;color:#fff;border:none;padding:8px 20px;border-radius:6px;cursor:pointer;font-weight:500;">我知道了</button></div>'
    + '</div>';
  document.body.appendChild(modal);
  modal.querySelector('#air-close-help').onclick = function() { modal.remove(); };
  modal.onclick = function(e) { if (e.target === modal) modal.remove(); };
 }

 // 请求浏览器通知权限
 function requestBatteryNotificationPermission(interactive) {
  if (!isSecureEnv() || !('Notification' in window)) {
   if (interactive) showHttpHelpModal();
   return;
  }
  if (Notification.permission === 'default') {
   try {
    var p = Notification.requestPermission();
    if (p && typeof p.then === 'function') {
     p.then(function(perm) {
      if (perm === 'granted' && interactive) {
       showToastTip('已成功开启 Windows 系统低电量通知提醒');
      } else if (perm === 'denied' && interactive) {
       showToastTip('通知权限已被拒绝，请在地址栏左侧网站设置中允许通知');
      }
     }).catch(function() {});
    }
   } catch (e) {
    if (interactive) showHttpHelpModal();
   }
  } else if (Notification.permission === 'granted' && interactive) {
   showToastTip('Windows 系统低电量提醒已处于开启状态（低于 10% 自动通知）');
  } else if (Notification.permission === 'denied' && interactive) {
   showToastTip('Windows 通知权限已被浏览器禁止，请在浏览器地址栏左侧图标中开启通知权限');
  }
 }

 // 页面加载或初次交互时静默申请一次
 if ('Notification' in window && Notification.permission === 'default') {
  var handleFirstInteraction = function() {
   requestBatteryNotificationPermission(false);
   window.removeEventListener('pointerdown', handleFirstInteraction);
   window.removeEventListener('keydown', handleFirstInteraction);
  };
  window.addEventListener('pointerdown', handleFirstInteraction, { passive: true, once: true });
  window.addEventListener('keydown', handleFirstInteraction, { passive: true, once: true });
 }

 // 触发低电量提醒（双重：支持原生 Windows 通知 + 网页蜂鸣与横幅）
 function triggerLowBatteryNotification(cap, status) {
  var now = Date.now();
  var isCritical = (cap <= 5);

  // 频控策略
  var shouldNotify = false;
  if (isCritical && !batNotifyState.hasWarnedCritical) {
   shouldNotify = true;
  } else if (!batNotifyState.hasWarnedLow) {
   shouldNotify = true;
  } else if (batNotifyState.lastNotifiedCap !== null && cap < batNotifyState.lastNotifiedCap && (now - batNotifyState.lastNotifiedTime >= 5 * 60 * 1000)) {
   shouldNotify = true;
  } else if (now - batNotifyState.lastNotifiedTime >= 15 * 60 * 1000) {
   shouldNotify = true;
  }

  if (!shouldNotify) return;

  batNotifyState.lastNotifiedCap = cap;
  batNotifyState.lastNotifiedTime = now;
  batNotifyState.hasWarnedLow = true;
  if (isCritical) {
   batNotifyState.hasWarnedCritical = true;
  }

  var title = isCritical ? 'SZ50 AIR · 严重低电量警告' : 'SZ50 AIR · 设备低电量提醒';
  var body = isCritical
   ? ('设备当前剩余电量仅剩 ' + cap + '%，即将自动关机！请立即接入充电器！')
   : ('设备当前剩余电量仅剩 ' + cap + '%，且未在充电。请及时连接充电器以防关机。');

  // 无论是否 HTTPS，都触发网页蜂鸣音、标签闪烁与顶部横幅
  playLowBatteryBeep();
  blinkTabTitle(cap);
  showBannerAlert(title, body);

  // 若处于安全上下文且开启了权限，推送原生 Windows 操作中心 Toast
  if (isSecureEnv() && 'Notification' in window && Notification.permission === 'granted') {
   try {
    var n = new Notification(title, {
     body: body,
     icon: 'favicon.ico',
     tag: 'sz50-air-battery-alert',
     renotify: true,
     requireInteraction: isCritical
    });
    n.onclick = function() {
     try { window.focus(); } catch (e) {}
     try { n.close(); } catch (e) {}
    };
   } catch (e) {
    console.warn('Windows 通知触发异常:', e);
   }
  }
 }

 // 检测充放电状态变化并更新通知器
 function checkBatteryAlert(cap, status) {
  if (cap === null) return;
  var isCharging = (status === 'Charging');

  if (isCharging || cap > 15) {
   // 只要插上充电器，或电量恢复至 15% 以上，重置低电警告状态
   batNotifyState.hasWarnedLow = false;
   batNotifyState.hasWarnedCritical = false;
   batNotifyState.lastNotifiedCap = null;
   return;
  }

  // 放电或未充电状态，且电量低于等于 10%
  if (cap <= 10 && !isCharging) {
   triggerLowBatteryNotification(cap, status);
  }
 }

 // 对外暴露主动测试方法（可在控制台或点击调用）
 window.testLowBatteryNotification = function(testCap) {
  var c = typeof testCap === 'number' ? testCap : 8;
  batNotifyState.hasWarnedLow = false;
  batNotifyState.hasWarnedCritical = false;
  batNotifyState.lastNotifiedCap = null;
  triggerLowBatteryNotification(c, 'Discharging');
  if (!isSecureEnv()) {
   showHttpHelpModal();
  } else if ('Notification' in window && Notification.permission !== 'granted') {
   requestBatteryNotificationPermission(true);
  }
 };
 window.airRequestBatteryNotificationPermission = function() {
  requestBatteryNotificationPermission(true);
 };

 window.airRenderSystem=function(data){
  const s=data||{};
  const cap=numeric(s.POWER_SUPPLY_CAPACITY)?Math.min(100,Math.max(0,Number(s.POWER_SUPPLY_CAPACITY))):null;
  const status=String(s.POWER_SUPPLY_STATUS||'').trim();
  checkBatteryAlert(cap, status);
  set('batteryLevel',cap!==null?cap+'%':'--');
  const batLevelEl = document.getElementById('batteryLevel');
  const batCard = batLevelEl ? batLevelEl.closest('.stat-card') : null;
  if (batCard && !batCard.__hasNotifyBind) {
   batCard.__hasNotifyBind = true;
   batCard.style.cursor = 'pointer';
   batCard.setAttribute('title', '点击管理 Windows 低电量通知提醒');
   batCard.addEventListener('click', function() {
    requestBatteryNotificationPermission(true);
   });
  }
  set('chargeStatus',label(s.POWER_SUPPLY_STATUS));
  const visual=document.getElementById('battery-visual'),core=document.getElementById('battery-core');
  if(visual&&core){
   if(!visual.__hasNotifyBind){
    visual.__hasNotifyBind=true;
    visual.style.cursor='pointer';
    visual.addEventListener('click',function(){
     requestBatteryNotificationPermission(true);
    });
   }
   if(cap!==null){
    core.style.width=Math.max(6,cap)+'%';
    visual.classList.remove('is-charging','is-discharging','is-full','is-low');
    if(status==='Charging')visual.classList.add('is-charging');
    else if(status==='Discharging')visual.classList.add('is-discharging');
    else if(status==='Full')visual.classList.add('is-full');
    if(cap<=20)visual.classList.add('is-low');
    visual.setAttribute('title',`电量: ${cap}% · ${label(status)} (点击开启/管理 Windows 低电量通知)`);
   }else{
    core.style.width='0%';
    visual.className='battery-visual';
   }
  }
  set('battery-temp',number(s.POWER_SUPPLY_TEMP,10,' °C',1));
  set('battery-health',label(s.POWER_SUPPLY_HEALTH));
  set('battery-voltage',number(s.POWER_SUPPLY_VOLTAGE_NOW,1000000,' V',3));
  set('currentNow',number(s.POWER_SUPPLY_CURRENT_NOW,1000,' mA'));
  set('battery-presence',binary(s.POWER_SUPPLY_PRESENT,'已检测','未检测')+' / '+binary(s.POWER_SUPPLY_ONLINE,'在线','离线'));
  const temps=Array.isArray(s.CPU_TEMP)?s.CPU_TEMP:[];
  set('temperature',number(temps[0],1000,' °C',1));

   // --- 充放电剩余时间预估 ---
   const estimateBanner=document.getElementById('battery-estimate-banner');
   const estimateIcon=document.getElementById('battery-estimate-icon');
   const estimateLabel=document.getElementById('battery-estimate-label');
   const estimateVal=document.getElementById('battery-estimate-val');
   if(estimateBanner&&estimateLabel&&estimateVal){
    estimateBanner.classList.remove('is-charging','is-discharging','is-full');
    if(status==='Charging'){
     estimateBanner.classList.add('is-charging');
     if(estimateIcon)estimateIcon.innerHTML='<svg class="ui-ico"><use href="#i-bolt"/></svg>';
     estimateLabel.textContent='预计充满剩余时间';
     const tFull=s.POWER_SUPPLY_TIME_TO_FULL_NOW;
     if(numeric(tFull)&&Number(tFull)>0){
      estimateVal.textContent=formatDuration(Number(tFull));
     }else{
      // 备用计算：(满充容量 - 当前电荷量) / 充电电流
      const chFull=Number(s.POWER_SUPPLY_CHARGE_FULL||s.POWER_SUPPLY_CHARGE_FULL_DESIGN);
      const chCur=Number(s.POWER_SUPPLY_CHARGE_COUNTER);
      const iNow=Math.abs(Number(s.POWER_SUPPLY_CURRENT_AVG||s.POWER_SUPPLY_CURRENT_NOW));
      if(chFull>0&&chCur>=0&&iNow>50000){
       const sec=Math.max(60,((chFull-chCur)/iNow)*3600);
       estimateVal.textContent=formatDuration(sec);
      }else{
       estimateVal.textContent='正在估算…';
      }
     }
    }else if(status==='Full'){
     estimateBanner.classList.add('is-full');
     if(estimateIcon)estimateIcon.textContent='✓';
     estimateLabel.textContent='电池供电状态';
     estimateVal.textContent='已充满 · 预计可用续航 约 7.5 小时';
    }else{
     // 未充电、放电中或外接供电但未充电状态，统一给出电池可用续航估算
     estimateBanner.classList.add('is-discharging');
     if(estimateIcon)estimateIcon.innerHTML='<svg class="ui-ico"><use href="#i-battery"/></svg>';
     const isDisch = (status==='Discharging'||s.POWER_SUPPLY_ONLINE===0||s.POWER_SUPPLY_ONLINE==='0');
     estimateLabel.textContent=isDisch?'预计电池可用续航':'预计电池续航 (未充电)';
     const chCur=Number(s.POWER_SUPPLY_CHARGE_COUNTER);
     const iNow=Math.abs(Number(s.POWER_SUPPLY_CURRENT_AVG||s.POWER_SUPPLY_CURRENT_NOW));
     if(chCur>0&&iNow>50000){
      const sec=((chCur)/iNow)*3600;
      estimateVal.textContent=formatDuration(sec);
     }else if(cap!==null&&cap>0){
      // 粗略估算：SZ50 AIR 典型满电可用时长约 7.5 小时
      const totalSec=7.5*3600;
      const sec=(cap/100)*totalSec;
      estimateVal.textContent=formatDuration(sec);
     }else{
      estimateVal.textContent='正在估算…';
     }
    }
   }

  // --- 旁边新建卡片：渲染详细参数 ---
  const details=document.getElementById('battery-details');
  if(details){
   details.replaceChildren();
   const ttf=numeric(s.POWER_SUPPLY_TIME_TO_FULL_NOW)&&Number(s.POWER_SUPPLY_TIME_TO_FULL_NOW)>0?
    formatDuration(Number(s.POWER_SUPPLY_TIME_TO_FULL_NOW)):'--';
   for(const [title,key,divisor,unit,digits] of [
    ['平均电压','VOLTAGE_AVG',1000000,' V',3],
    ['平均电流','CURRENT_AVG',1000,' mA',0],
    ['当前电荷量','CHARGE_COUNTER',1000,' mAh',0],
    ['满充容量','CHARGE_FULL',1000,' mAh',0],
    ['设计容量','CHARGE_FULL_DESIGN',1000,' mAh',0],
    ['循环次数','CYCLE_COUNT',1,' 次',0],
    ['恒定充电电流','CONSTANT_CHARGE_CURRENT',1000,' mA',0],
    ['输入电流限制','INPUT_CURRENT_LIMIT',1000,' mA',0],
    ['充电控制限制','CHARGE_CONTROL_LIMIT',1000,' mA',0],
    ['最大电流','CURRENT_MAX',1000,' mA',0],
    ['最大电压','VOLTAGE_MAX',1000000,' V',3],
    ['设计最大电压','VOLTAGE_MAX_DESIGN',1000000,' V',3]
   ])row(details,title,number(s['POWER_SUPPLY_'+key],divisor,unit,digits));
   row(details,'预计充满剩余时间',ttf);
   row(details,'容量等级',label(s.POWER_SUPPLY_CAPACITY_LEVEL));
   row(details,'电池类型',label(s.POWER_SUPPLY_TECHNOLOGY));
  }
 };
 window.airSystemFailed=function(){window.airRenderSystem({});};
})();
