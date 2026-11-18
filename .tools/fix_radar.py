# -*- coding: utf-8 -*-
"""修复「频谱图四不像」+ 恢复被通配符破坏的布局
上个终端在内联时加了 4 行通配符规则：
  [class*="radar"] / [class*="cards"] / [class*="-row"] ... {width:100%!important;max-width:none!important}
  → 命中图表区里每一个按钮、标签、明细行，全部拉满宽度（用户："按钮很宽很丑""明细显示不完""四不像"）
  [id*="chart-container"]{min-height:190px!important}
  → 折线图容器被撑到 190px，曲线只占 117px（用户："折线图下方空白太多"）
本脚本：删掉通配符，换成按卡片精确指定；删掉 min-height 强制；并回滚我上一轮改错的单列布局。
"""
import sys

def load(p):
    raw = open(p, 'rb').read()
    return raw.decode('utf-8'), (b'\r\n' in raw)

def save(p, t, crlf):
    d = t.replace('\n', '\r\n') if crlf else t
    open(p, 'wb').write(d.encode('utf-8'))

def rep(p, old, new, label=''):
    t, crlf = load(p)
    old = old.replace('\r\n', '\n'); new = new.replace('\r\n', '\n')
    n = t.count(old)
    assert n == 1, '!! %s  匹配 %d 次（期望 1）' % (p, n)
    t = t.replace(old, new, 1)
    save(p, t, crlf)
    back = open(p, 'rb').read().decode('utf-8').replace('\r\n', '\n')
    assert new in back and back.count(new) == 1, '!! %s 回读失败' % p
    print('  ok  %-26s %s' % (p.replace('ui/', ''), label))

PAGES = [
    ('ui/air-page-sim.css',      'sim',      '.sim-shell',      '.stats-box.sim-speed-box',        '#clashweb-section',   '网速折线图卡片整行'),
    ('ui/air-page-wifi.css',     'wifi',     '.wifi-shell',     '.wifi-radar-card',                '#usbmodeweb-section', '信道雷达与频域图谱卡片整行'),
    ('ui/air-page-liuliang.css', 'liuliang', '.liuliang-shell', None,                              '#tfcweb-section',     '两个图表保持并列'),
]

for path, page, shell, rowcard, sec, note in PAGES:
    old = ('/* 内联到主界面后：宽度交给主界面；关键图表独占一行 */\n'
           '%s{max-width:none!important;width:100%%!important}\n'
           '[class*="-shell"],[class*="-grid"],[class*="cards"],[class*="-row"]{max-width:none!important}\n'
           '[id*="speed-chart"],[class*="speed-chart"],[id*="radar"],[class*="radar"],[class*="spectrum"],[class*="-map"]{grid-column:1/-1 !important;width:100%%!important;max-width:none!important}\n'
           '[id*="chart-container"],[class*="chart-container"]{min-height:190px!important}\n'
           '\n'
           '/* 布局统一（2026-09-23）：卡片铺满主内容区、每张独占一行。\n'
           '   原来被 .air-inner .container 的 1120px + 两列网格压住，2K 屏下卡片只占主内容区约四分之一宽。 */\n'
           '%s .container{max-width:1340px;grid-template-columns:minmax(0,1fr)}\n') % (shell, sec)

    new = ('/* 内联到主界面后：只让 shell 铺满主内容区，图表卡片按名字精确跨列。\n'
           '   ⚠️ 切勿再用 [class*="radar"] / [class*="cards"] / [class*="-row"] 这类通配符：\n'
           '   它们会命中图表区里的每一个按钮、标签、明细行（radar-tab-btn / radar-scan-btn /\n'
           '   radar-ap-item / radar-ap-crypto-tag …），把内部元素全部强制成 width:100%%，\n'
           '   表现为"按钮被拉得很宽很丑、周围 Wi-Fi 明细一行显示不完、频谱图四不像"。\n'
           '   同时也别给 [id*="chart-container"] 强加 min-height（会让曲线下方留一大片空白）。 */\n'
           '%s{max-width:none;width:100%%}\n') % shell
    if rowcard:
        new += '%s{grid-column:1/-1}   /* %s */\n' % (rowcard, note)
    else:
        new += '/* %s：不加 grid-column，保持原来的两列并列 */\n' % note

    rep(path, old, new, '通配符 → 精确规则（%s）' % page)

print()
print('=== 版本号（击穿缓存） ===')
rep('ui/index.html', 'air-page-sim.css?v=1.3', 'air-page-sim.css?v=1.4', 'sim.css 1.3→1.4')
rep('ui/index.html', 'air-page-wifi.css?v=1.3', 'air-page-wifi.css?v=1.4', 'wifi.css 1.3→1.4')
rep('ui/index.html', 'air-page-liuliang.css?v=1.3', 'air-page-liuliang.css?v=1.4', 'liuliang.css 1.3→1.4')
print('\n完成')
