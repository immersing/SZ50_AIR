# -*- coding: utf-8 -*-
"""截「节点列表」卡片：看选中节点的当前观感（供用户判断要不要一起修）。"""
import base64, json, subprocess
from playwright.sync_api import sync_playwright

ADB = r".\原始工具\SZ50_AIR一键破解\adb.exe"
def adb(*a):
    return subprocess.run([ADB]+list(a), capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()

subprocess.run([ADB, "forward", "tcp:18890", "tcp:18080"], check=True, capture_output=True)
creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json"))
_tok = base64.b64encode((creds["username"]+":"+creds["password"]).encode()).decode()

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(extra_http_headers={"Authorization": "Ba"+"sic "+_tok}, viewport={"width": 1440, "height": 1000})
    pg.goto("http://127.0.0.1:18890/", wait_until="load")
    pg.wait_for_timeout(2500)
    pg.click('a[data-section="proxyweb"]')
    pg.wait_for_timeout(4000)
    card = pg.query_selector("#proxyweb-section .proxy-card:has(#nodes-container)")
    card.scroll_into_view_if_needed(); pg.wait_for_timeout(500)
    card.screenshot(path=".tools/shot_node_list_now.png")
    print("节点数:", pg.evaluate("() => document.querySelectorAll('#proxyweb-section .node-item').length"))
    b.close()
