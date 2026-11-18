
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

    print('##### 网络概览：每张卡片的底色（看 Wireless vs 蜂窝 是否不同） #####')
    print(json.dumps(pg.evaluate("""() => {
      const cards = [...document.querySelectorAll('#dashboard-section .info-card, #dashboard-section .stat-card')];
      return cards.map(e => {
        const c = getComputedStyle(e), r = e.getBoundingClientRect();
        const title = (e.querySelector('.card-title, .stat-top span') || {}).textContent || '';
        return {标题: title.trim().slice(0, 14), cls: String(e.className).split(' ').slice(0,2).join('.'),
                w: Math.round(r.width), h: Math.round(r.height),
                bgImg: c.backgroundImage.slice(0, 70), bg: c.backgroundColor,
                bd: c.borderColor, blur: c.backdropFilter.slice(0, 20)};
      });
    }"""), ensure_ascii=False, indent=2))

    print()
    print('##### 无线连接卡片内部（WiFi 名称那张） #####')
    print(json.dumps(pg.evaluate("""() => {
      const out = [];
      document.querySelectorAll('#dashboard-section .wifi-identity, #dashboard-section [class*=wifi]').forEach(e => {
        const c = getComputedStyle(e), r = e.getBoundingClientRect();
        if (r.height < 20) return;
        out.push({cls: String(e.className).slice(0,30), w: Math.round(r.width), h: Math.round(r.height),
                  bg: c.backgroundColor, bgImg: c.backgroundImage.slice(0,50), bd: c.borderColor});
      });
      return out.slice(0, 6);
    }"""), ensure_ascii=False, indent=2))

    print()
    print('##### 速率与配额：内部元素的 margin/padding（找空白来源） #####')
    pg.evaluate("()=>{const a=document.querySelector('a[data-section=\"devices\"]');a&&a.click()}")
    pg.wait_for_timeout(5000)
    print(json.dumps(pg.evaluate("""() => {
      const p = document.querySelector('#devices-section .limits-panel');
      if (!p) return 'none';
      const pr = p.getBoundingClientRect();
      const kids = [...p.querySelectorAll('*')].filter(e => e.getBoundingClientRect().height > 8).map(e => {
        const c = getComputedStyle(e), r = e.getBoundingClientRect();
        return {tag: e.tagName.toLowerCase() + '.' + String(e.className).split(' ')[0],
                相对panel顶部: Math.round(r.top - pr.top), h: Math.round(r.height),
                mt: c.marginTop, mb: c.marginBottom, pt: c.paddingTop, pb: c.paddingBottom};
      });
      const card = p.closest('.device-card, .info-card, .device-item, section');
      return {panel: {h: Math.round(pr.height), pad: getComputedStyle(p).padding, margin: getComputedStyle(p).margin,
                      bottom到卡片底: card ? Math.round(card.getBoundingClientRect().bottom - pr.bottom) : null},
              父卡片: card ? String(card.className).slice(0,40) : null,
              内部元素: kids.slice(0, 10)};
    }"""), ensure_ascii=False, indent=2))
    b.close()
