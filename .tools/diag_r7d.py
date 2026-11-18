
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
      const card = document.querySelector('#devices-section .limits-panel').closest('.device-card');
      const cr = card.getBoundingClientRect(), cs = getComputedStyle(card);
      return {
        card: {pad: cs.padding, h: Math.round(cr.height), top: Math.round(cr.top)},
        子元素: [...card.children].map(e => { const r = e.getBoundingClientRect(); const c = getComputedStyle(e);
          return {cls: String(e.className).slice(0,34), top相对card: Math.round(r.top - cr.top),
                  h: Math.round(r.height), mt: c.marginTop, mb: c.marginBottom,
                  txt: (e.textContent||'').trim().slice(0,20)}; })
      };
    }"""), ensure_ascii=False, indent=2))
    b.close()
