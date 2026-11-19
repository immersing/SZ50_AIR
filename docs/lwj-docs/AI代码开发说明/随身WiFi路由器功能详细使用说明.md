# 随身 Wi-Fi 路由器功能详细使用说明

> 文档类型：AI 代码开发说明
>
> 功能状态：基础 IPv4 路由器 MVP 已实现并提交，尚未在真实设备完整部署与验收
>
> 开发分支：`feature/router-function`
>
> 最后更新：2026-11-19
> 适用版本：包含 `router.go`、`/air-api/router` 和系统设置页路由卡片的版本

## 1. 功能说明

本功能把随身 Wi-Fi 后台从“透明代理热点管理”补充为基础 IPv4 路由器管理：

- 选择蜂窝接口作为 WAN；
- 将 `tether` 网桥作为 Wi-Fi/USB 客户端统一使用的 LAN；
- 设置 LAN 网关地址和 IPv4 网段；
- 设置 DHCP 地址池；
- 设置 DNS 网关监听地址；
- 设置 IPv4 转发和 NAT；
- 查看当前接口地址、DHCP/DNS 状态、转发规则和错误；
- 保存配置到设备；
- 应用配置并在失败时尝试恢复旧配置；
- 回滚到上一次备份配置。

本功能不是完整家用路由器。当前版本不提供端口转发、静态租约、访客网络、VLAN、多 WAN、PPPoE、IPv6 RA/DHCPv6 或完整防火墙页面。

---

## 2. 当前完成范围

### 2.1 已实现

| 能力 | 实现状态 |
|---|---|
| IPv4 转发开关 | 已实现 |
| LAN 到 WAN FORWARD 规则 | 已实现 |
| WAN 回包 ESTABLISHED/RELATED 放行 | 已实现 |
| LAN 地址设置到网桥接口 | 已实现 |
| WAN 出口 MASQUERADE | 已实现 |
| 配置持久化到 `router.json` | 已实现 |
| 上一份配置备份到 `router.json.bak` | 已实现 |
| 配置校验 | 已实现 |
| 应用失败恢复旧配置 | 已实现 |
| DHCP 地址池配置生成 | 已实现，可复用或启动 dnsmasq |
| DNS 网关监听配置生成 | 已实现，可复用或启动 dnsmasq |
| DHCP 租约读取 | 已实现，对常见租约文件做读取 |
| 路由状态和诊断 API | 已实现 |
| 管理员与访客权限区分 | 已实现 |
| 系统设置页状态卡片 | 已实现 |

### 2.2 已验证

- Go 全量单元测试通过。
- Linux ARM64 静态交叉构建通过。
- 路由配置校验测试通过。
- 配置原子写入与备份测试通过。
- API 错误响应、租约接口和访客写操作测试通过。
- 缓存差异格式检查通过。

### 2.3 尚未通过真实设备验收

- 多客户端 Wi-Fi/DHCP 接入；
- USB 设备 DHCP 接入；
- 热点重启和设备冷启动恢复；
- LAN 地址热切换；
- dnsmasq 与 ConnMan 共存；
- DHCP 租约续期；
- 透明代理与普通 NAT 同时运行；
- WAN 地址变化或重新拨号；
- 24 小时稳定性；
- 真实设备规则重复应用和回滚。

这些项目必须在设备上实测后才能标记为完成。

---

## 3. 数据和网络架构

### 3.1 当前逻辑拓扑

```text
蜂窝网络
  |
  v
WAN：sipa_eth0
  |
  | IPv4 转发
  | NAT/MASQUERADE
  v
LAN 网桥：tether
  |-- 192.168.0.1/24
  |-- wlan0（Wi-Fi 客户端）
  |-- sipa_usb0/usb0（USB 客户端）
  |
  v
DHCP/DNS：dnsmasq 或现有 ConnMan 能力
```

默认配置：

| 项目 | 默认值 |
|---|---|
| 路由模式 | `router` |
| WAN 接口 | `sipa_eth0` |
| LAN 网桥 | `tether` |
| LAN 地址 | `192.168.0.1` |
| LAN 前缀 | `24` |
| IPv4 转发 | 开启 |
| NAT | 开启 |
| DHCP | 开启 |
| DHCP 起始地址 | `192.168.0.100` |
| DHCP 结束地址 | `192.168.0.200` |
| DHCP 租期 | `86400` 秒 |
| DNS | 开启 |
| DNS 监听地址 | `192.168.0.1:53` |

默认值不是设备实测成果。首次在真实设备上应用前，必须核对实际接口名、网桥名、地址和现有 DHCP/DNS 服务。

### 3.2 配置持久化

设备端配置文件：

```text
/home/root/admin-auth/router.json
/home/root/admin-auth/router.json.bak
/home/root/admin-auth/dnsmasq-router.conf
```

行为：

1. `router.json` 保存目标配置；
2. 写入新配置前先写临时文件；
3. 临时文件同步到磁盘后原子替换；
4. 替换前旧配置复制为 `router.json.bak`；
5. 网关重启时读取 `router.json`；
6. 配置格式或校验失败时保留错误并尝试安全默认状态。

配置文件权限为 `0600`。

---

## 4. 管理员如何使用

### 4.1 打开路由设置

1. 使用管理员账号登录后台。
2. 进入“系统设置”。
3. 找到“IPv4 路由与 NAT”卡片。

访客登录时：

- 可以查看路由状态；
- 不会显示或允许保存配置；
- 不会允许回滚；
- 手工调用写接口也会返回 403。

### 4.2 查看状态

页面卡片会显示：

- 配置是否已应用；
- IPv4 转发是否开启；
- WAN 接口和地址；
- LAN 网桥和地址；
- DHCP/DNS 是否运行；
- 规则是否存在；
- 最近一次错误；
- DHCP 租约摘要；
- 当前警告。

如果接口不存在、DHCP 未运行或 DNS 未运行，页面会显示“读取失败”或警告；不会将未知状态伪装成正常。

### 4.3 修改 WAN 和 LAN

填写：

- WAN 接口；
- LAN/网桥接口；
- LAN 地址；
- LAN 前缀长度；
- DHCP 起始地址；
- DHCP 结束地址。

填写示例：

```json
{
  "wan_interface": "sipa_eth0",
  "lan_interface": "tether",
  "lan_address": "192.168.0.1",
  "lan_prefix": 24,
  "dhcp_start": "192.168.0.100",
  "dhcp_end": "192.168.0.200"
}
```

限制：

- LAN 地址必须是有效 IPv4；
- 前缀长度必须为 `1～30`；
- DHCP 地址池必须位于 LAN 网段；
- 地址池不能包含网关地址；
- DHCP 起始地址不能大于结束地址；
- DHCP 租期必须为 `60～604800` 秒；
- 接口名不能包含空格、分号、管道符或换行；
- DNS 监听地址必须是“LAN 地址:53”。

### 4.4 配置 NAT

启用“启用 NAT”后：

- 在 `nat POSTROUTING` 添加 LAN 网段到 WAN 接口的 MASQUERADE；
- 在 `filter FORWARD` 放行 LAN 到 WAN；
- 放行 WAN 回来的已建立连接。

关闭 NAT 时：

- 不会添加 MASQUERADE；
- IPv4 转发可仍处于开启状态；
- 但使用结果取决于蜂窝网络是否能识别 LAN 网段；
- 页面不会声明 NAT 关闭后一定可以上网。

关闭 IPv4 转发时：

- `/proc/sys/net/ipv4/ip_forward` 写为 `0`；
- 后续客户端通常无法跨 LAN/WAN 转发；
- 页面和诊断接口会显示实际状态。

### 4.5 配置 DHCP

启用 DHCP 后，系统会尝试：

1. 检查 `connmand`；
2. 查找设备上的 `dnsmasq`；
3. 棩查现有 DHCP/DNS 服务；
4. 如果存在 dnsmasq，生成 `dnsmasq-router.conf`；
5. 已有 dnsmasq 时发送 `SIGHUP`；
6. 没有 dnsmasq 时启动独立 dnsmasq；
7. 如果设备没有 dnsmasq，则保留现有服务，不启动第二套服务。

地址池配置示例：

```json
{
  "dhcp_enabled": true,
  "dhcp_start": "192.168.0.100",
  "dhcp_end": "192.168.0.200",
  "dhcp_lease_seconds": 86400
}
```

禁用 DHCP 不会自动清理已有第三方 DHCP 服务；功能会只停止本模块的目标配置，并在状态中提示服务是否运行。

### 4.6 配置 DNS

启用 DNS 后：

- dnsmasq 可监听网关地址；
- 下游常见访问可由网关返回或转发 DNS；
- 默认上游可配置为 `223.5.5.5` 和 `119.29.29.29`；
- IPv4/IPv6 双栈策略仍受现有透明代理规则影响；
- DNS 功能与代理 DNS 劫持规则必须一起检查。

不要在代理开启后只修改本路由 DNS 配置而不验证：

- IPv4 UDP/TCP 53；
- IPv6 53；
- 国内域名；
- 境外域名；
- 透明代理的本地 1054 DNS 入站；
- iptables/ip6tables NAT PREROUTING 规则顺序。

### 4.7 应用配置

点击“应用路由配置”后：

1. 网关校验 JSON；
2. 校验接口和地址池；
3. 设置 LAN 地址；
4. 检查/生成 DHCP/DNS 配置；
5. 设置 IPv4 转发；
6. 清理本模块旧路由规则；
7. 创建或挂载 `AIR_ROUTER` 链；
8. 添加 NAT；
9. 原子保存 `router.json`；
10. 成功后更新实际状态。

应用失败时：

- 页面显示具体错误；
- 网关尝试恢复旧配置；
- 有恢复成功或失败都会写入状态；
- 不允许页面把失败显示成成功。

### 4.8 回滚配置

点击“回滚上次配置”后：

1. 网关读取 `router.json.bak`；
2. 校验备份；
3. 清理当前本模块规则；
4. 应用备份配置；
5. 更新状态。

没有备份时，接口返回明确错误：

```json
{
  "ok": false,
  "code": "router_rollback_failed",
  "error": "没有可用的路由配置备份"
}
```

回滚只恢复路由模块负责的配置和规则，不会清理代理、认证、流量限制或原厂网络脚本。

---

## 5. API 使用说明

所有 `/air-api/router*` 请求经过现有认证网关。

### 5.1 管理员和访客权限

| 操作 | 管理员 | 访客 |
|---|---|---|
| GET 路由状态 | 可用 | 可用 |
| GET DHCP 租约 | 可用 | 可用 |
| GET 诊断 | 可用 | 可用 |
| PUT 路由配置 | 可用 | 403 |
| POST 路由配置 | 可用 | 403 |
| POST 回滚 | 可用 | 403 |

访客权限由网关统一拦截，路由 handler 不应自行绕过认证。

### 5.2 查询路由状态

请求：

```http
GET /air-api/router
```

成功响应：

```json
{
  "config": {
    "version": 1,
    "mode": "router",
    "wan_interface": "sipa_eth0",
    "lan_interface": "tether",
    "lan_address": "192.168.0.1",
    "lan_prefix": 24,
    "nat_enabled": true,
    "ipv4_forward": true,
    "dhcp_enabled": true,
    "dhcp_start": "192.168.0.100",
    "dhcp_end": "192.168.0.200",
    "dhcp_lease_seconds": 86400,
    "dns_enabled": true,
    "dns_listen": "192.168.0.1:53",
    "proxy_enabled": false
  },
  "applied": true,
  "ipv4_forward": true,
  "wan_interface": "sipa_eth0",
  "lan_interface": "tether",
  "wan_present": true,
  "lan_present": true,
  "wan_addresses": ["10.1.2.3/24"],
  "lan_addresses": ["192.168.0.1/24"],
  "rules_present": true,
  "dhcp_running": true,
  "dns_running": true,
  "leases": [],
  "applied_at": "2026-11-19T15:00:00+08:00",
  "warnings": []
}
```

如果接口或配置仍在初始化中，字段不会因为未知状态被填成成功值。

### 5.3 应用路由配置

请求：

```http
PUT /air-api/router
Content-Type: application/json
```

请求体：

```json
{
  "version": 1,
  "mode": "router",
  "wan_interface": "sipa_eth0",
  "lan_interface": "tether",
  "lan_address": "192.168.0.1",
  "lan_prefix": 24,
  "nat_enabled": true,
  "ipv4_forward": true,
  "dhcp_enabled": true,
  "dhcp_start": "192.168.0.100",
  "dhcp_end": "192.168.0.200",
  "dhcp_lease_seconds": 86400,
  "dns_enabled": true,
  "dns_listen": "192.168.0.1:53",
  "proxy_enabled": false
}
```

成功响应：

```json
{
  "ok": true,
  "applied": true,
  "timestamp": 1763530000
}
```

失败响应：

```json
{
  "ok": false,
  "code": "router_apply_failed",
  "error": "DHCP 地址池必须位于 LAN 网段内"
}
```

常见错误码：

| 错误码 | 含义 |
|---|---|
| `router_invalid_json` | 请求不是有效 JSON |
| `router_apply_failed` | 校验或应用失败 |
| `router_rollback_failed` | 备份不存在、无效或应用失败 |
| `router_method_not_allowed` | HTTP 方法不允许 |

### 5.4 查询 DHCP 租约

请求：

```http
GET /air-api/router/dhcp/leases
```

响应：

```json
{
  "ok": true,
  "dhcp_running": true,
  "leases": [
    {
      "ip": "192.168.0.100",
      "mac": "aa:bb:cc:dd:ee:ff",
      "hostname": "phone",
      "expires": 1763533600
    }
  ]
}
```

租约读取仅依赖设备上的常见租约文件，不保证所有 DHCP 服务格式都能识别。

### 5.5 回滚

请求：

```http
POST /air-api/router/rollback
```

成功响应：

```json
{
  "ok": true,
  "applied": true
}
```

### 5.6 诊断

请求：

```http
GET /air-api/router/diagnostics
```

返回：

- 当前路由状态；
- `/proc/sys/net/ipv4/ip_forward`；
- `iptables -S` 全量规则；
- 最近一次路由错误。

诊断接口可能输出网络配置，部署和日志不应公开外网或截图中展示真实私网细节。

---

## 6. 使用透明代理时的注意事项

基础路由和透明代理是两套独立功能，但共享网络设备：

| 功能 | 主要资源 |
|---|---|
| 基础路由 | IPv4 forward、`AIR_ROUTER`、MASQUERADE |
| 透明代理 | `AIR_PROXY`、`AIR_PROXY6`、DNS 1054、Xray |
| 限速统计 | tc qdisc/class、ifb0 |
| 热点 | ConnMan、tether、wlan0 |
| 管理入口 | start.sh、认证端口重定向 |

代理开启时：

- 必须保留基础路由的 MASQUERADE；
- 必须保留 LAN 到 WAN FORWARD；
- 代理链不能清空路由链；
- 路由链不能清空代理链；
- 代理和路由都不能清空认证重定向链；
- 透明代理重启后重新读取基础路由状态；
- DNS 劫持必须排除私网或按现有规则正确命中。

代理关闭时：

- 普通 NAT 应仍可上网；
- DNS 不应继续依赖代理的 1054 入站；
- IPv6 策略应恢复原有语义；
- 直连和代理流量统计应重新核对。

---

## 7. 部署和构建

### 7.1 PC 测试

在项目根目录：

```powershell
.\admin-auth\build.ps1
```

该脚本会：

1. 从 `admin-auth/src` 执行 Go 单元测试；
2. 编译 Windows 测试目标；
3. 编译 Linux ARM64 网关；
4. 输出到 `admin-auth/dist/admin-gateway`。

只运行测试：

```powershell
Set-Location .\admin-auth\src
$env:GO111MODULE = "off"
go test .
```

### 7.2 真机部署前检查

部署前保存：

- `admin-gateway`；
- `router.json`；
- `router.json.bak`；
- `dnsmasq-router.conf`；
- `start.sh`；
- `supervise.sh`；
- `iptables-save`；
- `ip6tables-save`；
- `ip route`；
- `brctl show`；
- 网关日志。

部署时注意：

- 不使用未核对的 `killall`；
- 不直接覆盖唯一二进制而不备份；
- 不在手机无法通过 USB/WAN维护时做不可回滚切换；
- 不修改真实凭据；
- 不把部署脚本和运行时配置一起提交。

### 7.3 推荐部署顺序

1. 在 PC 完成测试和构建；
2. 部署前保存设备规则和配置；
3. 推送二进制；
4. 推送前端资源；
5. 重启网关；
6. 查询 `/air-api/router`；
7. 确认接口和规则；
8. 使用 Wi-Fi 客户端验证 DHCP；
9. 验证代理关闭和代理开启；
10. 验证重启恢复；
11. 失败立即回滚。

---

## 8. 诊断命令

以下命令用于设备端排查，不是替代页面或配置 API 的写入入口。

```sh
ip -br addr
ip route
cat /proc/sys/net/ipv4/ip_forward
brctl show
iptables-save
ip6tables-save
ps
pidof dnsmasq
pidof connmand
pidof admin-gateway
cat /home/root/admin-auth/router.json
cat /home/root/admin-auth/router.json.bak
cat /home/root/admin-auth/dnsmasq-router.conf
```

如果路由卡片显示规则不存在：

```sh
iptables -w 10 -S AIR_ROUTER
iptables -w 10 -t nat -S POSTROUTING
iptables -w 10 -S FORWARD
```

如果热点客户端无法上网：

```sh
ip link show tether
ip link show wlan0
ip link show sipa_usb0
brctl show tether
ip neigh show dev tether
pidof dnsmasq
cat /proc/sys/net/ipv4/ip_forward
```

如果代理关闭后无法上网：

```sh
iptables -w 10 -t nat -S POSTROUTING
iptables -w 10 -S FORWARD
ip route
```

不要直接执行未知来源的 shell 拼接命令。所有接口名、地址池和端口配置都应先经过后台校验。

---

## 9. 异常处理

### 9.1 页面显示未应用

检查：

- `router.json` 是否存在；
- JSON 是否损坏；
- LAN/WAN 接口是否存在；
- DHCP 地址池是否位于 LAN 网段；
- `iptables` 是否存在锁竞争；
- `/proc/sys/net/ipv4/ip_forward` 是否可写；
- 网关日志中的 `last_error`。

### 9.2 DHCP 不分配地址

检查：

- tether 网桥是否存在；
- LAN 地址是否已配置；
- dnsmasq 或 ConnMan DHCP 是否运行；
- 客户端是否连接到 wlan0；
- wlan0 是否加入 tether；
- DHCP 租约文件是否存在；
- 是否存在原厂 DHCP 服务冲突。

### 9.3 DNS 不解析

检查：

- dnsmasq 是否运行；
- DNS 是否监听 LAN 地址；
- DHCP 是否下发网关地址；
- 代理是否劫持了 53；
- ip6tables 是否意外拒止 DNS；
- 上游 223.5.5.5/119.29.29.29 是否可达；
- 浏览器或系统是否仍缓存旧 DNS。

### 9.4 NAT 生效但代理异常

检查：

- `AIR_ROUTER` 和 `AIR_PROXY` 是否同时存在；
- `MASQUERADE` 是否正确；
- `FORWARD` 插入顺序；
- Xray 是否运行；
- DNS 1054 是否监听；
- Xray 节点是否支持当前 UDP/DNS 策略；
- 是否发生国内流量统计误计。

### 9.5 应用失败并提示旧配置恢复失败

立即停止继续切换：

1. 保存 `router.json`、备份、规则快照和日志；
2. 查询 `ip route`、接口状态和网关进程；
3. 用原厂或已知可用配置恢复；
4. 回滚网关二进制；
5. 重启网关或设备；
6. 重新验证客户端上网。

不要只执行 `iptables -F` 清空整张表，这会破坏认证重定向、代理和原厂规则。

---

## 10. 验收清单

管理员功能验收：

- [ ] 管理员能查看路由状态；
- [ ] 管理员能保存和应用配置；
- [ ] 管理员能回滚配置；
- [ ] 访客只能查看状态；
- [ ] 访客修改配置返回 403；
- [ ] 配置错误返回稳定错误码；
- [ ] 无备份时回滚返回明确错误；
- [ ] 应用失败尝试恢复旧配置；
- [ ] 配置重启后不丢失。

网络验收：

- [ ] `sipa_eth0` 可识别为 WAN；
- [ ] `tether` 可识别为 LAN；
- [ ] Wi-Fi 客户端能获得 DHCP 地址；
- [ ] USB 客户端能获得 DHCP 地址；
- [ ] 客户端能访问网关；
- [ ] NAT 后可访问蜂窝 WAN；
- [ ] WAN 回包正常；
- [ ] 代理关闭后普通 NAT 可上网；
- [ ] 代理开启后代理与直连分流正常；
- [ ] IPv6 不因 DNS 或拒止策略出现超时；
- [ ] 热点重启、WAN 重连和设备冷启动可恢复；
- [ ] 重复应用不会重复规则；
- [ ] 回滚不会清空代理或认证链。

稳定性验收：

- [ ] 配置命令无长时间死锁；
- [ ] 不创建重复 dnsmasq；
- [ ] 网关进程无内存持续增长；
- [ ] 24 小时运行无规则泄漏；
- [ ] 规则更新后原有代理仍可用；
- [ ] 日志不含真实密码或订阅信息；
- [ ] 部署失败可回退。

---

## 11. 已知限制

以下能力明确不在当前 MVP：

- 端口转发；
- DMZ；
- 静态 DHCP 租约；
- DHCP 选项编辑；
- 多 DNS 上游自定义；
- DNS 缓存指标；
- IPv6 RA；
- DHCPv6；
- NAT66；
- VLAN；
- 访客网络；
- 多 WAN；
- PPPOE；
- UPnP；
- 动态路由协议；
- 高级 QoS；
- 防火墙页面化管理；
- 云端远程管理；
- 配置导入导出。

此外，当前启动链不保证路由功能在任何冷启动顺序下都已实际恢复。`start.sh`、`supervise.sh`、ConnMan、原厂 DHCP/DNS 和路由模块之间仍需真机联调。

---

## 12. 每个新功能的文档要求

以后开发任何新功能时，必须在 `docs/lwj-docs/AI代码开发说明/` 中新增一篇 Markdown 文档，不能只更新总计划或提交消息。

每篇文档至少包含：

1. 功能说明；
2. 完成范围；
3. 已实现、已验证、待实测的区分；
4. 架构和数据流；
5. 配置文件和持久化；
6. 用户操作步骤；
7. API 或界面入口；
8. 权限和安全边界；
9. 构建和部署步骤；
10. 验收命令；
11. 异常和回滚；
12. 已知限制；
13. 不得伪装为实测的边界说明。

文档模板应使用：

```markdown
# <功能名称>详细使用说明

> 文档类型：AI 代码开发说明
> 功能状态：已实现/开发中/待设计
> 开发分支：
> 最后更新：

## 1. 功能说明
## 2. 完成范围
### 2.1 已实现
### 2.2 已验证
### 2.3 待实测
## 3. 架构和数据流
## 4. 用户操作
## 5. API 或界面
## 6. 配置和持久化
## 7. 部署和构建
## 8. 诊断命令
## 9. 异常和回滚
## 10. 验收清单
## 11. 已知限制
```

文档不能把“单元测试通过”写成“真机可用”，也不能把“配置目标”写成“实测状态”。只有完成真实设备验证后，才移动到已验证部分。
