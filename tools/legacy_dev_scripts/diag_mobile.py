
import subprocess, json
ADB = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'
c = json.loads(subprocess.run([ADB,'shell','cat /home/root/admin-auth/credentials.json'],capture_output=True,text=True).stdout)
from playwright.sync_api import sync_playwright

def probe(pg):
    return pg.evaluate("""() => {
      const g = (s) => { const e = document.querySelector(s); if (!e) return null;
        const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
        return {x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height),
                pos: cs.position, transform: cs.transform, z: cs.zIndex, display: cs.display,
                cls: String(e.className), ml: cs.marginLeft}; };
      return {视口: window.innerWidth + 'x' + window.innerHeight,
              sidebar: g('#sidebar'), 主内容: g('.main-content'), 顶栏: g('.topbar'),
              菜单按钮: g('#menu-toggle') || g('[onclick*="toggleSidebar"]') || g('.menu-btn') || g('.topbar button'),
              sidebar是否在屏内: (() => { const e = document.querySelector('#sidebar'); if (!e) return null;
                const r = e.getBoundingClientRect(); return r.right > 0 && r.left < window.innerWidth; })()};
    }""")

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                        device_scale_factor=2, user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1')
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)[:140]))
    pg.goto('http://192.168.0.1/', wait_until='load', timeout=45000)
    if '/air-login' in pg.url:
        pg.fill('#username', c['username']); pg.fill('#password', c['password'])
        pg.click('.login-submit'); pg.wait_for_load_state('load', timeout=30000)
    pg.wait_for_timeout(3000)
    print('===== 手机视口（390x844）初始状态 =====')
    print(json.dumps(probe(pg), ensure_ascii=False, indent=2))
    pg.screenshot(path='.tools/mobile_1_before.png')
    # 打开侧边栏
    pg.evaluate("()=>{ if (window.toggleSidebar) toggleSidebar(); else document.getElementById('sidebar').classList.add('active'); }")
    pg.wait_for_timeout(1200)
    print()
    print('===== 打开侧边栏后 =====')
    print(json.dumps(probe(pg), ensure_ascii=False, indent=2))
    pg.screenshot(path='.tools/mobile_2_open.png')
    print()
    print('JS 报错:', errs[:3] if errs else '无')
    b.close()
