
import subprocess, json
ADB = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'
subprocess.run([ADB,'forward','tcp:18899','tcp:18080'],capture_output=True)
c = json.loads(subprocess.run([ADB,'shell','cat /home/root/admin-auth/credentials.json'],capture_output=True,text=True).stdout)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width':2560,'height':1300}); pg = ctx.new_page()
    pg.goto('http://127.0.0.1:18899/', wait_until='load', timeout=45000)
    if '/air-login' in pg.url:
        pg.fill('#username', c['username']); pg.fill('#password', c['password'])
        pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=30000)
    pg.wait_for_timeout(2500)
    print(json.dumps(pg.evaluate("""() => {
      const out = {};
      const btn = document.querySelector('#dashboard-section .connection-actions .btn.primary');
      const cs = getComputedStyle(btn);
      ['width','display','boxSizing','minWidth','maxWidth','overflow','lineHeight','fontSize',
       'height','padding','gap','flex','whiteSpace','letterSpacing','textOverflow'].forEach(k => out[k] = cs[k]);
      const parent = btn.parentElement, pcs = getComputedStyle(parent);
      out['--父容器'] = {w: Math.round(parent.getBoundingClientRect().width), display: pcs.display, gap: pcs.gap,
                        flexWrap: pcs.flexWrap, overflow: pcs.overflow};
      const wrap = btn.closest('.connection-banner');
      out['--横幅'] = {w: Math.round(wrap.getBoundingClientRect().width), display: getComputedStyle(wrap).display,
                      overflow: getComputedStyle(wrap).overflow};
      // 按钮内部：图标 + 文字 各自宽度
      out['--内部'] = [...btn.childNodes].map(n => n.nodeType === 1
        ? n.tagName + '(' + Math.round(n.getBoundingClientRect().width) + 'x' + Math.round(n.getBoundingClientRect().height) + ')'
        : JSON.stringify((n.textContent||'').slice(0,12)));
      return out;
    }"""), ensure_ascii=False, indent=2))
    b.close()
