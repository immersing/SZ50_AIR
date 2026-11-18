#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""README 同步：严格模式新增、UDP 全量拒止解耦、场景结构与实测。"""
import io, os, shutil, sys

P = 'README.md'
shutil.copy(P, '.tools/backups/README.md.prestrictmode')
with io.open(P, 'r', encoding='utf-8', newline='') as f:
    s = f.read()
NL = '\r\n' if '\r\n' in s[:200000] else '\n'


def sub(old, new, label, required=True):
    global s
    o, n = old.replace('\n', NL), new.replace('\n', NL)
    c = s.count(o)
    if c != 1:
        if required:
            print('!! ABORT %s: count=%d' % (label, c))
            sys.exit(1)
        print('   --  skip %s (count=%d)' % (label, c))
        return
    s = s.replace(o, n, 1)
    print('   ok  %s' % label)


# 1) 架构要点：五个 → 六个 + 严格模式说明
sub('- UDP 与 IPv6 策略（代理设置页五个独立开关，卡片右上角状态栏显示当前是否生效）：**DNS 隧道解析**',
    '- UDP 与 IPv6 策略（代理设置页六个开关，卡片右上角状态栏显示当前是否生效）：**DNS 隧道解析**',
    '架构要点 数量')
sub('**UDP 全量拒止** 拒止下游全部 UDP（WebRTC / 联机游戏 / QUIC 一并拦下，依赖 QUIC 收口，**开启时 IPv6 拒止 / IPv6 UDP 拒止 / QUIC 收口 / 启用排除名单四项被强制对齐并锁定不可更改，关闭UDP 全量拒止即解锁**），本地 DNS 与局域网互访不受影响',
    '**UDP 全量拒止** 拒止下游全部 UDP（WebRTC / 联机游戏 / QUIC 一并拦下，依赖 QUIC 收口）；**严格模式** 一键打开上述五项、切到全局代理并禁用排除名单，开启期间这七项全部锁定不可更改、关闭时逐项回滚为开启前的设置。本地 DNS 与局域网互访不受影响',
    '架构要点 描述')

# 2) 开关表：UDP 全量拒止行去掉联动 + 新增严格模式行
sub('客户端只能回退 TCP | 关（**依赖 QUIC 收口**：未开时置灰不可用） | 微信/QQ 语音、联机游戏等依赖 UDP 的功能会不可用；开启时会强制拉齐 QUIC 收口 / IPv6 拒止 / IPv6 UDP 拒止，并**禁用代理排除名单**，这一项连同上述三项一起**锁定置灰、不可更改**（接口层同样拒绝） |',
    '客户端只能回退 TCP | 关（**依赖 QUIC 收口**：未开时置灰不可用） | 微信/QQ 语音、联机游戏等依赖 UDP 的功能会不可用；它只依赖 QUIC 收口，不联动其它开关 |\n'
    '| **严格模式** | 一键拉满：打开上述五项（DNS 隧道解析 / IPv6 拒止 / IPv6 UDP 拒止 / QUIC 收口 / UDP 全量拒止），路由切到全局代理，并禁用排除名单 | 关 | 开启期间这七项全部**锁定不可更改**（前端置灰、接口层拒绝）；关闭时**逐项回滚**为开启前的设置 |',
    '开关表')

# 3) 接口字段清单
sub('| `/air-api/proxy/udp` | 更新 UDP 与 IPv6 策略；`quic_block` / `ipv6_reject` / `ipv6_udp_block` / `udp_strict` / `dns_tunnel` 五个字段可任选，全缺返回 400 |',
    '| `/air-api/proxy/udp` | 更新 UDP 与 IPv6 策略；`quic_block` / `ipv6_reject` / `ipv6_udp_block` / `udp_strict` / `dns_tunnel` / `strict_mode` 六个字段可任选，全缺返回 400 |',
    '接口字段清单')
sub('body 可单独或同时下发 `quic_block` / `ipv6_reject` / `ipv6_udp_block` / `udp_strict` / `dns_tunnel`（均可选，全缺返回 400）；`GET /air-api/proxy` 回显这五个开关',
    'body 可单独或同时下发 `quic_block` / `ipv6_reject` / `ipv6_udp_block` / `udp_strict` / `dns_tunnel` / `strict_mode`（均可选，全缺返回 400）；`GET /air-api/proxy` 回显这些开关',
    '接口说明')

# 4) 排除名单章节
sub('- **UDP 全量拒止开启期间该开关被强制关闭并锁定**（接口层拒绝重新启用、前端置灰不可点，见「UDP 全量拒止的依赖与强制联动」）；名单内容仍可编辑。',
    '- **严格模式开启期间该开关被强制关闭并锁定**（接口层拒绝重新启用、前端置灰不可点，见「严格模式：一键拉满并锁定」）；名单内容仍可编辑。',
    '排除名单章节')

# 5) §6 整段重写
old6_start = '#### 6. UDP 全量拒止的依赖与强制联动（2026-09-25 追加）'
idx = s.find(old6_start)
if idx < 0:
    print('!! ABORT: 未找到 §6 标题')
    sys.exit(1)
end_marker = '复跑脚本：`.tools/test_strict_lock.py`（样式核对 `.tools/check_lock_style.py`）。'
end_idx = s.find(end_marker, idx)
if end_idx < 0:
    print('!! ABORT: 未找到 §6 结尾')
    sys.exit(1)
end_idx += len(end_marker)

new6 = ('#### 6. 严格模式：一键拉满并锁定（`strict_mode`，2026-09-25 追加）\n'
        '\n'
        '- **一键拉满**（单次请求内原子完成）：`dns_tunnel` / `ipv6_reject` / `ipv6_udp_block` / `quic_block` / `udp_strict` 全部置为 true，'
        '`routing_mode` 切到 `global`（全局代理），并把代理排除名单**强制禁用**（名单内容保留不删）。\n'
        '- **原值快照与回滚**：开启前把这七项（含 `bypass_enabled` 与 `routing_mode`）的原值存入 `strict_backup`；'
        '显式关闭严格模式时**逐项回滚**到开启前的状态，随后清空快照。\n'
        '- 🔒 **锁定期**：严格模式开启期间，这七项**在前端锁定、在接口层也拒绝更改** ——\n'
        '  - 前端：`renderStatus()` 给五行加 `is-disabled` 并把 `<input>` 设 `disabled`，路由模式两张卡片（`.mode-card`）同样置灰且 `pointer-events: none`，'
        'change / click 事件另有 `strictModeLocked` 兜底；**严格模式自己那一行不锁**（否则无法关闭）。\n'
        '  - 接口层：`quic_block` / `ipv6_reject`（含 `null`）/ `ipv6_udp_block` / `dns_tunnel` / `udp_strict` 的关闭写入一律 `400`'
        '（`严格模式已开启，<项名>被锁定，不可更改`）；`POST /mode` 改回 `bypass_cn` 同样 `400`；`bypass_enabled=true` 同样 `400`；'
        '幂等写入锁定值仍返回 200。**唯一解锁方式是显式关闭严格模式本身**。\n'
        '  - 排除名单的**内容**仍可编辑（`bypass_list` 正常写入），只锁开关。\n'
        '- **UDP 全量拒止已解耦**：只保留对「QUIC 收口」的依赖（后者关闭时它在界面置灰、后端也会自动跟随关闭），不再联动或锁定其它任何开关。\n'
        '- ⚠️ 严格模式会改动路由配置与名单开关，因此**开/关会重启 Xray（数秒）**。\n'
        '- 实测链路（2026-09-25）：先手工关掉 `dns_tunnel` 制造非全开状态 → 开严格模式，回显 '
        '`dns_tunnel=T / quic=T / v6=T / v6udp=T / udp_strict=T / strict_mode=T`，`dns_tunnel` 被拉回 true；'
        '锁定期内 `dns_tunnel=false` / `quic_block=false` / `udp_strict=false` / `mode=bypass_cn` / `bypass_enabled=true` '
        '五种写入**全部 400**、设备状态逐字段不变；关闭严格模式后 `dns_tunnel` 精确回滚为快照里的 `false`。'
        '真机界面校验：五行与排除名单行 `is-disabled` + `input.disabled`，两张路由卡片置灰且 radio 禁用，严格模式自身行不锁，页面无 JS 报错。')

s = s[:idx] + new6 + s[end_idx:]
print('   ok  §6 整段重写')

# 6) 升级记录新增条目
row = ('| 严格模式（一键拉满并锁定）与 UDP 全量拒止解耦 (2026-09-25) | 1. **UDP 全量拒止解耦**：删掉它与其它开关的全部联动与锁定，'
       '只保留对「QUIC 收口」的依赖（后者关闭时置灰并自动跟随关闭）。2. **新增严格模式**（`strict_mode`，「UDP 与 IPv6 策略」卡片最下方的第六个开关）：'
       '开启时单次请求内原子拉满 `dns_tunnel` / `ipv6_reject` / `ipv6_udp_block` / `quic_block` / `udp_strict`，切 `routing_mode=global`，'
       '强制禁用排除名单；开启前把七项原值存入 `strict_backup`，显式关闭时逐项回滚并清空快照。3. **锁定期**：前端五行 + 排除名单行置灰禁用、'
       '路由模式两张卡片置灰且 `pointer-events:none`（严格模式自身不锁），接口层对五项开关的关闭写入、`mode=bypass_cn`、`bypass_enabled=true` '
       '一律 400，幂等写入仍 200。4. **实测**：从「手工关掉 dns_tunnel」的状态开严格模式 → 被拉回 true；锁定期内五种写入全 400 且状态不变；'
       '关闭后 `dns_tunnel` 精确回滚为 false。真机界面校验通过（无 JS 报错）。5. **场景建议**按新结构重写（最严隐私一档改为「直接开严格模式」）。 |')
sub('\n\n## 备份与空间状态', '\n' + row + '\n\n## 备份与空间状态', '升级记录新增条目')

with io.open(P, 'w', encoding='utf-8', newline='') as f:
    f.write(s)
print('README.md done')
