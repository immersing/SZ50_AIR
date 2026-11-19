# -*- coding: utf-8 -*-
"""这一轮：
 ① 文字周围的白块 → 半透明
    · 流量页 .breakdown-card / .metric-col（『↓1.91 GiB ↑0.22 GiB 计:2.12 GiB』所在）
    · 电池页 .air-charge-tip（『启用智能保护规则…』所在）
 ② 折叠区「设备标识 / 更多参数」的对齐：被（JS 内联样式）设成 display:grid，summary 与内容变成并排两列
    → + 号跑到中间、展开内容居中且与上方不对齐。改成 block + summary 两端对齐 + 表格占满左对齐。
 ③ 把「SIM卡切换」和「网络模式切换」两个卡片合并成一个卡片。
"""
def load(p):
    raw = open(p, 'rb').read()
    return raw.decode('utf-8'), (b'\r\n' in raw)

def save(p, t, crlf):
    open(p, 'wb').write((t.replace('\n', '\r\n') if crlf else t).encode('utf-8'))

def rep(p, old, new, label):
    t, crlf = load(p)
    o = old.replace('\r\n', '\n'); nw = new.replace('\r\n', '\n')
    c = t.count(o)
    assert c == 1, '!! %s 匹配 %d 次：%r' % (p, c, o[:80])
    save(p, t.replace(o, nw, 1), crlf)
    back, _ = load(p)
    assert nw in back, '!! %s 回读失败' % p
    print('  ok  %-24s %s' % (p.replace('ui/', ''), label))

print('=== ① 文字周围的白块 → 半透明 ===')
import re as _re
for f, sel, val in [('ui/air-page-liuliang.css', r'\.breakdown-card\s*\{[^}]*?', 'rgba(255,255,255,.5)'),
                    ('ui/air-page-liuliang.css', r'\.metric-col\s*\{[^}]*?', 'rgba(255,255,255,.5)'),
                    ('ui/air-charge.css', r'\.air-charge-tip\s*\{[^}]*?', 'rgba(255,251,235,.6)')]:
    tt, crlf = load(f)
    tt2, n = _re.subn(sel + r'background:\s*(#ffffff|#fffbeb);', lambda m: m.group(0).replace(m.group(1), val), tt, count=1)
    assert n == 1, '!! %s %s 匹配 %d 次' % (f, sel, n)
    save(f, tt2, crlf)
    back, _ = load(f)
    assert val in back, '!! %s 回读失败' % f
    print('  ok  %-24s %s → %s' % (f.replace('ui/', ''), sel.split('\\')[0].replace('\\.','.'), val))

print()
print('=== ② 折叠区对齐 ===')
t, crlf = load('ui/air-ui.css')
add = ('\n/* 「设备标识 / 更多参数」折叠区：曾被设成 display:grid，summary 与内容被排成并排两列，\n'
       '   + 号跑到中间、展开内容居中且与上方不对齐。这里强制回块级、summary 两端对齐、表格占满。 */\n'
       '.device-details{display:block!important}\n'
       '.device-details>summary{display:flex!important;align-items:center;justify-content:space-between;width:100%!important}\n'
       '.device-details>.info-table{width:100%!important;text-align:left!important;margin:0!important}\n')
assert '.device-details{display:block!important}' not in t
t = t.rstrip('\n') + '\n' + add
save('ui/air-ui.css', t, crlf)
back, _ = load('ui/air-ui.css')
assert '.device-details{display:block!important}' in back
print('  ok  air-ui.css               折叠区改回块级 + 左对齐')

print()
print('=== ③ 合并 SIM卡切换 + 网络模式切换 ===')
t, crlf = load('ui/index.html')
i1 = t.find('id="switch-to-sim1"')
i2 = t.find('id="switch-to-4g"')
assert i1 > 0 and i2 > i1, '找不到按钮锚点'
start = t.rfind('<div class="setting-group">', 0, i1)
end = t.find('</div>', t.find('</div>', i2) + 6) + 6     # 跳过 button-group 的 </div> 与 setting-group 的 </div>
old = t[start:end]
assert 'SIM卡切换' in old and '网络模式切换' in old and 'switch-to-4g' in old, '范围不对:\n' + old[:300]
assert old.count('<div class="setting-group">') == 2 and old.count('</div>') == 4, 'div 数量不对: %d/%d' % (old.count('<div class="setting-group">'), old.count('</div>'))

merged = ('<div class="setting-group">'
          '<h2>SIM 卡与网络模式</h2>'
          '<div class="control-group"><span class="setting-label">SIM 卡切换：</span>'
          '<div class="button-group">'
          '<button class="btn btn-disabled" id="switch-to-sim1" disabled="">切换到SIM1</button>'
          '<button class="btn" id="switch-to-sim2">切换到SIM2</button>'
          '</div></div>'
          '<div class="control-group"><span class="setting-label">网络模式：</span>'
          '<div class="button-group">'
          '<button class="btn btn-disabled" id="switch-to-auto" disabled="">自动模式</button>'
          '<button class="btn" id="switch-to-5g">仅5G模式</button>'
          '<button class="btn" id="switch-to-4g">仅4G模式</button>'
          '</div></div>'
          '</div>')
t = t[:start] + merged + t[end:]
save('ui/index.html', t, crlf)
back, _ = load('ui/index.html')
assert back.count('id="switch-to-sim1"') == 1 and back.count('id="switch-to-4g"') == 1
assert back.count('id="switch-to-sim2"') == 1 and back.count('id="switch-to-auto"') == 1 and back.count('id="switch-to-5g"') == 1
assert 'SIM卡切换</h2>' not in back and '网络模式切换</h2>' not in back
# 确认 clashweb 段里现在只剩一个 setting-group（原来是两个）
seg_s = back.find('id="clashweb-section"'); seg_e = back.find('id="usbmodeweb-section"')
print('  ok  index.html               两个卡片已合并（clashweb 段 setting-group 数：%d）'
      % back[seg_s:seg_e].count('<div class="setting-group">'))

print()
print('=== 版本号 ===')
t = open('ui/index.html', encoding='utf-8').read()
for a, b in [('air-ui.css?v=2.32', 'air-ui.css?v=2.33'), ('air-charge.css?v=2.4', 'air-charge.css?v=2.5'),
             ('air-page-liuliang.css?v=1.9', 'air-page-liuliang.css?v=2.0')]:
    assert t.count(a) == 1, a
    t = t.replace(a, b, 1)
open('ui/index.html', 'w', encoding='utf-8').write(t)
print('  ok  index.html 版本号已升')
