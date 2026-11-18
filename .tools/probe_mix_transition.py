# -*- coding: utf-8 -*-
"""诊断：为什么 --air-mix 没有逐帧插值。"""
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent

with sync_playwright() as pw:
    b = pw.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": 800})
    pg.goto("http://127.0.0.1:8099/index.html", wait_until="load")
    time.sleep(0.6)

    print(pg.evaluate("""() => {
      const el = document.documentElement, cs = getComputedStyle(el);
      const out = {
        transitionProperty: cs.transitionProperty,
        transitionDuration: cs.transitionDuration,
        mix: cs.getPropertyValue('--air-mix').trim(),
        reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches,
        sheetCount: document.styleSheets.length,
      };
      try {
        CSS.registerProperty({ name: '--air-mix', syntax: '<number>', inherits: true, initialValue: 0 });
        out.reRegister = 'OK(描述一致或新注册)';
      } catch (e) { out.reRegister = e.name + ' / ' + e.message; }
      try {
        CSS.registerProperty({ name: '--probe-mix', syntax: '<number>', inherits: true, initialValue: 0 });
        out.probeRegister = 'OK';
      } catch (e) { out.probeRegister = e.name; }
      // 找到 air-dark.css 的样式表，看 @property 是否被解析进来
      for (const ss of document.styleSheets) {
        if ((ss.href || '').indexOf('air-dark.css') >= 0) {
          try {
            const rules = [...ss.cssRules];
            out.airDarkRules = rules.length;
            out.propertyRules = rules.filter(r => r.constructor.name === 'CSSPropertyRule')
                                      .map(r => r.name + ':' + r.syntax + '/' + r.inherits + '/' + r.initialValue);
            out.hasPropertyAtRule = rules.filter(r => r.cssText && r.cssText.startsWith('@property')).length;
          } catch (e) { out.airDarkErr = String(e); }
        }
      }
      return out;
    }"""))

    # 强制过渡实验：内联 transition + JS 改值
    print("\n-- 内联过渡实验（html 上 --air-mix 0 -> 1，1s 线性）--")
    pg.evaluate("""() => {
        const el = document.documentElement;
        el.style.setProperty('--air-mix', '0');
        el.style.transition = '--air-mix 1s linear';
        void el.offsetWidth;
        el.style.setProperty('--air-mix', '1');
    }""")
    for i in range(6):
        time.sleep(0.15)
        print("   ", pg.evaluate("() => getComputedStyle(document.documentElement).getPropertyValue('--air-mix').trim()"))

    print("\n-- 对照组：新注册的 --probe-mix（无 CSS 规则参与）--")
    pg.evaluate("""() => {
        const el = document.documentElement;
        el.style.setProperty('--probe-mix', '0');
        el.style.transition = '--probe-mix 1s linear';
        void el.offsetWidth;
        el.style.setProperty('--probe-mix', '1');
    }""")
    for i in range(4):
        time.sleep(0.15)
        print("   ", pg.evaluate("() => getComputedStyle(document.documentElement).getPropertyValue('--probe-mix').trim()"))
    b.close()
