/* Let the main page own spacing and scrolling while retaining page isolation. */
(function(){
 window.addEventListener('message',function(event){
  const data=event.data;
  if(!data||data.type!=='air-page-height'||!Number.isFinite(data.height)||data.height<0||data.height>30000)return;
  for(const frame of document.querySelectorAll('iframe')){
   if(frame.contentWindow===event.source){
    frame.dataset.autoHeight='true';
    frame.style.setProperty('height',Math.max(50,data.height)+'px','important');
    frame.style.setProperty('overflow','hidden','important');
    frame.setAttribute('scrolling','no');
    break;
   }
  }
 });
 if(window.self===window.top)return;
 function start(){
  const style=document.createElement('style');
  style.textContent='html{overflow-y:visible!important;overflow-x:hidden!important}html,body.air-inner{margin:0!important;padding:0!important;min-height:0!important;height:auto!important;background:transparent!important;overflow-y:visible!important;overflow-x:hidden!important}body.air-inner.air-speedtest-body{background:transparent!important;padding:12px!important;overflow:hidden!important}html:has(body.air-speedtest-body){overflow:hidden!important}body.air-inner{display:flow-root!important}body.air-inner .container,body.air-inner .devices-shell,body.air-inner .monitor-shell,body.air-inner .proxy-shell,body.air-inner .air-system-shell,body.air-inner .charge-shell,body.air-inner .liuliang-shell,body.air-inner[data-page="at"] #app{max-width:none!important;width:100%!important;margin:0!important;padding:0!important;box-sizing:border-box!important}.air-page-header,.devices-hero,.proxy-hero{display:none!important}body.air-inner .power-buttons{margin-top:0}body.air-inner[data-page="at"] .el-tabs--border-card{border:0;box-shadow:none;background:transparent}body.air-inner[data-page="at"] .el-tabs--border-card>.el-tabs__header{background:transparent}body.air-inner[data-page="at"] .demo-tabs>.el-tabs__content{padding:20px 0}';
  document.head.appendChild(style);
  let target;try{target=new URL(document.referrer).origin;}catch(e){}
  if(!target)target='*';
  let pending=false,last=0;
  function report(){pending=false;let height=Math.ceil(document.body.getBoundingClientRect().height)+2;const dialog=document.querySelector('.confirmation');if(dialog&&getComputedStyle(dialog).display!=='none')height=Math.max(height,640);if(height!==last){last=height;parent.postMessage({type:'air-page-height',height},target);}}
  const queue=()=>{if(!pending){pending=true;requestAnimationFrame(report);}};
  new ResizeObserver(queue).observe(document.body);
  new MutationObserver(queue).observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['class','style','open']});
  window.addEventListener('resize',queue);window.addEventListener('load',queue);queue();
 }
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
