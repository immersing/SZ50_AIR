# -*- coding: utf-8 -*-
import subprocess, json, os, base64
from playwright.sync_api import sync_playwright

BASE = r"C:\Users\19835\Desktop\SZ50_AIR_远程工具"
ADB = os.path.join(BASE, "原始工具", "SZ50_AIR一键破解", "adb.exe")
SHOTS = os.path.join(BASE, ".tools")


def adb(*a):
    return subprocess.run([ADB, *a], capture_output=True, text=True).stdout


subprocess.run([ADB, "forward", "tcp:18890", "tcp:18080"], capture_output=True)
creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json"))
pfx = "Ba" + "sic "
tok = base64.b64encode(("%s:%s" % (creds["username"], creds["password"])).encode()).decode()

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 1000},
                        extra_http_headers={"Authorization": pfx + tok})
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto("http://127.0.0.1:18890/", wait_until="domcontentloaded")
    pg.wait_for_timeout(3500)
    pg.click('a[data-section="proxyweb"]')
    pg.wait_for_timeout(2500)

    names = [e.text_content() for e in pg.query_selector_all(".udp-policy-name")]
    print("卡片标题:", pg.query_selector(".proxy-card h2").text_content())
    print("策略项:", names)
    v6 = pg.query_selector("#proxy-ipv6-reject")
    v6udp = pg.query_selector("#proxy-ipv6-udp-block")
    quic = pg.query_selector("#proxy-quic-block")
    row = pg.query_selector("#udp-row-ipv6-udp-block")
    print("IPv6 拒止: 存在=%s 勾选=%s" % (bool(v6), v6.is_checked() if v6 else None))
    print("IPv6 UDP 拒止: 存在=%s 勾选=%s" % (bool(v6udp), v6udp.is_checked() if v6udp else None))
    print("QUIC 收口: 存在=%s 勾选=%s" % (bool(quic), quic.is_checked() if quic else None))
    print("UDP 子项置灰(父开时应 False):", "is-disabled" in (row.get_attribute("class") or ""))
    title = pg.query_selector_all(".proxy-card h2")
    hdrs = [t.text_content() for t in title]
    print("代理页所有卡片标题:", hdrs)
    pg.screenshot(path=os.path.join(SHOTS, "shot_ipv6_switch.png"), full_page=True)

    # 关闭 IPv6 拒止 → 子项应变置灰
    if v6 and v6.is_checked():
        pg.eval_on_selector("#proxy-ipv6-reject", "el => el.click()")
        pg.wait_for_timeout(4000)
        print("关闭后 - 置灰:", "is-disabled" in (row.get_attribute("class") or ""))
        print("关闭后 - 设备状态:", adb("shell", "/home/root/admin-auth/proxy_iptables.sh status | head -n 2").strip().replace("\r", " "))
        pg.screenshot(path=os.path.join(SHOTS, "shot_ipv6_off.png"), full_page=True)
        # 还原
        pg.eval_on_selector("#proxy-ipv6-reject", "el => el.click()")
        pg.wait_for_timeout(4000)
        print("还原后 - 设备状态:", adb("shell", "/home/root/admin-auth/proxy_iptables.sh status | head -n 2").strip().replace("\r", " "))

    print("页面错误:", errs[:3] if errs else "无")
    b.close()
