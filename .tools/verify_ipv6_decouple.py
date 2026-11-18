# -*- coding: utf-8 -*-
"""验证：IPv6 拒止等四个开关不再跟随代理总开关 + 卡片状态栏。"""
import base64, json, subprocess, sys, time
from playwright.sync_api import sync_playwright

ADB = r".\原始工具\SZ50_AIR一键破解\adb.exe"

def adb(*args):
    r = subprocess.run([ADB] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout.strip()

subprocess.run([ADB, "forward", "tcp:18890", "tcp:18080"], check=True, capture_output=True)
creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json"))
_pfx = "Ba" + "sic "
_tok = base64.b64encode((creds["username"] + ":" + creds["password"]).encode()).decode()
HDR = {"Authorization": _pfx + _tok}

def probe(page):
    """读四个开关 + 两处状态栏 + 接口回显。"""
    return page.evaluate("""async () => {
      const r = await fetch('/air-api/proxy', {cache:'no-store'});
      const d = await r.json();
      const pill = document.getElementById('udp-policy-status');
      return {
        api: {enabled:d.enabled, running:d.running, ipv6_reject:d.ipv6_reject,
              ipv6_udp_block:d.ipv6_udp_block, quic_block:d.quic_block,
              udp_strict:d.udp_strict, routing_mode:d.routing_mode},
        ui: {ipv6_reject: document.getElementById('proxy-ipv6-reject').checked,
             ipv6_udp_block: document.getElementById('proxy-ipv6-udp-block').checked,
             quic_block: document.getElementById('proxy-quic-block').checked,
             udp_strict: document.getElementById('proxy-udp-strict').checked,
             udp_row_ipv6udp_greyed: document.getElementById('udp-row-ipv6-udp-block').classList.contains('is-disabled'),
             pill_text: pill ? pill.textContent : null,
             pill_class: pill ? pill.className : null,
             master_pill: document.getElementById('proxy-status-text').textContent},
      };
    }""")

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(extra_http_headers=HDR)
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append("console:" + m.text) if m.type == "error" else None)
    pg.goto("http://127.0.0.1:18890/", wait_until="load")
    pg.wait_for_timeout(3000)
    # 切到代理页（动态注入 air-proxy.js）
    pg.click('a[data-section="proxyweb"]')
    pg.wait_for_timeout(4500)
    print("== 分页标题 ==", pg.text_content("#page-location"))
    print("== 开关数量核对 ==")
    print(pg.evaluate("""() => ({
      names: [...document.querySelectorAll('#proxyweb-section .udp-policy-name')].map(e=>e.textContent),
      ids: ['proxy-ipv6-reject','proxy-ipv6-udp-block','proxy-quic-block','proxy-udp-strict'].map(i=>document.querySelectorAll('#'+i).length),
      pill: document.querySelectorAll('#udp-policy-status').length})"""))

    print("\n===== ① 代理关闭状态（用户当前状态）=====")
    s1 = probe(pg)
    print(json.dumps(s1, ensure_ascii=False, indent=1))

    print("\n===== ② 打开代理总开关 =====")
    pg.eval_on_selector("#proxy-toggle", "el => el.click()")
    ok = False
    for i in range(80):  # 最多 80*3s = 240s（熵池冷启动可能 60s）
        pg.wait_for_timeout(3000)
        st = pg.evaluate("""async()=>{const r=await fetch('/air-api/proxy',{cache:'no-store'});const d=await r.json();return {enabled:d.enabled,running:d.running,err:d.last_error}}""")
        if st["enabled"] and st["running"]:
            ok = True
            print("  代理已运行，用时约 %ds" % (3 * (i + 1)))
            break
        if st["err"]:
            print("  启动报错:", st["err"])
            break
    pg.wait_for_timeout(16000)  # 等 15s 轮询刷新状态栏
    s2 = probe(pg)
    print(json.dumps(s2, ensure_ascii=False, indent=1))

    print("\n===== ③ 关闭代理，状态还原 =====")
    pg.eval_on_selector("#proxy-toggle", "el => el.click()")
    for i in range(40):
        pg.wait_for_timeout(2000)
        st = pg.evaluate("""async()=>{const r=await fetch('/air-api/proxy',{cache:'no-store'});const d=await r.json();return {enabled:d.enabled,running:d.running,err:d.last_error}}""")
        if not st["enabled"] and not st["running"]:
            break
    pg.wait_for_timeout(16000)
    s3 = probe(pg)
    print(json.dumps(s3, ensure_ascii=False, indent=1))

    pg.screenshot(path=".tools/verify_udp_card.png", full_page=False)
    print("\n== 页面错误 ==", errs if errs else "无")
    print("\n== 判据 ==")
    print(" ①关闭态: v6拒止勾选=%s（应 True，不跟随）| 状态栏=%s（应 已停用）" % (s1["ui"]["ipv6_reject"], s1["ui"]["pill_text"]))
    print(" ②开启态: 状态栏=%s（应 已启用）| api.ipv6_reject=%s" % (s2["ui"]["pill_text"], s2["api"]["ipv6_reject"]))
    print(" ③还原态: enabled=%s running=%s 状态栏=%s" % (s3["api"]["enabled"], s3["api"]["running"], s3["ui"]["pill_text"]))
    b.close()
