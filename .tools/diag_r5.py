
import subprocess, json, re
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

    for sec, name in [('dashboard','网络概览(设备标识)'), ('chargeweb','电池(更多参数)')]:
        pg.evaluate("(s)=>{const a=document.querySelector('a[data-section=\"'+s+'\"]');if(a)a.click()}", sec)
        pg.wait_for_timeout(4500)
        # 展开 details
        pg.evaluate("(s)=>{const d=document.querySelector('#'+s+'-section .device-details');if(d)d.open=true;}", sec)
        pg.wait_for_timeout(1200)
        print('===== %s 的 details 实测 =====' % name)
        print(json.dumps(pg.evaluate("""(s) => {
          const d = document.querySelector('#' + s + '-section .device-details');
          if (!d) return 'none';
          const sm = d.querySelector('summary'); const cs = getComputedStyle(sm), rs = sm.getBoundingClientRect();
          const after = getComputedStyle(sm, '::after');
          const content = [...d.children].filter(e => e.tagName !== 'SUMMARY')[0];
          const rc = content ? content.getBoundingClientRect() : null;
          const cc = content ? getComputedStyle(content) : null;
          return {
            卡片: (d.closest('.info-card,.air-charge-card,.stats-box,.setting-group')||{className:''}).className.slice(0,40),
            summary: {w: Math.round(rs.width), display: cs.display, justify: cs.justifyContent,
                      textAlign: cs.textAlign, padding: cs.padding, font: cs.fontSize},
            summary文字左边界: Math.round(rs.left), 加号: {content: after.content, color: after.color},
            展开内容: content ? {tag: content.tagName, cls: content.className.slice(0,30),
                      left: Math.round(rc.left), w: Math.round(rc.width), textAlign: cc.textAlign,
                      marginLeft: cc.marginLeft, paddingLeft: cc.paddingLeft, display: cc.display} : null,
            详情内容首行: content ? (content.textContent || '').trim().slice(0, 34) : null
          };
        }""", sec), ensure_ascii=False, indent=2))
        print()

    print('===== 网络与SIM：SIM卡切换 / 网络模式切换 两个 setting-group 的完整 HTML =====')
    print(pg.evaluate("""() => {
      const sgs = [...document.querySelectorAll('#clashweb-section .container > .setting-group')];
      return sgs.map(g => g.outerHTML.replace(/\\s+/g, ' ').slice(0, 460));
    }""").__str__().replace('], [', ']\n\n['))
    b.close()
