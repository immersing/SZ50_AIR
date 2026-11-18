# -*- coding: utf-8 -*-
"""深色/浅色下逐元素核对：我接管的那些类是否真的走了 color-mix（--air-mix）规则。
   判定特征：computed backgroundImage 里含 `color(srgb`（color-mix 的求值写法）。
用法： py -3.13 .tools/verify_mix_coverage.py
"""
import time

from playwright.sync_api import sync_playwright

CLASSES = ["setting-card", "monitor-card", "device-card", "devices-overview", "limits-panel",
           "proxy-card", "air-charge-card", "air-charge-form-box", "air-charge-stat-item",
           "air-charge-field-row", "air-charge-stat", "stats-box", "setting-group", "parsed-details",
           "radar-analysis-box", "radar-ap-section", "mode-card", "metric-box", "metric-col",
           "chart-section", "traffic-card", "panel-box", "air-atc-card", "dialog",
           "breakdown-card", "breakdown-card-body", "setting-sub-row", "node-item",
           "radar-chart-container", "udp-policy-tip", "air-charge-tip", "speed-panel",
           "speed-card", "stat-box", "info-box", "proxy-node-list", "charge-card",
           "mode-active-setting", "mode-inactive-setting", "mode-card.active",
           "node-item.is-active", "air-atc-tab.is-active", "setting-card::before",
           "proxy-card::before", "air-charge-card::before"]

CHECK = """(classes) => {
  const bad = [], ok = [];
  const seen = new Set();
  for (const c of classes) {
    const isPseudo = c.includes('::');
    const base = '.' + (isPseudo ? c.split('::')[0] : c);
    const pe = isPseudo ? '::' + c.split('::')[1] : null;
    let els = [];
    try { els = document.querySelectorAll(base); } catch (e) { bad.push({sel: base, img: '', why: '选择器无效 ' + e.name}); continue; }
    let idx = 0;
    for (const el of els) {
      if (idx++ > 3) break;
      const cs = getComputedStyle(el, pe);
      const img = cs.backgroundImage;
      const key = c + '|' + img;
      if (seen.has(key)) continue;
      seen.add(key);
      const rec = { sel: c, img: img.slice(0, 90), bg: cs.backgroundColor };
      if (img === 'none') { rec.why = '背景为 none'; bad.push(rec); }
      else if (img.includes('color(srgb') || img.includes('oklab')) ok.push(rec);
      else bad.push(Object.assign(rec, { why: '不是 color-mix 求值结果' }));
    }
  }
  return { ok: ok.length, bad };
}"""

with sync_playwright() as pw:
    b = pw.chromium.launch()
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto("http://127.0.0.1:8099/index.html", wait_until="load")
    pg.evaluate("() => localStorage.setItem('air-theme','light')")
    pg.reload(wait_until="load")
    time.sleep(1.2)
    for mode in ("light", "dark"):
        pg.evaluate("(m) => { const h=document.documentElement; m==='dark' ? h.setAttribute('data-theme','dark') : h.removeAttribute('data-theme'); }", mode)
        time.sleep(2.6)
        r = pg.evaluate(CHECK, CLASSES)
        print("\n===== %s 态：走了 color-mix 的 %d 条；异常 %d 条 =====" % (mode, r["ok"], len(r["bad"])))
        for x in r["bad"]:
            print("   ✗ %-26s %-16s %s" % (x["sel"], x.get("why"), x["img"][:60]))
    b.close()
