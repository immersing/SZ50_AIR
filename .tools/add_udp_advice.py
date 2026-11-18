# -*- coding: utf-8 -*-
"""在「UDP 与 IPv6 策略」卡片最下方插入「场景建议」块（按行定位，精确锚点 + 断言）。
样式沿用电池设置页那条「电池寿命保护建议」小黄条（.air-charge-tip）的同款配方。"""
import io

BLOCK = '''      <div class="udp-policy-tip">
        <strong>💡 场景建议：</strong>
        <div class="udp-policy-tip-line"><strong>日常上网、看视频</strong>：开 <strong>IPv6 拒止</strong> 与 <strong>IPv6 UDP 拒止</strong>，其余关闭；双栈站点不会再用 IPv6 绕开代理，游戏与语音不受影响。</div>
        <div class="udp-policy-tip-line"><strong>联机游戏、语音通话</strong>：关闭 <strong>QUIC 收口</strong> 与 <strong>超级严格模式</strong>；这两项会把 UDP 一起拦掉。</div>
        <div class="udp-policy-tip-line"><strong>只求国内最快</strong>：四个开关全关；国内 HTTP/3、QUIC 与 IPv6 全部原生直连，代价是境外 UDP 也直连出网、绕过代理。</div>
        <div class="udp-policy-tip-line"><strong>最严隐私（防追踪）</strong>：四个开关全开；UDP 不再有绕过口子，代价是 WebRTC、语音、游戏不可用，并强制禁用排除名单。</div>
        <div class="udp-policy-tip-line">代理总开关关闭时，这四个开关都不生效（看卡片右上角状态栏）。</div>
      </div>
'''

p = 'ui/index.html'
with io.open(p, 'r', encoding='utf-8', newline='') as f:
    lines = f.readlines()

assert sum('udp-policy-tip' in l for l in lines) == 0, '已存在，勿重复插入'

i = next(k for k, l in enumerate(lines) if 'id="proxy-udp-strict"' in l)
# 该行之后第一个 </div> 即这一行开关的收尾
j = next(k for k in range(i + 1, len(lines)) if lines[k].strip() == '</div>')
assert lines[j - 1].strip() == '</label>', '锚点不符: ' + repr(lines[j - 1])
assert lines[j + 1].strip() == '' and lines[j + 2].strip() == '</div>', '尾部结构不符'

nl = '\r\n' if '\r\n' in ''.join(lines[:200]) else '\n'
lines[j + 1:j + 1] = [BLOCK.replace('\n', nl)]

with io.open(p, 'w', encoding='utf-8', newline='') as f:
    f.write(''.join(lines))

with io.open(p, 'r', encoding='utf-8', newline='') as f:
    s = f.read()
assert s.count('udp-policy-tip') == 6, 'div 出现次数应为 6（1 外层 + 5 行），实际 %d' % s.count('udp-policy-tip')
assert s.count('场景建议') == 1
# 卡片结构完整性：udp-policy-list 的收尾 </div> 仍在，行数应比插入前多 8
print('index.html 插入完成；片段预览：')
k = next(k for k, l in enumerate(s.split(nl)) if 'udp-policy-tip' in l)
for l in s.split(nl)[k - 1:k + 7]:
    print('   ', l.strip()[:96])
