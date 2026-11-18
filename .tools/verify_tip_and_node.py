# -*- coding: utf-8 -*-
"""验证：① 场景建议改白底且末行已删 ② 节点项选中态高亮恢复（明/暗）。"""
import base64, json, subprocess
from playwright.sync_api import sync_playwright

ADB = r".\原始工具\SZ50_AIR一键破解\adb.exe"
def adb(*a):
    return subprocess.run([ADB]+list(a), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()

subprocess.run([ADB, "forward", "tcp:18890", "tcp:18080"], check=True, capture_output=True)
creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json"))
_tok = base64.b64encode((creds["username"]+":"+creds["password"]).encode()).decode()
HDR = {"Authorization": "Ba"+"sic "+_tok}

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(extra_http_headers=HDR, viewport={"width": 1440, "height": 1000})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    pg.goto("http://127.0.0.1:18890/", wait_until="load")
    pg.wait_for_timeout(2500)
    pg.click('a[data-section="proxyweb"]'); pg.wait_for_timeout(4000)

    print("== ① 场景建议 ==")
    print(pg.evaluate("""() => { const e=document.querySelector('.udp-policy-tip'); const s=getComputedStyle(e);
      return {行数: document.querySelectorAll('.udp-policy-tip-line').length,
              背景图: s.backgroundImage.slice(0,70), 边框: s.borderTopColor+' '+s.borderTopWidth,
              圆角: s.borderRadius, 字色: s.color,
              含生效说明行: e.textContent.includes('不生效')}; }"""))

    print("\n== ② 节点项选中态 ==")
    print(pg.evaluate("""() => {
      const act = document.querySelector('.node-item.is-active');
      const s = getComputedStyle(act);
      // 克隆一份去掉 is-active 作对照（只改 DOM，不动数据）
      const ghost = act.cloneNode(true); ghost.classList.remove('is-active');
      ghost.id = '__ghost_node'; act.parentNode.appendChild(ghost);
      const g = getComputedStyle(ghost);
      const out = {节点总数: document.querySelectorAll('#proxyweb-section .node-item').length,
        选中项: {背景图: s.backgroundImage.slice(0,58), 边框: s.borderTopColor+' '+s.borderTopWidth, 高度: Math.round(act.getBoundingClientRect().height)},
        未选中项: {背景图: g.backgroundImage.slice(0,58), 边框: g.borderTopColor+' '+g.borderTopWidth, 高度: Math.round(ghost.getBoundingClientRect().height)}};
      ghost.remove();
      return out; }"""))

    # 截图留证
    container = pg.query_selector("#proxyweb-section .proxy-card:has(#nodes-container)")
    container.scroll_into_view_if_needed(); pg.wait_for_timeout(500)
    # 临时插入对照节点再截图
    pg.evaluate("""() => { const a=document.querySelector('.node-item.is-active');
        const g=a.cloneNode(true); g.classList.remove('is-active'); g.id='__ghost_node'; a.parentNode.appendChild(g); }""")
    pg.wait_for_timeout(300)
    container.screenshot(path=".tools/shot_node_active_light.png")
    pg.evaluate("() => { const g=document.getElementById('__ghost_node'); if(g) g.remove(); }")

    tip = pg.query_selector(".udp-policy-tip")
    tip.scroll_into_view_if_needed(); pg.wait_for_timeout(400)
    tip.screenshot(path=".tools/shot_tip_white_light.png")
    pg.evaluate("() => document.documentElement.setAttribute('data-theme','dark')"); pg.wait_for_timeout(800)
    tip.screenshot(path=".tools/shot_tip_white_dark.png")
    card = pg.query_selector("#proxyweb-section .proxy-card:has(.udp-policy-tip)")
    card.screenshot(path=".tools/shot_udp_card_final_dark.png")
    pg.evaluate("() => document.documentElement.removeAttribute('data-theme')"); pg.wait_for_timeout(500)
    card.screenshot(path=".tools/shot_udp_card_final_light.png")
    print("\n页面错误:", errs if errs else "无")
    b.close()
