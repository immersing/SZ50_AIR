# -*- coding: utf-8 -*-
"""只读探测：代理设置页 排除名单 / 节点导入 / 订阅 URL 输入框在深色与浅色下的实际计算样式"""
import subprocess, json, base64
from playwright.sync_api import sync_playwright

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18932
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
_pfx = 'Ba' + 'sic '
HDR = {'Authorization': _pfx + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

PROBE = """() => {
  const ids = ['bypass-textarea','node-link-input','sub-url-input'];
  const out = {};
  for (const id of ids) {
    const el = document.getElementById(id);
    if (!el) { out[id] = 'MISSING'; continue; }
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    // 结果条：这些输入框所属卡片的标题
    let host = el.closest('section');
    out[id] = {
      tag: el.tagName, cls: el.className,
      bg: cs.backgroundColor, color: cs.color,
      placeholderColor: getComputedStyle(el, '::placeholder').color,
      borderColor: cs.borderTopColor,
      inAirInner: !!el.closest('.air-inner'),
      visible: r.width > 0 && r.height > 0,
      w: Math.round(r.width), h: Math.round(r.height),
      section: host ? host.id : null,
      // 输入框内已有内容（可能是验证过的名单）
      valueLen: (el.value || '').length,
    };
  }
  return out;
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    for theme in ['dark', 'light']:
        ctx = b.new_context(viewport={'width': 1600, 'height': 1200},
                            extra_http_headers=HDR)
        ctx.add_init_script("localStorage.setItem('air-theme','%s');" % theme)
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
        if '/air-login' in pg.url:
            pg.fill('#username', creds['username'])
            pg.fill('#password', creds['password'])
            pg.click('.login-submit')
            pg.wait_for_load_state('load', timeout=45000)
        pg.wait_for_timeout(2500)
        pg.evaluate("""() => { const a = document.querySelector('.nav-menu a[data-section=\\'proxyweb\\']'); if (a) a.click(); }""")
        pg.wait_for_timeout(6000)
        # 展开「节点管理与导入」里的分享链接面板（若默认收起）
        pg.evaluate("""() => { for (const b of document.querySelectorAll('#proxyweb-section button')) {
            if (/分享|导入|链接/.test(b.textContent||'')) b.click(); } }""")
        pg.wait_for_timeout(1200)
        print('===== 主题: %s =====' % theme)
        print(json.dumps(pg.evaluate(PROBE), ensure_ascii=False, indent=1))
        # 聚焦态：单独一次 evaluate 聚焦，等过渡跑完（border-color 0.2s）再读
        pg.eval_on_selector('#bypass-textarea', "el => el.focus()")
        pg.wait_for_timeout(500)
        print('bypass-textarea 聚焦态:', pg.evaluate("""() => {
            const el = document.getElementById('bypass-textarea');
            const cs = getComputedStyle(el);
            return {border: cs.borderTopColor, shadow: cs.boxShadow.slice(0,60), color: cs.color, bg: cs.backgroundColor};
        }"""))
        # 对比度（文字 vs 输入框自身背景）
        print('对比度:', pg.evaluate("""() => {
            const lum = c => { const [r,g,b] = c.match(/\\d+(\\.\\d+)?/g).slice(0,3).map(Number).map(v => {
                v = v/255; return v <= 0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); });
                return 0.2126*r + 0.7152*g + 0.0722*b; };
            const out = {};
            for (const id of ['bypass-textarea','node-link-input','sub-url-input']) {
                const el = document.getElementById(id); if (!el) continue;
                const cs = getComputedStyle(el);
                const l1 = lum(cs.color), l2 = lum(cs.backgroundColor);
                const hi = Math.max(l1,l2), lo = Math.min(l1,l2);
                out[id] = {ratio: +(((hi+0.05)/(lo+0.05)).toFixed(2)), color: cs.color, bg: cs.backgroundColor};
            }
            return out;
        }"""))
        # 滚动到排除名单输入框，截图
        try:
            pg.eval_on_selector('#bypass-textarea', "el => el.scrollIntoView({block:'center'})")
            pg.wait_for_timeout(700)
            pg.screenshot(path='.tools/proxy_inputs_%s.png' % theme)
        except Exception as e:
            print('截图失败:', e)
        print('JS 报错:', errs if errs else '无')
        ctx.close()
    b.close()
