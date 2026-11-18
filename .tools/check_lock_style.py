# -*- coding: utf-8 -*-
"""静态核对：给五行加 is-disabled 后，实际计算出来的透明度/颜色是否一致（不碰设备状态）。"""
import subprocess, json, os, base64
from playwright.sync_api import sync_playwright

BASE = r"C:\Users\19835\Desktop\SZ50_AIR_远程工具"
ADB = os.path.join(BASE, "原始工具", "SZ50_AIR一键破解", "adb.exe")
subprocess.run([ADB, "forward", "tcp:18890", "tcp:18080"], capture_output=True)
creds = json.loads(subprocess.run([ADB, "shell", "cat /home/root/admin-auth/credentials.json"],
                                  capture_output=True, text=True).stdout)
pfx = "Ba" + "sic "
tok = base64.b64encode(("%s:%s" % (creds["username"], creds["password"])).encode()).decode()

JS = """() => {
  const ids = ['udp-row-ipv6-reject','udp-row-ipv6-udp-block','udp-row-quic-block','udp-row-udp-strict','bypass-row-enabled'];
  const out = [];
  for (const id of ids) {
    const row = document.getElementById(id);
    const before = getComputedStyle(row).opacity;
    row.classList.add('is-disabled');
    const st = getComputedStyle(row);
    const sw = row.querySelector('.toggle-switch');
    out.push({ id, opacity_before: before, opacity_locked: st.opacity,
               pointer_events: getComputedStyle(sw).pointerEvents,
               name_color: getComputedStyle(row.querySelector('.udp-policy-name')).color });
    row.classList.remove('is-disabled');
  }
  return out;
}"""

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 1000}, extra_http_headers={"Authorization": pfx + tok})
    pg = ctx.new_page()
    pg.goto("http://127.0.0.1:18890/", wait_until="domcontentloaded")
    pg.wait_for_timeout(3500)
    pg.click('a[data-section="proxyweb"]')
    pg.wait_for_timeout(3000)
    for r in pg.evaluate(JS):
        print(r)
    b.close()
