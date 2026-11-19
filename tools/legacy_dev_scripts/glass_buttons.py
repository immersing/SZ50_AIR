# -*- coding: utf-8 -*-
"""把「实底」按钮统一并入 air-consistency.css 的玻璃按钮名单"""
import io

P = 'ui/air-consistency.css'
s = io.open(P, encoding='utf-8', newline='').read()

OLD_MAIN = """.air-inner .btn,

.air-charge-btn-save,

.air-charge-btn,

.pwd-save,

.logout-btn,

.dialog-btn,

.radar-scan-btn,

.radar-tab-btn,

.btn-auto-switch,

.text-link {"""

NEW_MAIN = """.air-inner .btn,

.air-charge-btn-save,

.air-charge-btn,

.pwd-save,

.logout-btn,

.dialog-btn,

.radar-scan-btn,

.radar-tab-btn,

.btn-auto-switch,

.text-link,

/* 2026-09-27 用户要求「类似的按钮都搞透明」：这批原本是实底的（白底或实心蓝）
   一并纳入玻璃名单 —— 状态监测的刷新、代理页的测试/操作按钮、顶栏图标按钮、测速停止等。
   注意危险/警告语义色的按钮（删除红、强制下线黄）**故意不加**，保留它们的辨识度。 */

.monitor-shell button,

.share-dialog button,

#share-wifi,

.action-button,

.secondary-button,

.primary-button,

.icon-button,

.quiet-button,

.refresh-button,

#clean-unnoted,

#speed-stop {"""

assert s.count(OLD_MAIN) == 1, '主名单没匹配上'
s = s.replace(OLD_MAIN, NEW_MAIN)

OLD_HOVER = """.btn:hover,

.air-inner .btn:hover,

.air-charge-btn-save:hover,

.pwd-save:hover,

.logout-btn:hover,

.dialog-btn:hover,

.radar-scan-btn:hover,

.radar-tab-btn:hover,

.btn-auto-switch:hover {"""

NEW_HOVER = """.btn:hover,

.air-inner .btn:hover,

.air-charge-btn-save:hover,

.pwd-save:hover,

.logout-btn:hover,

.dialog-btn:hover,

.radar-scan-btn:hover,

.radar-tab-btn:hover,

.btn-auto-switch:hover,

.monitor-shell button:hover,

.share-dialog button:hover,

#share-wifi:hover,

.action-button:hover,

.secondary-button:hover,

.primary-button:hover,

.icon-button:hover,

.quiet-button:hover,

.refresh-button:hover,

#clean-unnoted:hover,

#speed-stop:hover {"""

assert s.count(OLD_HOVER) == 1, 'hover 名单没匹配上'
s = s.replace(OLD_HOVER, NEW_HOVER)

io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('air-consistency.css：玻璃按钮名单已扩充')

# 升版本号
P2 = 'ui/index.html'
s2 = io.open(P2, encoding='utf-8', newline='').read()
assert s2.count('air-consistency.css?v=1.7') == 1
io.open(P2, 'w', encoding='utf-8', newline='').write(s2.replace('air-consistency.css?v=1.7', 'air-consistency.css?v=1.8'))
print('air-consistency.css?v=1.7 → 1.8')
