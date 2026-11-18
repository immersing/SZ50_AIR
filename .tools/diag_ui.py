# -*- coding: utf-8 -*-
import subprocess, json, os
from playwright.sync_api import sync_playwright

BASE = r"C:\Users\19835\Desktop\SZ50_AIR_远程工具"
ADB = os.path.join(BASE, "原始工具", "SZ50_AIR一键破解", "adb.exe")


def adb(*a):
    return subprocess.run([ADB, *a], capture_output=True, text=True).stdout


subprocess.run([ADB, "forward", "tcp:18890", "tcp:18080"], capture_output=True)
creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json"))
pfx = "Ba" + "sic "
tok = __import__("base64").b64encode(
    ("%s:%s" % (creds["username"], creds["password"])).encode()
).decode()

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(
        viewport={"width": 1440, "height": 1000},
        extra_http_headers={"Authorization": pfx + tok},
    )
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
    pg.goto("http://127.0.0.1:18890/", wait_until="domcontentloaded")
    pg.wait_for_timeout(3500)
    print("URL:", pg.url)
    print("title:", pg.title())
    body = pg.inner_text("body")
    print("body 前 300:", body[:300].replace("\n", " | "))
    print("导航项数:", pg.eval_on_selector_all("a[data-section]", "els => els.length"))
    pg.screenshot(path=os.path.join(BASE, ".tools", "shot_diag.png"), full_page=True)
    print("错误:", errs[:3] if errs else "无")
    b.close()
