
import subprocess, json
ADB = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'
c = json.loads(subprocess.run([ADB,'shell','cat /home/root/admin-auth/credentials.json'],capture_output=True,text=True).stdout)
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width':2560,'height':1300}); pg = ctx.new_page()
    pg.goto('http://192.168.0.1/', wait_until='load', timeout=45000)
    if '/air-login' in pg.url:
        pg.fill('#username', c['username']); pg.fill('#password', c['password'])
        pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=30000)
    pg.wait_for_timeout(2500)
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"tfcweb\"]');a&&a.click()}")
    pg.wait_for_timeout(4500)
    print(json.dumps(pg.evaluate("""() => {
      const sec = document.getElementById('tfcweb-section');
      const cs = getComputedStyle(sec);
      // 找出所有命中该 section 且提到 transform/animation 的规则
      const hits = [];
      for (const ss of document.styleSheets) {
        let rules; try { rules = ss.cssRules } catch (e) { continue; }
        const file = (ss.href || 'inline').split('/').pop();
        const walk = (list) => { for (const r of list) {
          if (r.cssRules) { walk(r.cssRules); continue; }
          if (!r.selectorText) continue;
          let hit = false; try { hit = sec.matches(r.selectorText); } catch (e) { continue; }
          if (!hit) continue;
          const css = r.style.cssText || '';
          if (css.includes('transform') || css.includes('animation')) hits.push(file + ' | ' + r.selectorText.slice(0,56) + ' | ' + css.slice(0,130));
        }};
        walk(rules);
      }
      // 关键帧内容
      let kf = null;
      for (const ss of document.styleSheets) {
        let rules; try { rules = ss.cssRules } catch (e) { continue; }
        for (const r of rules) {
          if (r.type === 7 && r.name === 'airSectionEnter') { kf = r.cssText.slice(0, 200); }
          if (r.cssRules) for (const r2 of r.cssRules) { if (r2.type === 7 && r2.name === 'airSectionEnter') kf = r2.cssText.slice(0, 200); }
        }
      }
      return {className: sec.className, hidden: sec.hasAttribute('hidden'),
              transform: cs.transform, animationName: cs.animationName, animationFill: cs.animationFillMode,
              animationPlayState: cs.animationPlayState, willChange: cs.willChange,
              命中规则: hits, 关键帧: kf};
    }"""), ensure_ascii=False, indent=2))
    b.close()
