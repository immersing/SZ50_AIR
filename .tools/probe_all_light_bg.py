# -*- coding: utf-8 -*-
"""真机全量采集：所有分页（含 iframe 内）目标卡片的**浅色**背景值。
   这些值用来给 air-dark.css 里"写死的深色渐变"配上浅色端，改写成 --air-mix 驱动的 color-mix。
   只读，不改设备。
用法： py -3.13 .tools/probe_all_light_bg.py
"""
import json
import re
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
           "air-charge-field-row", "air-charge-tip", "air-charge-stat", "charge-card",
           "stats-box", "setting-group", "parsed-details", "radar-analysis-box",
           "radar-ap-section", "mode-card", "metric-box", "metric-col", "chart-section",
           "traffic-card", "panel-box", "air-atc-card", "dialog", "breakdown-card",
           "breakdown-card-body", "setting-sub-row", "node-item", "radar-chart-container",
           "udp-policy-tip", "speed-panel", "speed-card", "stat-box", "info-box",
           "proxy-node-list", "device-item", "ap-item", "proxy-node-card"]

GRAB = """(classes) => {
  const out = {};
  const one = (sel, key) => {
    const el = document.querySelector(sel);
    if (!el) return;
    const cs = getComputedStyle(el);
    out[key] = {
      n: document.querySelectorAll(sel).length,
      img: cs.backgroundImage.slice(0, 260),
      bg: cs.backgroundColor,
      border: cs.borderTopWidth + ' ' + cs.borderTopColor,
      shadow: cs.boxShadow.slice(0, 200),
    };
  };
  for (const c of classes) one('.' + c, c);
  one('.mode-card:not(.active)', 'mode-card::not-active');
  one('.mode-card.active', 'mode-card.active');
  one('.node-item.is-active', 'node-item.is-active');
  one('.air-atc-tab.is-active', 'air-atc-tab.is-active');
  return out;
}"""


def main():
    creds = json.loads(subprocess.run([ADB, "shell", "cat /home/root/admin-auth/credentials.json"],
                                      capture_output=True, text=True).stdout)
    all_found = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={"width": 1440, "height": 900},
                            http_credentials={"username": creds["username"], "password": creds["password"]})
        pg = ctx.new_page()
        pg.goto(BASE + "/index.html", wait_until="load", timeout=30000)
        if "air-login" in pg.url:
            pg.fill("input[type=text], input[name*=user], #username", creds["username"])
            pg.fill("input[type=password], #password", creds["password"])
            pg.click("button[type=submit], form button, .login-btn")
            time.sleep(2.5)
        print("入口:", pg.url)
        pg.evaluate("() => { localStorage.setItem('air-theme','light'); document.documentElement.removeAttribute('data-theme'); }")
        time.sleep(1.0)
        for sec in SECTIONS:
            try:
                pg.evaluate("(s) => { const a = document.querySelector('.nav-menu a[data-section=\"' + s + '\"]'); if (a) a.click(); }", sec)
            except Exception:
                pass
            time.sleep(3.4)
            n_frame = 0
            for fr in pg.frames:
                try:
                    d = fr.evaluate(GRAB, CLASSES)
                except Exception:
                    continue
                n_frame += 1
                tag = fr.url.split("/")[-1][:26]
                for k, v in d.items():
                    if k not in all_found:            # 第一次命中就记下（各页值应当一致）
                        all_found[k] = dict(v, where="%s@%s" % (sec, tag))
            print("  %-10s frames=%d 累计类数=%d" % (sec, n_frame, len(all_found)))
        b.close()
    out = ROOT / ".tools/_all_light_bg.json"
    out.write_text(json.dumps(all_found, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n已写出", out, "共", len(all_found), "个类")


if __name__ == "__main__":
    main()
