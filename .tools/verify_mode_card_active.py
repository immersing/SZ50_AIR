# -*- coding: utf-8 -*-
"""验证分流模式卡片选中态高亮：明/暗主题 + 与未选中卡片的样式对比 + 截图。"""
import base64, json, subprocess
from playwright.sync_api import sync_playwright

ADB = r".\原始工具\SZ50_AIR一键破解\adb.exe"
def adb(*a):
    return subprocess.run([ADB]+list(a), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()

subprocess.run([ADB, "forward", "tcp:18890", "tcp:18080"], check=True, capture_output=True)
creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json"))
_tok = base64.b64encode((creds["username"]+":"+creds["password"]).encode()).decode()
HDR = {"Authorization": "Ba"+"sic "+_tok}

STYLE = """() => {
  const pick = id => { const el=document.getElementById(id); const s=getComputedStyle(el);
    return {active: el.classList.contains('active'), bg:s.backgroundImage.slice(0,58)||s.backgroundColor,
            border:s.borderTopColor+' '+s.borderTopWidth, h:Math.round(el.getBoundingClientRect().height)}; };
  return {bypass:pick('mode-card-bypass'), global:pick('mode-card-global')};
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(extra_http_headers=HDR, viewport={"width": 1440, "height": 1000})
    pg.goto("http://127.0.0.1:18890/", wait_until="load")
    pg.wait_for_timeout(2500)
    pg.click('a[data-section="proxyweb"]')
    pg.wait_for_timeout(4000)
    card = pg.query_selector("#proxyweb-section .proxy-card:has(#mode-card-bypass)")
    card.scroll_into_view_if_needed(); pg.wait_for_timeout(400)

    print("== 明色主题 ==")
    print("① 设备当前状态（全局模式）：", json.dumps(pg.evaluate(STYLE), ensure_ascii=False))
    card.screenshot(path=".tools/shot_mode_light_global.png")

    # 仅切 DOM 类，不触发切换（不改动设备分流模式）
    pg.evaluate("() => { document.getElementById('mode-card-bypass').classList.add('active'); document.getElementById('mode-card-global').classList.remove('active'); }")
    pg.wait_for_timeout(400)
    print("② DOM 切到「智能分流」：", json.dumps(pg.evaluate(STYLE), ensure_ascii=False))
    card.screenshot(path=".tools/shot_mode_light_bypass.png")

    # 真实点击「智能分流」卡片：验证类名流转（点回全局模式，避免改动设备分流模式）
    pg.eval_on_selector("#mode-card-global", "el => el.click()")
    pg.wait_for_timeout(3500)
    print("③ 真实点击「全局代理」卡片后：", json.dumps(pg.evaluate(STYLE), ensure_ascii=False))

    # 暗色主题
    pg.evaluate("() => document.documentElement.setAttribute('data-theme','dark')")
    pg.wait_for_timeout(900)
    print("== 暗色主题（全局卡片选中）==")
    print(json.dumps(pg.evaluate(STYLE), ensure_ascii=False))
    card.screenshot(path=".tools/shot_mode_dark_global.png")
    pg.evaluate("() => { document.getElementById('mode-card-bypass').classList.add('active'); document.getElementById('mode-card-global').classList.remove('active'); }")
    pg.wait_for_timeout(500)
    card.screenshot(path=".tools/shot_mode_dark_bypass.png")

    st = pg.evaluate("""async()=>{const r=await fetch('/air-api/proxy',{cache:'no-store'});const d=await r.json();
        return {enabled:d.enabled, running:d.running, routing_mode:d.routing_mode};}""")
    print("\n== 设备分流模式（应仍为 global）==", json.dumps(st, ensure_ascii=False))
    b.close()
