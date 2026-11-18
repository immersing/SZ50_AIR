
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
    res = pg.evaluate("""() => {
      const btn = document.querySelector('#dashboard-section .connection-actions .btn.primary');
      if (!btn) return 'no btn';
      const out = [];
      for (const ss of document.styleSheets) {
        let rules; try { rules = ss.cssRules } catch (e) { continue; }
        for (const r of rules) {
          if (!r.selectorText) continue;
          let hit = false;
          try { hit = btn.matches(r.selectorText); } catch (e) { continue; }
          if (!hit) continue;
          const css = r.style.cssText || '';
          if (/width|flex|padding|white-space|display|min-width/.test(css))
            out.push(((ss.href||'inline').split('/').pop()) + '  |  ' + r.selectorText.slice(0,70) + '  |  ' + css.slice(0,150));
        }
      }
      const r2 = btn.getBoundingClientRect();
      return {w: Math.round(r2.width), sw: btn.scrollWidth, cw: btn.clientWidth,
              pad: getComputedStyle(btn).padding, flex: getComputedStyle(btn).flex,
              ws: getComputedStyle(btn).whiteSpace, rules: out};
    }""")
    print(json.dumps(res, ensure_ascii=False, indent=2)[:2600])
    b.close()
