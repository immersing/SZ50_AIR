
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
    for sec, name in [('clashweb','网络与SIM'), ('usbmodeweb','WiFi设置'), ('tfcweb','流量管理'), ('chargeweb','电池设置'), ('clashui','系统设置')]:
        pg.evaluate("(s)=>{const a=document.querySelector('a[data-section=\"'+s+'\"]');if(a)a.click()}", sec)
        pg.wait_for_timeout(4000)
        print('===== %s =====' % name)
        print(json.dumps(pg.evaluate("""(s) => {
          const out = [];
          const roots = document.querySelectorAll('#' + s + '-section .toggle-switch, #' + s + '-section .switch, #' + s + '-section input[type=checkbox] + span, #' + s + '-section label');
          roots.forEach(el => {
            const r = el.getBoundingClientRect();
            if (r.width < 20 || r.height < 8) return;
            const c = getComputedStyle(el);
            const cls = String(el.className) || el.tagName;
            if (!/slide|switch|toggle|slider/i.test(cls)) return;
            out.push({cls: cls.slice(0, 26), w: Math.round(r.width), h: Math.round(r.height),
                      bg: c.backgroundColor, op: c.opacity, sh: c.boxShadow.slice(0, 34),
                      bd: c.borderTopColor});
          });
          // 去重
          const seen = {}; const u = [];
          out.forEach(x => { const k = JSON.stringify(x); if (!seen[k]) { seen[k] = 1; u.push(x); } });
          return u.slice(0, 8);
        }""", sec), ensure_ascii=False, indent=2))
    b.close()
