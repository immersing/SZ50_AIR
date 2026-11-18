# -*- coding: utf-8 -*-
"""深色模式审计：逐页扫描元素，算「文字色 vs 有效背景」对比度，并找过亮/过暗的块。
用法: py -3.13 .tools/dark_audit.py [section ...]   不带参数=全部分页
只读，不改变设备状态。"""
import subprocess, json, os, sys
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18890
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

SECTIONS = [('dashboard', '网络概览'), ('monitor', '状态监测'), ('clashweb', '网络与SIM'),
            ('usbmodeweb', 'WiFi设置'), ('devices', '连接设备'), ('tfcweb', '流量管理'),
            ('proxyweb', '代理设置'), ('chargeweb', '电池设置'), ('atweb', 'AT控制台'),
            ('atcommand', '快捷调试'), ('clashui', '系统设置')]

SCAN_JS = r"""
() => {
  const toRGB = s => { const m = /rgba?\(([^)]+)\)/.exec(s||''); if(!m) return null;
    const p = m[1].split(',').map(Number); return {r:p[0],g:p[1],b:p[2],a:(p[3]===undefined?1:p[3])}; };
  const rel = c => { const f = v => { v/=255; return v<=0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055,2.4); };
    return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b); };
  const blend = (fg,bg) => ({r: fg.r*fg.a+bg.r*(1-fg.a), g: fg.g*fg.a+bg.g*(1-fg.a), b: fg.b*fg.a+bg.b*(1-fg.a), a:1});
  const contrast = (a,b) => { const l1=rel(a), l2=rel(b); const hi=Math.max(l1,l2), lo=Math.min(l1,l2);
    return (hi+0.05)/(lo+0.05); };
  const desc = el => {
    let s = el.tagName.toLowerCase();
    if (el.id) s += '#' + el.id;
    const cl = (el.className && typeof el.className === 'string') ? el.className.trim().split(/\s+/).filter(Boolean) : [];
    if (cl.length) s += '.' + cl.slice(0,3).join('.');
    return s;
  };
  // 从视口根开始逐层合成背景色；返回 {bg, grad}
  function effBg(el) {
    const chain = [];
    for (let n = el; n && n !== document.documentElement.parentNode; n = n.parentElement) chain.push(n);
    chain.reverse();
    let cur = {r:255,g:255,b:255,a:1};
    let grad = false;
    for (const n of chain) {
      const cs = getComputedStyle(n);
      const bi = cs.backgroundImage;
      let applied = false;
      if (bi && bi !== 'none' && /gradient/.test(bi)) {
        grad = true;
        // 渐变画在 background-color 之上：取渐变里各颜色的加权平均当有效底色
        const cols = (bi.match(/rgba?\([^)]+\)/g) || []).map(toRGB).filter(c => c && c.a > 0.02);
        if (cols.length) {
          let r = 0, g = 0, b = 0, wa = 0;
          for (const c of cols) { r += c.r * c.a; g += c.g * c.a; b += c.b * c.a; wa += c.a; }
          cur = blend({r: r/wa, g: g/wa, b: b/wa, a: wa/cols.length}, cur);
          applied = true;
        }
      }
      if (!applied) {
        const c = toRGB(cs.backgroundColor);
        if (c && c.a > 0.02) cur = blend(c, cur);
      }
    }
    return {bg: cur, grad};
  }
  const low = [], bright = [], darkbg = [];
  const seen = new Set(), seenB = new Set();
  // 命中规则：找出到底哪几条 CSS 规则在管这个元素的颜色
  function rules(el) {
    const out = [];
    for (const sheet of document.styleSheets) {
      let rs; try { rs = sheet.cssRules; } catch (e) { continue; }
      for (const r of rs) {
        if (!r.selectorText || !r.style) continue;
        let ok = false; try { ok = el.matches(r.selectorText); } catch (e) { continue; }
        if (!ok) continue;
        const p = [];
        if (r.style.color) p.push('color:' + r.style.color);
        if (r.style.backgroundColor) p.push('bg:' + r.style.backgroundColor);
        if (r.style.backgroundImage && r.style.backgroundImage !== 'none') p.push('bgimg:' + r.style.backgroundImage.slice(0, 46));
        if (p.length) out.push(r.selectorText.replace(/\s+/g, ' ').slice(0, 68) + ' => ' + p.join(';'));
      }
    }
    return out.slice(-4);
  }
  document.querySelectorAll('body *').forEach(el => {
    if (['SCRIPT','STYLE','LINK','META','CANVAS','SVG','PATH','USE','SYMBOL','IFRAME','BR'].includes(el.tagName)) return;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) < 0.15) return;
    const {bg, grad} = effBg(el);
    const area = Math.round(r.width * r.height);
    // 1) 直接文本节点 -> 对比度
    let txt = '';
    for (const n of el.childNodes) if (n.nodeType === 3) txt += n.nodeValue;
    txt = txt.trim();
    if (txt.length) {
      const fg = toRGB(cs.color);
      if (fg && fg.a > 0.1) {
        const fgB = fg.a < 1 ? blend(fg, bg) : fg;
        const ct = contrast(fgB, bg);
        const key = desc(el) + '|' + cs.color + '|' + Math.round(rel(bg)*100);
        if (ct < 4.0 && !seen.has(key)) { seen.add(key);
          const item = {sel: desc(el), text: txt.slice(0,26), color: cs.color, bgcolor: 'rgb('+Math.round(bg.r)+','+Math.round(bg.g)+','+Math.round(bg.b)+')',
                     bgL: +rel(bg).toFixed(3), contrast: +ct.toFixed(2), font: +parseFloat(cs.fontSize).toFixed(1), grad,
                     area, parent: el.parentElement ? desc(el.parentElement) : '', rules: low.length < 40 ? rules(el) : []};
          low.push(item);
        }
      }
    }
    // 2) 浅底/亮块（含小徽标）：有效背景偏亮 = 没被暗色主题覆盖
    if (area > 600) {
      const bL = rel(bg);
      const bkey = desc(el) + '|' + Math.round(bL*100);
      if (bL > 0.45 && !seenB.has(bkey)) { seenB.add(bkey);
        const own = toRGB(cs.backgroundColor);
        bright.push({sel: desc(el), bg: cs.backgroundColor + (grad ? ' +grad' : ''),
                     effbg: 'rgb('+Math.round(bg.r)+','+Math.round(bg.g)+','+Math.round(bg.b)+')',
                     bgL: +bL.toFixed(3), area, text: txt.slice(0,18),
                     parent: el.parentElement ? desc(el.parentElement) : '',
                     rules: bright.length < 40 ? rules(el) : []});
      } else if (bL < 0.006 && area > 8000) {
        const dkey = desc(el) + '|dead'; if (!seenB.has(dkey)) { seenB.add(dkey);
          darkbg.push({sel: desc(el), bg: cs.backgroundColor, bgL: +bL.toFixed(4), area}); }
      }
    }
  });
  return {low, bright, darkbg};
}
"""

targets = SECTIONS
_args = [a for a in sys.argv[1:] if not a.startswith('--')]
if _args:
    want = set(_args)
    targets = [s for s in SECTIONS if s[0] in want]
THEME = 'light' if '--light' in sys.argv else 'dark'

result = {}
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1920, 'height': 1080})
    ctx.add_init_script(f"localStorage.setItem('air-theme','{THEME}');")
    pg = ctx.new_page()
    pg.goto(f'http://127.0.0.1:{PORT}/', wait_until='load', timeout=40000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P); pg.click('.login-submit')
        pg.wait_for_load_state('load', timeout=40000)
    pg.wait_for_timeout(2500)
    th = pg.evaluate("document.documentElement.getAttribute('data-theme')")
    print('theme =', th)
    for sec, name in targets:
        pg.evaluate("""(s)=>{const a=document.querySelector('.nav-menu a[data-section="'+s+'"]'); if(a) a.click();}""", sec)
        pg.wait_for_timeout(2200)
        # 分页签的页面（AT 控制台）要逐个切过去累积扫描，否则只扫到第一个面板
        tabs = pg.evaluate("""(s)=>{const sec=document.getElementById(s+'-section');
            return sec ? Array.from(sec.querySelectorAll('.air-atc-tab')).map(b=>b.dataset.atcTab) : [];}""", sec)
        r = None
        for st in (tabs if tabs else [None]):
            if st:
                pg.evaluate("""(t)=>{const b=document.querySelector('.air-atc-tab[data-atc-tab="'+t+'"]'); if(b) b.click();}""", st)
                pg.wait_for_timeout(1200)
            try:
                rr = pg.evaluate(SCAN_JS)
            except Exception as e:
                print(f'--- {name} ({sec})/{st} 扫描失败: {e}'); continue
            if r is None:
                r = rr
            else:
                for _k in ('low', 'bright', 'darkbg'):
                    r[_k].extend(rr[_k])
        if r is None:
            continue
        result[sec] = r
        lw = sorted(r['low'], key=lambda x: x['contrast'])
        agg, aggmap = [], {}
        for it in lw:
            k = it['sel']
            if k in aggmap:
                aggmap[k]['n'] = aggmap[k].get('n', 1) + 1
                continue
            aggmap[k] = it; it['n'] = 1; agg.append(it)
        print(f"\n================ {name} ({sec}) : 文字低对比度 {len(r['low'])} ({len(agg)} 类) / 浅底亮块 {len(r['bright'])} ================")
        for it in agg[:18]:
            print(f"  [{it['contrast']:>5}] {it['sel'][:50]:<50} 字{it['color']:<22} 底{it['bgcolor']:<17} L={it['bgL']:<5} {it['font']}px x{it['n']} :: {it['text']}")
            for rl in it.get('rules', [])[:3]:
                print(f"          rule> {rl}")
        bs = sorted(r['bright'], key=lambda x: -x['bgL'])
        bseen = set()
        for it in bs[:16]:
            if it['sel'] in bseen: continue
            bseen.add(it['sel'])
            print(f"  [BRIGHT {it['bgL']:>5} area={it['area']:>7}] {it['sel'][:52]:<52} {it['bg'][:60]}")
            for rl in it.get('rules', [])[:2]:
                print(f"          rule> {rl}")
        for it in r['darkbg'][:6]:
            print(f"  [DEADBLACK {it['bgL']}] {it['sel'][:60]} {it['bg']}")
    b.close()

with open('.tools/dark_audit.json', 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=1)
print('\n-> .tools/dark_audit.json')
