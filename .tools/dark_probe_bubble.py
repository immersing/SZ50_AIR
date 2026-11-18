# -*- coding: utf-8 -*-
"""在「信道雷达与频域图谱」卡片里找「气泡」状元素：圆形/胶囊/带光晕的装饰。
含 ::before/::after 伪元素与 SVG 子元素。只读。"""
import subprocess, json
from playwright.sync_api import sync_playwright

ADB = r'原始工具\SZ50_AIR一键破解\adb.exe'
PORT = 18906
subprocess.run([ADB, 'forward', f'tcp:{PORT}', 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']

JS = r"""
() => {
  const desc = el => { let s=el.tagName.toLowerCase(); if(el.id) s+='#'+el.id;
    const cl=(typeof el.className==='string')?el.className.trim().split(/\s+/).filter(Boolean):[];
    if(cl.length) s+='.'+cl.slice(0,2).join('.'); return s; };
  const out = {bubble: [], svg: [], pseudo: []};
  const card = document.querySelector('.setting-group.wifi-radar-card');
  if (!card) return {err: 'card not found'};

  const judge = (el, label, r) => {
    const cs = getComputedStyle(el, label && label.startsWith('::') ? label : null);
    if (!cs) return null;
    const rad = cs.borderRadius || '';
    const isRound = /50%/.test(rad) || (parseFloat(rad) >= 40 && parseFloat(rad) >= (r.width/2 - 2));
    const shadow = cs.boxShadow || 'none';
    const hasGlow = shadow !== 'none' && /rgba?\([^)]*0?\.\d+\)/.test(shadow);
    const bi = (cs.backgroundImage || 'none');
    const tiny = r.width <= 320 && r.height <= 320 && r.width >= 4 && r.height >= 4;
    if (!tiny) return null;
    const chromatic = (() => { const m = /rgba?\((\d+), ?(\d+), ?(\d+)/.exec(cs.backgroundColor||''); if(!m) return false;
      return Math.max(+m[1],+m[2],+m[3]) - Math.min(+m[1],+m[2],+m[3]) > 26; })();
    const grad = bi !== 'none' && /gradient/.test(bi);
    if (!(isRound || hasGlow || chromatic || grad)) return null;
    return {label: desc(el) + (label || ''),
      pos: `${Math.round(r.left)},${Math.round(r.top)} ${Math.round(r.width)}x${Math.round(r.height)}`,
      radius: rad.slice(0, 14), bg: (cs.backgroundColor||'').slice(0,24), bi: bi.slice(0, 40),
      shadow: shadow.slice(0, 52), border: (cs.border||'').slice(0,26),
      isRound, hasGlow, chromatic, grad, text: (el.textContent||'').trim().slice(0,16)};
  };

  card.querySelectorAll('*').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.width < 4 || r.height < 4 || r.top < 0) return;
    const a = judge(el, '', r); if (a) out.bubble.push(a);
    for (const ps of ['::before', '::after']) {
      const cs = getComputedStyle(el, ps);
      if (cs && cs.content && cs.content !== 'none' && cs.content !== 'normal') {
        const b = judge(el, ps, r); if (b) out.pseudo.push(b);
      }
    }
    if (el.tagName === 'circle' || el.tagName === 'ellipse') {
      const b = el.getBoundingClientRect();
      out.svg.push({tag: el.tagName.toLowerCase(), r: el.getAttribute('r'), fill: el.getAttribute('fill'),
        pos: `${Math.round(b.left)},${Math.round(b.top)} ${Math.round(b.width)}x${Math.round(b.height)}`});
    }
  });
  return out;
}
"""
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1600, 'height': 1000})
    ctx.add_init_script("localStorage.setItem('air-theme','dark');")
    pg = ctx.new_page()
    pg.goto(f'http://127.0.0.1:{PORT}/', wait_until='load', timeout=40000)
    if '/air-login' in pg.url:
        pg.fill('#username', U); pg.fill('#password', P); pg.click('.login-submit')
        pg.wait_for_load_state('load', timeout=40000)
    pg.wait_for_timeout(2500)
    pg.evaluate("""()=>{const a=document.querySelector('.nav-menu a[data-section="usbmodeweb"]'); if(a) a.click();}""")
    pg.wait_for_timeout(3000)
    r = pg.evaluate(JS)
    if r.get('err'):
        print('ERR', r['err'])
    print(f"候选元素 {len(r['bubble'])} 个 / 伪元素 {len(r['pseudo'])} 个 / SVG 圆 {len(r['svg'])} 个")
    print('\n=== 圆形/胶囊/带光晕/彩色 的元素 ===')
    for it in sorted(r['bubble'], key=lambda x: -(x['isRound']*2 + x['chromatic'] + x['hasGlow'])):
        flag = ''.join(k[0].upper() for k in ('isRound','hasGlow','chromatic','grad') if it[k])
        print(f"  [{flag:<4}] {it['label'][:34]:<34} {it['pos']:<24} r={it['radius']:<10} bg={it['bg']:<20} bi={it['bi'][:26]} sh={it['shadow'][:38]}")
    print('\n=== 伪元素 ===')
    for it in r['pseudo'][:14]:
        flag = ''.join(k[0].upper() for k in ('isRound','hasGlow','chromatic','grad') if it[k])
        print(f"  [{flag:<4}] {it['label'][:38]:<38} {it['pos']:<24} r={it['radius']:<10} bg={it['bg']:<20} bi={it['bi'][:28]}")
    print('\n=== SVG circle/ellipse ===')
    for it in r['svg'][:14]:
        print(f"  {it['tag']} r={it['r']} fill={it['fill']} @{it['pos']}")
    b.close()
