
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
      const e = document.getElementById('liu-toast');
      if (!e) return 'none';
      e.classList.add('show');
      const chain = [];
      let n = e.parentElement;
      while (n && n.tagName !== 'HTML') {
        const cs = getComputedStyle(n);
        chain.push({tag: n.tagName.toLowerCase() + '.' + String(n.className).split(' ').slice(0,2).join('.'),
                    transform: cs.transform, pos: cs.position, animation: cs.animationName,
                    animationFill: cs.animationFillMode, willChange: cs.willChange, filter: cs.filter,
                    perspective: cs.perspective, contain: cs.contain});
        n = n.parentElement;
      }
      const cs = getComputedStyle(e);
      return {
        自身: {position: cs.position, left: cs.left, top: cs.top, right: cs.right, width: cs.width,
               transform: cs.transform, margin: cs.margin},
        offsetParent: e.offsetParent ? (e.offsetParent.tagName + '.' + String(e.offsetParent.className).slice(0,30)) : null,
        祖先链: chain.slice(0, 8)
      };
    }"""), ensure_ascii=False, indent=2))
    b.close()
