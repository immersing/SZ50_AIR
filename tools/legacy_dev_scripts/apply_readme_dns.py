#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""README 同步：把 DNS 分流方案反映到当前状态的描述里（历史记录里过时的结论一并清掉）。"""
import io, os, shutil, sys

p = 'README.md'
s = io.open(p, encoding='utf-8', newline='').read()
NL = '\r\n' if '\r\n' in s[:200000] else '\n'
print('README newline =', repr(NL))

os.makedirs('.tools/backups', exist_ok=True)
shutil.copy(p, '.tools/backups/README.md.predns')


def sub(old, new, label):
    global s
    old_n = old.replace('\n', NL)
    new_n = new.replace('\n', NL)
    n = s.count(old_n)
    if n != 1:
        print('!! ABORT %s: anchor count = %d (expect 1)' % (label, n))
        sys.exit(1)
    s = s.replace(old_n, new_n, 1)
    print('   ok  %s' % label)


# A) 摘要行
sub(
    '更新日期：2026-09-25（末次更新：代理 DNS 劫持修复（客户端解析不再裸奔运营商明文）与全局代理模式 IPv6 快速拒止落地（消除假全局与真实 IPv6 直连暴露）；此前',
    '更新日期：2026-09-25（末次更新：DNS 上游改为内置 DNS 模块按域名分流 —— 国内域名本地直连解析、境外域名经隧道解析，消除境外域名被污染与解析器出口不一致；此前代理 DNS 劫持修复（客户端解析不再裸奔运营商明文）与全局代理模式 IPv6 快速拒止落地（消除假全局与真实 IPv6 直连暴露）；此前',
    '摘要行')

# B) 架构要点里的 DNS 劫持说明
sub(
    '劫持到 Xray `dns-in`（1054），由设备本地直连国内中立 DNS 解析',
    '劫持到 Xray `dns-in`（1054）后交给内置 DNS 模块，按域名分流上游：命中内置国内域名树的走 `223.5.5.5` 直连、其余经隧道到 `1.1.1.1`',
    '架构要点 DNS 行')

# C) 「DNS 劫持与中立解析」两条
sub(
    '   - 现在 `AIR_PROXY` 链首部（单设备代理开关之后、私网 `RETURN` 之前）劫持 UDP/TCP 53 至 Xray `dns-in`（`1054`），由设备本地直连国内中立 DNS（`223.5.5.5`）解析；客户端自行改 DNS 也会被拽回，杜绝绕过。\n'
    '   - 不经代理隧道解析的原因（实测）：本节点的 `VLESS + xtls-rprx-vision` 不承载 UDP 转发，经隧道的 DNS 解析 100% 超时（该上游已移除）。境外域名改由 Xray 的 TLS/HTTP 嗅探在代理端按域名重新解析（`destOverride`），污染结果不会被沿用。',
    '   - 现在 `AIR_PROXY` 链首部（单设备代理开关之后、私网 `RETURN` 之前）劫持 UDP/TCP 53 至 Xray `dns-in`（`1054`）；客户端自行改 DNS 也会被拽回，杜绝绕过。\n'
    '   - `dns-in` 收到的查询交给 Xray 内置 DNS 模块（`dns-out` 出站）按域名分流上游：命中内置国内域名树的域名只用 `223.5.5.5`（`skipFallback` 使其不进入兜底列表，**境外域名根本不会送给国内解析器**）；其余域名全部走 `1.1.1.1`，经路由规则 `ip 1.1.1.1/32 → proxy` 送进隧道。于是国内域名拿到真实国内 IP，境外域名不再被污染、解析器出口与网站出口一致。\n'
    '   - 非 A/AAAA 查询（TXT/MX 等）由 DNS 出站的 `nonIPQuery: skip` 放行，按 `dns-in` 的固定目标转发到境外解析器。\n'
    '   - ⚠️ DoH/DoT 在本设备不可用：设备缺少可校验的 CA 根证书链，Xray 报 `x509: certificate signed by unknown authority`；因此境外上游用明文 UDP（链路本身在隧道内加密）。',
    'DNS 劫持与分流')

# D) 源码表 proxy.go 描述
sub(
    'Xray 配置文件生成（含内置分流规则与 DNS 上游）',
    'Xray 配置文件生成（含内置分流规则、内置 DNS 模块分流与上游出站指定）',
    '源码表 proxy.go')

# E) 首条升级记录里过时的「隧道 DNS 上游不可用并移除」
sub(
    '至 Xray `dns-in`（1054），由设备本地直连国内中立 DNS 223.5.5.5。2. **IPv6 拒止落地**',
    '至 Xray `dns-in`（1054），由设备本地解析（域名分流为后续演进，见下方升级记录）。2. **IPv6 拒止落地**',
    '升级记录 DNS 劫持')

sub(
    '。3. **隧道 DNS 上游实测不可用并移除**：原设计的经隧道远端解析（1053 → 1.1.1.1）实测 100% 超时（该节点 VLESS + Vision 不承载 UDP 转发），已删除该入站与路由。4. **下发顺序与就绪校验**',
    '。3. **下发顺序与就绪校验**',
    '升级记录 删过时点')

sub(
    '已监听。5. **验收**：两种模式双向实测',
    '已监听。4. **验收**：两种模式双向实测',
    '升级记录 重编号')

# F) 历史章节里的实现描述与「移除」条目
sub(
    '- `proxy.go`：DNS 上游统一为 `dns-in`（1054 → 223.5.5.5，走 `direct` 出站）；`12345 / 1054 / 10808` 提为常量',
    '- `proxy.go`：DNS 劫持入口 `dns-in`（1054）入站定位；`12345 / 1054 / 10808` 提为常量',
    '历史章节 proxy.go')

sub(
    '\n- 移除原设计中的经隧道 DNS 上游（1053 → 1.1.1.1）：实测该节点 VLESS + xtls-rprx-vision 不承载 UDP 转发，经隧道解析 100% 超时。',
    '',
    '历史章节 删移除条目')

# G) 矩阵结论里的 DNS 泄露行
sub(
    '| **DNS 泄露** | 14 组**完全一致**：DNS 解析器回显',
    '| **DNS 泄露** | 修复前 14 组**完全一致**：解析器回显',
    '矩阵 DNS 前半')

sub(
    '，属架构性（节点不转发 UDP）。 |',
    '（当时 DNS 固定走本地直连，与开关无关）。**2026-09-25 晚已修复**：DNS 改为内置模块按域名分流，实测解析器回显由 `27.159.72.57` 变为 `198.41.238.13`（Cloudflare），境外域名不再被污染。 |',
    '矩阵 DNS 后半')

# H) 超级严格段落里那句
sub(
    'DNS 泄露与它无关（解析器固定走本地直连 `223.5.5.5`，见下方矩阵结论）。',
    'DNS 解析不受它影响（DNS 在 `nat PREROUTING` 即被劫持到 `1054`，包不经 FORWARD；境外域名解析经隧道，与 UDP 拦截链无关）。',
    '超级严格 DNS 句')

# I) 升级记录新增条目（插在最后一行记录之后）
new_row = ('| DNS 上游改为按域名分流 (2026-09-25) | 换机房后复测确认该节点已承载 UDP 转发'
           '（此前「不承载 UDP 转发」的结论作废），据此重做 DNS 上游。1. **分流规则**：新增 Xray 内置 DNS 模块'
           '（`dns` 配置块 + `dns-out` 出站），`dns-in`（1054）收到的查询改由它按域名选择上游 —— 命中内置国内域名树的域名'
           '只用 `223.5.5.5`（`skipFallback: true` 使其不进入兜底列表，境外域名不会被送给国内解析器），其余域名走 `1.1.1.1`；'
           '路由新增 `ip 1.1.1.1/32 → proxy`（经隧道）与 `ip 223.5.5.5/32 → direct`（直连）两条规则指定上游出站。'
           '2. **实测**：国内域名解析回真实国内 IP（baidu `183.2.172.177`、taobao `106.225.217.113`、bilibili `14.17.92.74`），'
           '耗时 40ms 级、缓存后 4ms；境外域名解析回正确 IP（google `142.251.157.119`、cloudflare `104.16.123.96`、'
           'github `140.82.116.3`）首次约 300ms、缓存后 2~9ms。3. **DNS 泄露修复**：解析器出口回显'
           '（`o-o.myaddr.l.google.com` TXT）由 `27.159.72.57`（中国电信）变为 `198.41.238.13`（Cloudflare），与网站出口一致。'
           '4. **非 A/AAAA 查询**由 DNS 出站的 `nonIPQuery: skip` 放行。5. ⚠️ DoH/DoT 在本设备不可用（缺 CA 根证书链，'
           'Xray 报 `x509: certificate signed by unknown authority`），境外上游用明文 UDP，链路本身在隧道内加密。 |')
sub(
    '\n\n## 备份与空间状态',
    '\n' + new_row + '\n\n## 备份与空间状态',
    '升级记录 新增条目')

with io.open(p, 'w', encoding='utf-8', newline='') as f:
    f.write(s)
print('\nREADME.md written, %d chars' % len(s))
