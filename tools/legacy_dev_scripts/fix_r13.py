
# -*- coding: utf-8 -*-
def load(p):
    raw = open(p,'rb').read(); return raw.decode('utf-8'), (b'\r\n' in raw)
def save(p,t,crlf):
    open(p,'wb').write((t.replace('\n','\r\n') if crlf else t).encode('utf-8'))

p = 'ui/air-ui.js'
t, crlf = load(p)
add = (
"\n/* 消息提示框（toast）统一挂到 body 直接子级。\n"
"   各页的 toast 原本在自己的 <section> 里，而 section 上挂着切页动画 airSectionEnter\n"
"   （animation-fill-mode:both），结束时浏览器仍按单位矩阵保留 transform ——\n"
"   只要祖先有任何 transform，里面的 position:fixed 就相对该祖先定位而不是视口，\n"
"   表现就是「提示框不居中」（实测 left 算成 670px 而不是视口的 50%=1280px）。\n"
"   关键帧改成 transform:none 也不够（仍被算作有 transform），只能把元素搬出那个祖先。 */\n"
";(function(){\n"
"  function airHoistToasts(){\n"
"    var list=document.querySelectorAll('#toast,#wifi-toast,#liu-toast,.air-inner .toast');\n"
"    for(var i=0;i<list.length;i++){\n"
"      var el=list[i];\n"
"      if(el.parentElement&&el.parentElement!==document.body){document.body.appendChild(el);}\n"
"    }\n"
"  }\n"
"  window.airHoistToasts=airHoistToasts;\n"
"  if(document.readyState==='loading'){document.addEventListener('DOMContentLoaded',airHoistToasts);}\n"
"  else{airHoistToasts();}\n"
"  window.addEventListener('load',airHoistToasts);\n"
"  setTimeout(airHoistToasts,600);\n"
"  setTimeout(airHoistToasts,1600);\n"
"  document.addEventListener('click',function(){setTimeout(airHoistToasts,20);},true);\n"
"})();\n")
assert 'airHoistToasts' not in t, '已加过'
save(p, t.rstrip('\n') + add, crlf)
back, _ = load(p)
assert 'window.airHoistToasts=airHoistToasts' in back
print('   ok  air-ui.js 已加 toast 上提逻辑')

t = open('ui/index.html', encoding='utf-8').read()
a, b = 'air-ui.js?v=2.21', 'air-ui.js?v=2.22'
assert t.count(a) == 1
open('ui/index.html','w',encoding='utf-8').write(t.replace(a, b, 1))
print('   ok  air-ui.js 版本 2.21 → 2.22')
