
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
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"devices\"]');a&&a.click()}")
    pg.wait_for_timeout(5000)
    print(json.dumps(pg.evaluate("""() => {
      const p = document.querySelector('#devices-section .limits-panel');
      if (!p) return 'none';
      const pr = p.getBoundingClientRect();
      const parent = p.parentElement, par = parent.getBoundingClientRect();
      // panel 内最后一个可见子元素
      const inner = [...p.querySelectorAll('*')].filter(e => e.getBoundingClientRect().height > 4);
      const last = inner[inner.length - 1];
      const lr = last ? last.getBoundingClientRect() : null;
      // panel 之后的兄弟元素
      const nb = p.nextElementSibling;
      const nbr = nb ? nb.getBoundingClientRect() : null;
      const form = p.querySelector('form');
      const fr = form ? form.getBoundingClientRect() : null;
      const labels = [...p.querySelectorAll('label')].map(l => { const r = l.getBoundingClientRect();
        return {h: Math.round(r.height), w: Math.round(r.width), top: Math.round(r.top - pr.top)}; });
      return {
        panel: {top: Math.round(pr.top), h: Math.round(pr.height), pad: getComputedStyle(p).padding,
                margin: getComputedStyle(p).margin},
        父: {cls: String(parent.className).slice(0,40), h: Math.round(par.height),
             display: getComputedStyle(parent).display, gap: getComputedStyle(parent).gap},
        panel内最后元素: last ? {cls: String(last.className).slice(0,30), bottom相对panel: Math.round(lr.bottom - pr.top)} : null,
        form: fr ? {h: Math.round(fr.height), mb: getComputedStyle(form).marginBottom, pb: getComputedStyle(form).paddingBottom} : null,
        label尺寸: labels,
        panel底部到父容器底: Math.round(par.bottom - pr.bottom),
        下一个兄弟: nb ? {cls: String(nb.className).slice(0,30), 距panel: Math.round(nbr.top - pr.bottom)} : '无'
      };
    }"""), ensure_ascii=False, indent=2))
    b.close()
