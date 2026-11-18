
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
    pg.wait_for_timeout(2200)

    print('===== 流量管理：setting-group（流量条件）内部结构 =====')
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"tfcweb\"]');a&&a.click()}")
    pg.wait_for_timeout(4500)
    print(json.dumps(pg.evaluate("""() => {
      const g = document.querySelector('#tfcweb-section .container > .setting-group');
      if (!g) return 'none';
      return {容器: Math.round(g.getBoundingClientRect().width),
              display: getComputedStyle(g).display,
              子: [...g.children].map(e => { const r = e.getBoundingClientRect(); const c = getComputedStyle(e);
                return (e.tagName + '.' + String(e.className).split(' ').slice(0,2).join('.')) + '  ' +
                       Math.round(r.width) + 'x' + Math.round(r.height) + '  bg=' + c.backgroundColor; })};
    }"""), ensure_ascii=False, indent=2))

    print()
    print('===== 流量管理：所有带非透明底色的元素（宽松检测） =====')
    print(json.dumps(pg.evaluate("""() => {
      const out = [];
      document.querySelectorAll('#tfcweb-section *').forEach(el => {
        const cs = getComputedStyle(el), r = el.getBoundingClientRect();
        if (r.width < 60 || r.height < 18) return;
        const bc = cs.backgroundColor, bi = cs.backgroundImage;
        const m = bc.match(/rgba?\\(([^)]+)\\)/);
        const solid = (m && (m[1].split(',').length < 4 || parseFloat(m[1].split(',')[3]) > 0.85));
        const solidImg = bi && bi !== 'none' && !/rgba\\(/.test(bi);
        if (solid || solidImg) out.push(el.tagName.toLowerCase() + '.' + String(el.className).split(' ').filter(Boolean).slice(0,2).join('.')
            + '  ' + (solid ? bc : '渐变:' + bi.slice(0,30)) + '  ' + Math.round(r.width) + 'x' + Math.round(r.height));
      });
      return out.slice(0, 14);
    }"""), ensure_ascii=False, indent=2))

    print()
    print('===== 电池设置：所有带非透明底色的元素 =====')
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"chargeweb\"]');a&&a.click()}")
    pg.wait_for_timeout(4500)
    print(json.dumps(pg.evaluate("""() => {
      const out = [];
      document.querySelectorAll('#chargeweb-section *').forEach(el => {
        const cs = getComputedStyle(el), r = el.getBoundingClientRect();
        if (r.width < 60 || r.height < 18) return;
        const bc = cs.backgroundColor, bi = cs.backgroundImage;
        const m = bc.match(/rgba?\\(([^)]+)\\)/);
        const solid = (m && (m[1].split(',').length < 4 || parseFloat(m[1].split(',')[3]) > 0.85));
        const solidImg = bi && bi !== 'none' && !/rgba\\(/.test(bi);
        if (solid || solidImg) out.push(el.tagName.toLowerCase() + '.' + String(el.className).split(' ').filter(Boolean).slice(0,2).join('.')
            + '  ' + (solid ? bc : '渐变:' + bi.slice(0,30)) + '  ' + Math.round(r.width) + 'x' + Math.round(r.height));
      });
      return out.slice(0, 14);
    }"""), ensure_ascii=False, indent=2))
    b.close()
