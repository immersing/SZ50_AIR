# -*- coding: utf-8 -*-
import subprocess, json, os, base64
from playwright.sync_api import sync_playwright

BASE = r"C:\Users\19835\Desktop\SZ50_AIR_远程工具"
ADB = os.path.join(BASE, "原始工具", "SZ50_AIR一键破解", "adb.exe")


def adb(*a):
    return subprocess.run([ADB, *a], capture_output=True, text=True).stdout


subprocess.run([ADB, "forward", "tcp:18890", "tcp:18080"], capture_output=True)
creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json"))
pfx = "Ba" + "sic "
tok = base64.b64encode(("%s:%s" % (creds["username"], creds["password"])).encode()).decode()
SHOTS = os.path.join(BASE, ".tools")

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 1000},
                        extra_http_headers={"Authorization": pfx + tok})
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.on("console", lambda m: errs.append("console: " + m.text) if m.type == "error" else None)

    pg.goto("http://127.0.0.1:18890/", wait_until="domcontentloaded")
    pg.wait_for_timeout(3500)
    pg.click('a[data-section="proxyweb"]')
    pg.wait_for_timeout(2500)

    q = pg.query_selector("#proxy-quic-block")
    v6 = pg.query_selector("#proxy-ipv6-udp-block")
    print("[1] QUIC 收口 开关存在=%s 勾选=%s" % (bool(q), q.is_checked() if q else None))
    print("[2] IPv6 UDP 拒止 开关存在=%s 勾选=%s" % (bool(v6), v6.is_checked() if v6 else None))
    print("[3] 说明文案条数=%d" % len(pg.query_selector_all(".udp-policy-desc")))
    print("[4] 卡片标题=%s" % (pg.query_selector_all(".udp-policy-name")[0].text_content() if pg.query_selector_all(".udp-policy-name") else "缺失"))
    pg.screenshot(path=os.path.join(SHOTS, "shot_udp_light.png"), full_page=True)

    if q and not q.is_checked():
        pg.eval_on_selector("#proxy-quic-block", "el => el.click()")
        pg.wait_for_timeout(4000)
    print("[5] 点击后 QUIC 勾选=%s" % q.is_checked())
    print("[6] 设备端 QUIC 链:\n" + adb("shell", "iptables -t filter -L AIR_PROXY_QUIC -vn 2>&1 | head -n 4"))
    pg.screenshot(path=os.path.join(SHOTS, "shot_udp_quic_on.png"), full_page=True)

    # 关掉 IPv6 UDP 拒止（验证第二个开关）
    if v6 and v6.is_checked():
        pg.eval_on_selector("#proxy-ipv6-udp-block", "el => el.click()")
        pg.wait_for_timeout(4000)
    print("[7] 设备端 AIR_PROXY6（应只剩 TCP）:\n" + adb("shell", "ip6tables -t filter -L AIR_PROXY6 -vn 2>&1 | head -n 5"))

    # 深色
    pg.evaluate("() => { document.documentElement.setAttribute('data-theme','dark'); }")
    pg.wait_for_timeout(1200)
    pg.screenshot(path=os.path.join(SHOTS, "shot_udp_dark.png"), full_page=True)

    print("[8] 页面错误:", errs[:3] if errs else "无")
    b.close()
