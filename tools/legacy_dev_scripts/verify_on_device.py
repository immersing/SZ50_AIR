# -*- coding: utf-8 -*-
"""真机验证：① 全屏按钮在位 ② 切主题时是逐帧渐变 ③ 各分页卡片深色走 color-mix
用法： py -3.13 .tools/verify_on_device.py
"""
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
CLASSES = ["setting-card", "monitor-card", "device-card", "stats-box", "setting-group",
           "proxy-card", "metric-box", "metric-col", "chart-section", "air-charge-form-box",
           "air-charge-card", "mode-card", "radar-ap-section", "devices-overview",
           "air-atc-card", "dialog", "node-item", "limits-panel", "radar-analysis-box"]


def main():
    creds = json.loads(subprocess.run([ADB, "shell", "cat /home/root/admin-auth/credentials.json"],
                                      capture_output=True, text=True).stdout)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={"width": 1440, "height": 900},
                            http_credentials={"username": creds["username"], "password": creds["password"]})
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(BASE + "/index.html", wait_until="load", timeout=30000)
        if "air-login" in pg.url:
            pg.fill("input[type=text], input[name*=user], #username", creds["username"])
            pg.fill("input[type=password], #password", creds["password"])
            pg.click("button[type=submit], form button, .login-btn")
            time.sleep(2.5)
        pg.goto(BASE + "/index.html", wait_until="load", timeout=30000)
        pg.evaluate("() => { localStorage.setItem('air-theme','light'); }")
        pg.reload(wait_until="load")
        time.sleep(1.5)

        print("== ① 顶栏按钮 ==")
        print(pg.evaluate("""() => {
          const b = document.getElementById('fullscreen-toggle-btn');
          const ids = [...document.querySelectorAll('.toolbar .icon-button')].map(e => e.id);
          return {存在: !!b, 图标: b ? b.querySelector('use').getAttribute('href') : null,
                  title: b ? b.title : null, toolbar按钮顺序: ids,
                  hasScript: [...document.querySelectorAll('script')].some(s => (s.src||'').includes('air-fullscreen'))};
        }"""))

        print("\n== ② 切主题时间线（浅 → 深）==")
        pg.evaluate("""() => {
            window.__tl = [];
            setInterval(() => {
              const cs = getComputedStyle(document.documentElement);
              const card = document.querySelector('.stat-card'), setc = document.querySelector('.setting-card');
              window.__tl.push({mix: cs.getPropertyValue('--air-mix').trim(),
                body: getComputedStyle(document.body).backgroundColor,
                card: card ? getComputedStyle(card).backgroundImage.slice(0, 34) : '',
                setc: setc ? getComputedStyle(setc).backgroundImage.slice(0, 34) : ''});
            }, 55);
        }""")
        pg.click("#theme-toggle-btn")
        time.sleep(1.4)
        tl = pg.evaluate("() => window.__tl")
        for s in tl[:14]:
            print("   mix=%-8s body=%-22s stat=%s | set=%s" % (s["mix"], s["body"], s["card"], s["setc"]))
        mids = [float(s["mix"]) for s in tl if s["mix"] not in ("", None) and 0.02 < float(s["mix"]) < 0.98]
        print("   → --air-mix 中间值帧数 %d；.stat-card 不同帧 %d；.setting-card 不同帧 %d"
              % (len(mids), len({s["card"] for s in tl}), len({s["setc"] for s in tl})))

        print("\n== ③ 各分页（深色）卡片是否走 color-mix ==")
        bad_total = 0
        for sec in SECTIONS:
            try:
                pg.evaluate("(s) => { const a = document.querySelector('.nav-menu a[data-section=\"' + s + '\"]'); if (a) a.click(); }", sec)
            except Exception:
                pass
            time.sleep(1.6)
            r = pg.evaluate("""(cls) => {
              const ok = [], bad = [];
              for (const c of cls) {
                const els = [...document.querySelectorAll('.' + c)];
                for (const e of els.slice(0, 3)) {
                  const img = getComputedStyle(e).backgroundImage;
                  if (img === 'none') continue;                    // 该元素本身没有渐变（纯色底），跳过
                  (img.includes('color(srgb') ? ok : bad).push(c + ':' + img.slice(0, 40));
                }
              }
              return {ok: [...new Set(ok)].length, bad: [...new Set(bad)]};
            }""", CLASSES)
            bad_total += len(r["bad"])
            print("   %-10s 走 color-mix 的元素样式 %2d 条；未走 %d 条 %s"
                  % (sec, r["ok"], len(r["bad"]), r["bad"][:2] if r["bad"] else ""))
        print("\n未走 color-mix 的样式合计：", bad_total, "（原设计里本就是纯色/专用色的元素会被算进来，属正常）")
        print("\n== JS 错误 ==")
        print("\n".join(errs) if errs else "  （无）")
        pg.screenshot(path=str(ROOT / ".tools/_device_dark_after.png"))
        b.close()


if __name__ == "__main__":
    main()
