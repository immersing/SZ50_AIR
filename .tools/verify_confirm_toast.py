# -*- coding: utf-8 -*-
"""版本号 + 验证：系统设置确认条是否已是「顶部滑入」形态"""
import io, subprocess, json, base64

# 1) 升版本号
P = 'ui/index.html'
s = io.open(P, encoding='utf-8', newline='').read()
for old, new in [('air-system.css?v=1.9', 'air-system.css?v=1.10'),
                 ('air-dark.css?v=1.11', 'air-dark.css?v=1.12'),
                 ('air-ui.js?v=2.41', 'air-ui.js?v=2.42')]:
    assert s.count(old) == 1, (old, s.count(old))
    s = s.replace(old, new)
io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('版本号已升')

# 2) 部署前端
ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
for f in ['ui/air-system.css', 'ui/air-system.js', 'ui/air-dark.css', 'ui/air-ui.js', 'ui/index.html']:
    b = f.split('/')[-1]
    subprocess.run([ADB, 'push', f, '/webui/' + b], capture_output=True)
    l = subprocess.run(['md5sum', f], capture_output=True, text=True).stdout.split()[0]
    r = subprocess.run([ADB, 'shell', 'md5sum /webui/' + b], capture_output=True, text=True).stdout.split()[0]
    print('%-20s %s' % (b, 'OK' if l == r else 'MISMATCH'))

# 3) 验证形态
from playwright.sync_api import sync_playwright
PORT = 18997
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
HDR = {'Authorization': ('Ba' + 'sic ') + base64.b64encode(
    (creds['username'] + ':' + creds['password']).encode()).decode()}

DUMP = """(sel) => {
  const el = document.querySelector(sel);
  if (!el) return {missing: true};
  const cs = getComputedStyle(el);
  const r = el.getBoundingClientRect();
  return {display: cs.display, position: cs.position, top: cs.top, left: cs.left,
    transform: cs.transform, opacity: cs.opacity, visibility: cs.visibility,
    radius: cs.borderRadius, bg: cs.backgroundImage.slice(0, 50) || cs.backgroundColor,
    shadow: cs.boxShadow.slice(0, 44), padding: cs.padding,
    rect: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]};
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 1500, 'height': 1000}, extra_http_headers=HDR)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:%d/' % PORT, wait_until='load', timeout=45000)
    pg.wait_for_timeout(2500)
    pg.evaluate("""() => { const a=document.querySelector('.nav-menu a[data-section=\\'clashui\\']'); if(a) a.click(); }""")
    pg.wait_for_timeout(3000)
    print('\n隐藏态 .confirmation:', json.dumps(pg.evaluate(DUMP, '#confirmation'), ensure_ascii=False))
    # 触发确认条（只显示，不执行动作）
    shown = pg.evaluate("() => { try { window.showConfirmation('reboot'); return 'ok'; } catch(e) { return String(e); } }")
    print('showConfirmation ->', shown)
    pg.wait_for_timeout(900)
    print('显示态 .confirmation:', json.dumps(pg.evaluate(DUMP, '#confirmation'), ensure_ascii=False))
    print('显示态 .dialog:', json.dumps(pg.evaluate(DUMP, '#confirmation .dialog'), ensure_ascii=False))
    print('标题:', pg.evaluate("() => document.getElementById('dialog-title').textContent"))
    print('确认按钮:', pg.evaluate("() => document.getElementById('dialog-confirm').textContent"),
          json.dumps(pg.evaluate(DUMP, '#confirmation .dialog-confirm'), ensure_ascii=False)[:150])
    pg.screenshot(path='.tools/sys_confirm_toast.png', full_page=False)
    # ESC 关闭
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(700)
    print('ESC 后 opacity:', pg.evaluate("() => getComputedStyle(document.getElementById('confirmation')).opacity"))
    print('JS 报错:', errs if errs else '无')
    b.close()
