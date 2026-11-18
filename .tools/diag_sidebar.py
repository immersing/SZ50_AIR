
import subprocess, json
ADB = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'
c = json.loads(subprocess.run([ADB,'shell','cat /home/root/admin-auth/credentials.json'],capture_output=True,text=True).stdout)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.goto('http://192.168.0.1/', wait_until='load', timeout=45000)
    if '/air-login' in pg.url:
        pg.fill('#username', c['username']); pg.fill('#password', c['password'])
        pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=30000)
    pg.wait_for_timeout(3000)
    print(json.dumps(pg.evaluate("""() => {
      const sb = document.getElementById('sidebar');
      const cs = getComputedStyle(sb);
      const hits = [];
      for (const ss of document.styleSheets) {
        let rules; try { rules = ss.cssRules } catch (e) { continue; }
        const file = (ss.href || 'inline').split('/').pop();
        const walk = (list, inMedia) => { for (const r of list) {
          if (r.cssRules) { walk(r.cssRules, (r.conditionText || r.media && r.media.mediaText || '')); continue; }
          if (!r.selectorText) continue;
          let hit = false; try { hit = sb.matches(r.selectorText); } catch (e) { continue; }
          if (!hit) continue;
          const css = r.style.cssText || '';
          if (/transform|animation|translate/.test(css) || r.selectorText.includes('#sidebar') || r.selectorText === '.sidebar')
            hits.push(file + (inMedia ? ' @media ' + String(inMedia).slice(0,22) : '') + ' | ' + r.selectorText.slice(0,44) + ' | ' + css.slice(0,120));
        }};
        walk(rules, '');
      }
      return {transform: cs.transform, animationName: cs.animationName, animationFill: cs.animationFillMode,
              translate: cs.translate, willChange: cs.willChange, 命中规则: hits};
    }"""), ensure_ascii=False, indent=2))
    b.close()
