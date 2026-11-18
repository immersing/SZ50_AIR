# -*- coding: utf-8 -*-
"""真机连通性诊断：确认登录态、iframe 是否加载、分页能否切换。"""
import json
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
ADB = str(ROOT / "原始工具/SZ50_AIR一键破解/adb.exe")
BASE = "http://192.168.0.1:18080"

creds = json.loads(subprocess.run([ADB, "shell", "cat /home/root/admin-auth/credentials.json"],
                                  capture_output=True, text=True).stdout)

with sync_playwright() as pw:
    b = pw.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 900},
                        http_credentials={"username": creds["username"], "password": creds["password"]})
    pg = ctx.new_page()
    resp = pg.goto(BASE + "/index.html", wait_until="load", timeout=30000)
    print("status:", resp.status if resp else None)
    print("url:", pg.url)
    print("title:", pg.title())
    print("有全屏按钮:", pg.evaluate("() => !!document.getElementById('fullscreen-toggle-btn')"))
    print("body 前 160 字:", pg.evaluate("() => document.body.innerText.slice(0,160).replace(/\\n/g,' | ')"))
    time.sleep(1.0)
    print("\nframes:", len(pg.frames))
    for f in pg.frames:
        print("   -", f.url[:110])
    print("\n点击 monitor 分页 →")
    pg.evaluate("() => { const a=document.querySelector('.nav-menu a[data-section=\"monitor\"]'); a && a.click(); }")
    time.sleep(4)
    print("frames 现在:", len(pg.frames), [f.url[-46:] for f in pg.frames])
    for f in pg.frames:
        try:
            info = f.evaluate("""() => ({t: document.title, cards: document.querySelectorAll('[class*=card],[class*=panel],[class*=box]').length, sample: document.body ? document.body.innerText.slice(0,80).replace(/\\n/g,' ') : ''})""")
            print("   frame:", f.url[-46:], info)
        except Exception as e:
            print("   frame ERR:", f.url[-46:], str(e)[:80])
    b.close()
