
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

    print('===== 网络概览「设备标识」details 的宽度链路 =====')
    print(json.dumps(pg.evaluate("""() => {
      const d = document.querySelector('#dashboard-section .device-details');
      if (!d) return 'none';
      const chain = [];
      let e = d;
      while (e && e.tagName !== 'BODY') {
        const r = e.getBoundingClientRect(), c = getComputedStyle(e);
        chain.push(e.tagName.toLowerCase() + '.' + String(e.className).split(' ').filter(Boolean).slice(0,2).join('.')
                   + ' w=' + Math.round(r.width) + ' left=' + Math.round(r.left)
                   + ' display=' + c.display + ' flexDir=' + c.flexDirection + ' textAlign=' + c.textAlign
                   + ' margin=' + c.marginLeft);
        e = e.parentElement;
      }
      const sm = d.querySelector('summary'), tb = d.querySelector('table');
      return {链条: chain,
              summary: sm ? {w: Math.round(sm.getBoundingClientRect().width), left: Math.round(sm.getBoundingClientRect().left)} : null,
              table: tb ? {w: Math.round(tb.getBoundingClientRect().width), left: Math.round(tb.getBoundingClientRect().left), margin: getComputedStyle(tb).marginLeft + ' / ' + getComputedStyle(tb).marginRight} : null};
    }"""), ensure_ascii=False, indent=2))

    print()
    print('===== 电池页「更多参数」parsed-details 实测 =====')
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"chargeweb\"]');a&&a.click()}")
    pg.wait_for_timeout(5000)
    print(json.dumps(pg.evaluate("""() => {
      const d = document.querySelector('#chargeweb-section .parsed-details, #chargeweb-section details');
      if (!d) return 'none';
      d.open = true;
      const sm = d.querySelector('summary');
      const cs = sm ? getComputedStyle(sm) : null;
      return {cls: d.className, parent: String(d.parentElement.className).slice(0,40),
              链条: (() => { const out = []; let e = d; while (e && e.tagName !== 'BODY') {
                  const r = e.getBoundingClientRect(), c = getComputedStyle(e);
                  out.push(e.tagName.toLowerCase() + '.' + String(e.className).split(' ').filter(Boolean).slice(0,2).join('.')
                           + ' w=' + Math.round(r.width) + ' left=' + Math.round(r.left) + ' display=' + c.display + ' justify=' + c.justifyContent);
                  e = e.parentElement; } return out; })(),
              summary: sm ? {w: Math.round(sm.getBoundingClientRect().width), left: Math.round(sm.getBoundingClientRect().left),
                             display: cs.display, justify: cs.justifyContent} : null,
              内容: [...d.children].filter(e => e.tagName !== 'SUMMARY').map(e => {
                  const r = e.getBoundingClientRect();
                  return e.tagName + '.' + String(e.className).slice(0,24) + ' w=' + Math.round(r.width) + ' left=' + Math.round(r.left) + ' textAlign=' + getComputedStyle(e).textAlign; })};
    }"""), ensure_ascii=False, indent=2))
    b.close()
