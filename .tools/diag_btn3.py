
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
      const acts = btn.parentElement;
      const out = {按钮规则: [], 容器规则: []};
      for (const ss of document.styleSheets) {
        let rules; try { rules = ss.cssRules } catch (e) { continue; }
        const file = (ss.href || 'inline').split('/').pop();
        for (const r of rules) {
          if (!r.selectorText) continue;
          const sel = r.selectorText;
          let hitBtn = false, hitAct = false;
          try { hitBtn = btn.matches(sel); } catch (e) {}
          try { hitAct = acts.matches(sel); } catch (e) {}
          if (hitBtn) out.按钮规则.push(file + ' | ' + sel.slice(0, 60) + ' | ' + (r.style.cssText || '').slice(0, 260));
          if (hitAct && /flex|width|gap/.test(r.style.cssText || '')) out.容器规则.push(file + ' | ' + sel.slice(0, 60) + ' | ' + (r.style.cssText || '').slice(0, 200));
        }
      }
      return out;
    }""")
    print('===== 命中按钮的规则（全文） =====')
    for x in res['按钮规则']:
        print('  ' + x)
    print()
    print('===== 命中 .connection-actions 的布局规则 =====')
    for x in res['容器规则']:
        print('  ' + x)
    b.close()
