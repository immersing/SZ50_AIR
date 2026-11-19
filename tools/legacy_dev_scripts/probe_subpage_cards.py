# -*- coding: utf-8 -*-
"""真机（192.168.0.1:18080）各分页卡片的**浅色**背景值采集 —— 用来给 air-dark.css 里
   「写死的深色渐变」配上浅色端，从而改写成 --air-mix 驱动的 color-mix。
   只读，不改设备。
用法： py -3.13 .tools/probe_subpage_cards.py
"""
import base64
import json
import subprocess
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
ADB = str(ROOT / "原始工具/SZ50_AIR一键破解/adb.exe")
BASE = "http://192.168.0.1:18080"

SECTIONS = ["dashboard", "monitor", "devices", "proxyweb", "chargeweb",
            "clashweb", "usbmodeweb", "tfcweb", "atweb", "clashui"]

CLASSES = ["setting-card", "monitor-card", "device-card", "devices-overview", "limits-panel",
           "proxy-card", "air-charge-card", "air-charge-form-box", "air-charge-stat-item",
           "stats-box", "setting-group", "parsed-details", "radar-analysis-box",
           "radar-ap-section", "mode-card", "metric-box", "traffic-card", "panel-box",
           "device-item", "ap-item", "node-item", "proxy-node-card", "connection-banner"]

GRAB = """(classes) => {
  const out = {};
  for (const c of classes) {
    const els = document.querySelectorAll('.' + c);
    if (!els.length) continue;
    const e = els[0], cs = getComputedStyle(e);
    out[c] = {
      n: els.length,
      bg: cs.backgroundColor,
      bgImg: cs.backgroundImage.slice(0, 200),
      border: cs.borderTopWidth + '|' + cs.borderTopColor + '|' + cs.borderTopLeftRadius,
      shadow: cs.boxShadow.slice(0, 220),
      color: cs.color,
    };
  }
  return out;
}"""


def main():
    creds_raw = subprocess.run([ADB, "shell", "cat /home/root/admin-auth/credentials.json"],
                               capture_output=True, text=True).stdout
    creds = json.loads(creds_raw)
    print("设备账号:", creds.get("username"))
    result = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={"width": 1440, "height": 900},
                            http_credentials={"username": creds["username"], "password": creds["password"]})
        pg = ctx.new_page()
        pg.goto(BASE + "/index.html", wait_until="load", timeout=30000)
        # 网关要表单登录（Basic 只对 API 生效），先登录再进后台
        if "air-login" in pg.url:
            pg.fill("input[type=text], input[name*=user], #username", creds["username"])
            pg.fill("input[type=password], #password", creds["password"])
            pg.click("button[type=submit], form button, .login-btn")
            pg.wait_for_load_state("load", timeout=30000)
            time.sleep(1.5)
        print("  登录后:", pg.url)
        pg.evaluate("() => { localStorage.setItem('air-theme','light'); document.documentElement.removeAttribute('data-theme'); }")
        time.sleep(1.5)
        for sec in SECTIONS:
            try:
                pg.evaluate("(s) => { const a = document.querySelector('.nav-menu a[data-section=\"' + s + '\"]'); if (a) a.click(); }", sec)
            except Exception as e:
                print("  切页失败", sec, e)
            time.sleep(3.2)                                   # 等 iframe 加载
            got = {}
            for i, fr in enumerate(pg.frames):
                try:
                    d = fr.evaluate(GRAB, CLASSES)
                except Exception:
                    continue
                for k, v in d.items():
                    got.setdefault(k, dict(v, frame=fr.url[-40:]))
            result[sec] = got
            print(" ", sec, "->", sorted(got.keys()))
        b.close()
    out = ROOT / ".tools/_subpage_light_values.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写出", out)


if __name__ == "__main__":
    main()
