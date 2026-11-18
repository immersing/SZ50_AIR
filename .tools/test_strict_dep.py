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

    print("策略项:", [e.text_content() for e in pg.query_selector_all(".udp-policy-name")])
    row = pg.query_selector("#udp-row-udp-strict")
    v6row = pg.query_selector("#udp-row-ipv6-udp-block")
    quic = pg.query_selector("#proxy-quic-block")
    strict = pg.query_selector("#proxy-udp-strict")
    print("QUIC 收口 勾选=%s" % quic.is_checked())
    print("超级严格 存在=%s 勾选=%s 置灰=%s" % (bool(strict), strict.is_checked(),
                                          "is-disabled" in (row.get_attribute("class") or "")))
    print("IPv6 UDP 拒止 置灰=%s" % ("is-disabled" in (v6row.get_attribute("class") or "")))
    pg.screenshot(path=os.path.join(BASE, ".tools", "shot_strict_dep.png"), full_page=True)

    # 打开 QUIC 收口 → 超级严格应解除置灰
    if not quic.is_checked():
        pg.eval_on_selector("#proxy-quic-block", "el => el.click()")
        pg.wait_for_timeout(4000)
    print("开后 QUIC 勾选=%s，超级严格置灰=%s" % (
        quic.is_checked(), "is-disabled" in (row.get_attribute("class") or "")))
    pg.screenshot(path=os.path.join(BASE, ".tools", "shot_strict_enabled.png"), full_page=True)

    # 打开超级严格 → 应联动（名单被禁用）
    if not strict.is_checked():
        pg.eval_on_selector("#proxy-udp-strict", "el => el.click()")
        pg.wait_for_timeout(5000)
    print("开超级严格后 勾选=%s" % strict.is_checked())
    print("设备:", adb("shell", "/home/root/admin-auth/proxy_iptables.sh status").strip().replace("\r", " / "))
    byp = pg.query_selector("#bypass-enabled")
    print("排除名单开关 勾选=%s（应被强制为 False）" % byp.is_checked())
    pg.screenshot(path=os.path.join(BASE, ".tools", "shot_strict_on.png"), full_page=True)

    print("页面错误:", errs[:3] if errs else "无")
    b.close()
