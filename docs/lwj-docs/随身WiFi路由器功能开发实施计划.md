# SZ50-AIR 随身 Wi-Fi 路由器功能开发实施计划

> 文档状态：设计计划，尚未开始实现
>
> 目标分支：`feature/router-function`
>
> 编写日期：2026-11-19
>
> 适用项目：`SZ50_AIR-new`
> 开发流程依据：[可复用代码开发工作流.md](./可复用代码开发工作流.md) 与 [Codex_Development_Guide.md](./Codex_Development_Guide.md)

---

## 1. 文档目的

本计划用于把当前“随身 Wi-Fi 热点 + 透明代理 + 设备管理后台”逐步扩展为可配置、可持久化、可恢复的基础路由器。

本计划不要求一次实现所有家用路由器能力，而是将工作拆成可以独立设计、实现、测试、部署和回滚的模块。每个模块都必须形成：

```text
现状核对
  -> 设计文档
  -> 人工确认边界
  -> 最小实现
  -> Go 单元测试
  -> 设备联调
  -> 异常/恢复测试
  -> 测试证据和 worklog
  -> 独立 Git 提交
```

不能把“PC 编译通过”或“页面能显示”视为路由器功能完成。网络配置、内核转发、DHCP/DNS、热点、透明代理和设备重启后的恢复都必须在真实设备上验证。

---

## 2. 当前基线和可复用能力

### 2.1 当前运行形态

当前设备已经具备部分路由器底层能力：

```text
蜂窝 WAN（sipa_eth0）
        |
        v
     connmand
        |
        +--> tether 网桥 --> wlan0（Wi-Fi 客户端）
        |                 --> sipa_usb0 / usb0（USB 客户端）
        |
        +--> iptables NAT / 端口重定向
        +--> Xray 透明代理
        +--> tc 客户端限速和流量统计
```

现有代码和脚本已经处理：

- ConnMan、Wi-Fi 驱动和热点自愈；
- `tether` 网桥上的 Wi-Fi/USB 客户端；
- IPv4 NAT、端口重定向和网关保护；
- TCP 透明代理、DNS 劫持、IPv6/UDP/QUIC 策略；
- 客户端发现、备注、限速、配额和流量统计；
- 认证网关、管理员和访客只读权限；
- 设备端启动、守护、部署和回滚。

### 2.2 现有关键文件

| 文件 | 当前职责 | 本计划中的处理 |
|---|---|---|
| `admin-auth/gateway.go` | 认证、访客权限、API 分派 | 增加路由配置 API 分派，保持认证边界 |
| `admin-auth/proxy.go` | Xray、代理策略、代理统计 | 接入路由状态变更通知，避免代理规则覆盖路由规则 |
| `admin-auth/traffic.go` | `tc` 限速、设备流量统计 | 复用设备接口和客户端标识，不重写统计模型 |
| `admin-auth/devices.go` | 客户端发现、备注、踢除 | 复用 DHCP 租约和邻居信息，补充租约关联 |
| `admin-auth/wifi_radar.go` | Wi-Fi 信道、热点开关、雷达 | 继续由 ConnMan 管理热点，不直接接管 hostapd |
| `admin-auth/start.sh` | 开机网络规则、认证端口重定向、守护启动 | 作为网络初始化入口，增加幂等初始化调用 |
| `admin-auth/supervise.sh` | 驱动、ConnMan、网关自愈 | 增加路由服务健康检查，不改变 3 秒守护周期 |
| `admin-auth/proxy_iptables.sh` | 透明代理规则 | 拆分链所有权，禁止路由模块直接清空代理链 |
| `ui/` | 静态管理页面 | 增加路由设置、DHCP、端口转发和状态页面 |
| `admin-auth/build.ps1` | Windows 测试和 Linux ARM64 交叉编译 | 继续作为后端最小验证入口 |

### 2.3 已知硬件和系统约束

- 目标设备是展锐 SC2355/UD710 类 ARM64 嵌入式 Linux，内存约 209 MB。
- 设备网络由 ConnMan、原厂脚本、自有脚本和网关进程共同管理。
- `/etc/rcS.d/S38admin-auth` 是 `admin-auth/start.sh` 的设备端副本。
- SFP 硬件快速转发会影响 iptables 计数；当前默认关闭以保证统计准确。
- `connmand` 内部状态异常不能完全由现有守护自愈，错误处理必须保留人工恢复路径。
- 原厂 `cgi_charge.sh`、`cgi_traffic.sh` 仍可能修改网络或设备状态，新增规则不能假定系统只有本项目在写。

---

## 3. 目标定义

### 3.1 第一阶段完成定义（MVP）

第一阶段只实现“基础 IPv4 路由器”：

1. 设备可以将蜂窝接口作为 WAN。
2. Wi-Fi/USB 客户端进入统一 LAN/tether 网络。
3. LAN 客户端可以自动获得 IPv4 地址、网关和 DNS。
4. 开启 IPv4 转发和 NAT 后，客户端可以访问 WAN。
5. 路由配置可在后台查看和修改。
6. 配置写入采用原子替换，设备重启后恢复。
7. 透明代理开启时，路由 NAT、代理 NAT、DNS 劫持和统计规则共存。
8. 透明代理关闭时，客户端仍可以正常通过普通 NAT 上网。
9. 管理员可以修改配置；访客只能查看状态。
10. 配置错误、DHCP 失败、DNS 失败和规则写入失败都能明确显示，不能静默成功。

### 3.2 第二阶段目标

- DHCP 地址池、租约查看、静态租约；
- 自定义 DNS、DNS 上游回退和本地缓存；
- 端口转发；
- 基础防火墙规则；
- 客户端级路由/代理策略；
- 路由模式与仅热点模式切换；
- 配置导出、导入、校验和回滚。

### 3.3 暂不纳入第一阶段

以下功能必须另立设计任务，不得在 MVP 中顺手加入：

- PPPoE；
- 多 WAN 和链路聚合；
- VLAN、访客 SSID、多网段隔离；
- 完整 IPv6 路由、RA、DHCPv6、NAT66；
- UPnP；
- 动态路由协议；
- 复杂 QoS 调度；
- 远程云端管理；
- 替换 ConnMan 或重写原厂网络管理。

---

## 4. 总体设计原则

### 4.1 单一状态源

新增 `RouterConfig` 作为逻辑配置源，至少包括：

- 运行模式；
- WAN 接口；
- LAN/桥接接口；
- LAN IPv4 地址和掩码；
- DHCP 地址池、租期和静态租约；
- DNS 监听地址、上游和回退策略；
- NAT 开关；
- IPv6 策略；
- 与透明代理的组合策略；
- 配置版本和更新时间。

运行时状态不能直接当作持久化配置。必须区分：

```text
配置目标值（Config）
    +
实际内核/进程状态（Runtime Status）
    +
最近一次应用结果（Apply Result）
```

### 4.2 网络规则分层

网络规则按所有权划分，任何模块不得通过 `iptables -F` 或清空共享表来实现更新：

| 层 | 链/职责 | 所有者 |
|---|---|---|
| 管理入口 | 原厂端口保护、认证重定向 | `start.sh` |
| 普通路由 | FORWARD、LAN/WAN NAT | 路由模块 |
| 透明代理 | `AIR_PROXY`、`AIR_PROXY6`、DNS 劫持 | `proxy_iptables.sh` |
| 统计 | `AIR_PROXY_STATS`、`AIR_CLIENT_PROXY_STATS` | 代理/流量服务 |
| 客户端限速 | `tc` qdisc/class/filter | `traffic.go` |
| 临时防护 | 黑名单、端口转发、紧急阻断 | 路由模块 |

更新规则必须采用“创建/校验/替换”方式，支持重复执行和失败回滚。

### 4.3 代理和路由组合

必须明确以下四种状态：

| 路由 NAT | 透明代理 | 预期行为 |
|---|---|---|
| 关闭 | 关闭 | 只允许本机/热点管理流量，不宣称客户端可上网 |
| 开启 | 关闭 | 普通 IPv4 NAT 上网 |
| 开启 | 开启 | 普通路由 + TCP/DNS 透明代理和统计 |
| 关闭 | 开启 | 默认禁止作为正常配置；应返回明确错误，避免代理自环 |

透明代理规则不能替代基础路由 NAT；基础路由也不能绕过代理链的白名单和 DNS 策略。

### 4.4 安全边界

- 路由配置写接口仅管理员可用。
- 访客可以查看路由状态、WAN 状态、LAN 状态和 DHCP 租约摘要，但不能改配置、端口转发或防火墙规则。
- 所有用户输入必须做接口名、IPv4/CIDR、端口、协议、地址池范围和时间间隔校验。
- 禁止把任意用户输入直接拼接为 shell 命令。
- 外部命令必须使用固定命令名和参数数组，并设置超时。
- 配置文件写入使用临时文件、权限设置、`fsync`（如可用）和原子 rename。
- 应用失败时返回失败原因，并恢复到最后一个已知可用配置。

---

## 5. 推荐目录和模块拆分

第一阶段建议保持现有单二进制结构，不新建独立守护进程：

```text
admin-auth/
├── router_config.go       # 配置结构、默认值、校验、原子持久化
├── router_service.go      # 应用配置、状态聚合、生命周期
├── router_commands.go     # ip/iptables/sysctl/ConnMan/DHCP 命令适配
├── router_dhcp.go         # DHCP 服务适配或现有系统 DHCP 管理
├── router_dns.go          # DNS 监听/上游状态与代理协同
├── router_firewall.go     # 路由专属链、端口转发和防火墙规则
├── router_test.go
├── router_config_test.go
├── router_firewall_test.go
└── router_integration_test.go
```

若设备已存在稳定的 DHCP/DNS 服务，应优先适配现有服务，不重复启动第二个服务。只有确认设备没有可复用服务，才评估内置轻量实现或新增独立进程。

前端新增资源建议：

```text
ui/
├── inner-pages/router.html
├── air-router.js
└── air-router.css
```

模板、入口页面、导航、访客隐藏逻辑和版本查询参数必须成组修改。

---

## 6. API 和配置草案

### 6.1 API 草案

最终接口名称以实现前设计评审为准，建议先固定以下边界：

| 方法 | 路径 | 权限 | 用途 |
|---|---|---|---|
| GET | `/air-api/router` | 管理员/访客 | 返回配置摘要和实际状态 |
| PUT | `/air-api/router` | 管理员 | 校验并保存配置，默认不立即应用 |
| POST | `/air-api/router/apply` | 管理员 | 应用已保存配置 |
| POST | `/air-api/router/rollback` | 管理员 | 回退到上一份可用配置 |
| GET | `/air-api/router/dhcp/leases` | 管理员/访客 | 查看租约摘要 |
| PUT | `/air-api/router/dhcp` | 管理员 | 修改 DHCP 配置 |
| GET | `/air-api/router/forwarding` | 管理员 | 查看端口转发 |
| POST | `/air-api/router/forwarding` | 管理员 | 新增端口转发 |
| DELETE | `/air-api/router/forwarding` | 管理员 | 删除端口转发 |
| GET | `/air-api/router/diagnostics` | 管理员 | 返回规则、接口、服务健康检查 |

写接口统一返回：

```json
{
  "ok": true,
  "config_version": 3,
  "applied": true,
  "warnings": [],
  "error": null
}
```

失败时必须返回 `ok: false`、稳定错误码和人类可读信息，不返回成功形状的空结果。

### 6.2 配置草案

建议持久化在设备端：

```text
/home/root/admin-auth/router.json
/home/root/admin-auth/router.json.bak
/home/root/admin-auth/router.json.tmp
```

示例结构：

```json
{
  "version": 1,
  "mode": "router",
  "wan": {
    "interface": "sipa_eth0",
    "source": "connman",
    "enabled": true
  },
  "lan": {
    "bridge": "tether",
    "address": "192.168.0.1",
    "prefix": 24
  },
  "dhcp": {
    "enabled": true,
    "start": "192.168.0.100",
    "end": "192.168.0.200",
    "lease_seconds": 86400
  },
  "dns": {
    "enabled": true,
    "listen": "192.168.0.1:53",
    "upstreams": ["223.5.5.5", "119.29.29.29"]
  },
  "nat": {
    "enabled": true
  },
  "proxy": {
    "enabled": true,
    "preserve_dns_policy": true
  }
}
```

示例只表示配置形状，不代表设备实测可用值。实际默认值必须从设备接口、ConnMan 配置和当前网络状态核对后确定。

---

## 7. 分阶段实施计划

## 第 0 步：冻结范围和建立基线

### 目标

在修改代码前确认当前设备到底有哪些网络服务、接口、规则和地址分配能力。

### 任务

1. 阅读 [AGENTS.md](../../AGENTS.md)、[README.md](../../README.md)、[TROUBLESHOOTING_KNOWLEDGE_BASE.md](../../TROUBLESHOOTING_KNOWLEDGE_BASE.md)。
2. 检查当前分支和工作区：

```powershell
git status --short --branch
git log -5 --oneline
```

3. 检查源码中所有网络状态写入点：

```powershell
rg "iptables|ip6tables|sysctl|connmanctl|dnsmasq|udhcp|dns|tc|ip route|ip addr" admin-auth .tools
```

4. 在设备上保存基线：

```sh
ip -br addr
ip route
ip rule
cat /proc/sys/net/ipv4/ip_forward
iptables-save
ip6tables-save
brctl show
ps
pidof connmand
pidof dnsmasq
pidof udhcpd
ss -lntup
```

5. 记录当前客户端获得地址、网关、DNS 和访问 WAN 的实际结果。

### 交付物

- `docs/lwj-docs/router-baseline-YYYYMMDD.md`
- 原始命令输出和设备日志；
- 当前规则所有权表；
- 本期/二期/不做范围确认。

### 入口条件

没有真实设备基线、没有确认 DHCP/DNS 现状时，不进入实现阶段。

---

## 第 1 步：设计配置模型和状态机

### 目标

先完成 `RouterConfig`、校验规则、默认值、配置版本和应用状态设计，不修改网络规则。

### 任务

1. 定义配置字段和向后兼容策略。
2. 定义配置状态：

```text
unconfigured -> validated -> applying -> applied
                                      -> failed -> rolled_back
```

3. 明确“保存”和“应用”的区别。
4. 定义错误码，例如：
   - `router_invalid_interface`
   - `router_invalid_cidr`
   - `router_dhcp_range_conflict`
   - `router_service_missing`
   - `router_apply_timeout`
   - `router_apply_rollback_failed`
5. 设计配置文件权限、备份、校验和原子替换。
6. 为 PC 单元测试提供命令执行器接口和 fake runner。

### 测试

- 缺字段、错误类型、非法接口、非法 CIDR；
- DHCP 起止地址反转；
- DHCP 地址池与网关地址冲突；
- 租期为零、过大和边界值；
- 未知字段是否按项目约定处理；
- 配置文件损坏、空文件、权限错误；
- 并发读写和应用期间读取状态。

### 验收

配置模型有设计文档、测试输入、测试结果和稳定错误码后，才能开始命令适配。

---

## 第 2 步：实现网络命令适配和幂等规则层

### 目标

把所有设备命令封装为可测试的适配层，不在 HTTP handler 中直接执行 shell。

### 任务

1. 实现固定命令调用器：
   - 超时；
   - stdout/stderr 分离；
   - exit code 检查；
   - 日志脱敏；
   - 失败原因保留。
2. 实现接口存在性、状态和地址读取。
3. 实现 IPv4 转发开关的读取和设置。
4. 实现路由专属 iptables 链的创建、清理和恢复。
5. 规则写入采用临时规则集验证后再切换。
6. 禁止路由模块清理 `AIR_PROXY*`、认证重定向和统计链。
7. 为每条规则记录 owner、版本和应用时间，便于诊断。

### 重点规则

- `start.sh` 继续负责认证端口重定向。
- 路由模块只管理自己的链。
- `proxy_iptables.sh` 继续管理透明代理链。
- 所有规则重复执行必须幂等。
- 应用失败时恢复上一份规则快照。

### 测试

- fake runner 验证命令顺序；
- 命令失败时停止后续危险操作；
- 超时不会永久阻塞网关；
- 重复 apply 不产生重复规则；
- 代理链、认证链和路由链同时存在；
- 回滚只影响路由模块自己的链。

---

## 第 3 步：实现基础 IPv4 路由/NAT

### 目标

在不接入 UI 的情况下，让客户端可以通过蜂窝 WAN 普通 NAT 上网。

### 任务

1. 确认 WAN 实际接口，不硬编码假设。
2. 确认 `tether`、`wlan0`、`sipa_usb0`、`usb0` 的关系。
3. 开启 IPv4 forwarding。
4. 创建 LAN 到 WAN 的 FORWARD 规则。
5. 创建 WAN 出口 MASQUERADE/SNAT。
6. 放行已建立连接返回流量。
7. 默认拒绝不属于 LAN/WAN 预期方向的转发。
8. 保留网关管理地址可达性。
9. 对路由模式关闭/恢复做完整清理。

### 正常验收

至少覆盖：

- Wi-Fi 客户端获取地址后访问 WAN；
- USB 客户端获取地址后访问 WAN；
- 多客户端同时访问；
- 客户端断开重连；
- WAN 重新拨号/地址变化；
- 代理关闭时普通 NAT 可用；
- 设备重启后 NAT 恢复。

### 异常验收

- WAN 不存在；
- WAN 无地址；
- LAN 桥不存在；
- forwarding 被外部进程关闭；
- iptables 锁竞争；
- NAT 规则写入中途失败；
- 设备网络服务重启。

---

## 第 4 步：实现 DHCP 能力

### 目标

让客户端自动获得稳定的 LAN IPv4 配置，并可以查看租约。

### 前置决策

先确认设备已有 DHCP 服务：

1. 是否已有 ConnMan 管理的 DHCP；
2. 是否运行 `dnsmasq`；
3. 是否运行 `udhcpd`；
4. 原厂 WebUI 是否维护地址池；
5. 是否能复用现有租约文件。

优先复用现有服务，避免同一端口启动两个 DHCP 服务。若必须新增服务，要先确认设备空间、启动方式、配置格式和进程守护方案。

### 任务

- 地址池配置；
- 网关和 DNS 下发；
- 租期配置；
- 租约读取；
- MAC/IP/主机名关联；
- 静态租约；
- 地址池与桥地址冲突校验；
- DHCP 服务启动、停止、重载和故障诊断；
- 重启恢复。

### 验收

- Windows、Android、iOS/Linux 客户端均能获得地址；
- 地址、网关、DNS 与后台状态一致；
- 地址池耗尽时返回可诊断错误；
- 租约不会覆盖手工静态配置；
- DHCP 服务退出后能够被发现并按策略恢复；
- 不影响现有热点开关和 ConnMan tether。

---

## 第 5 步：实现 DNS 管理和代理协同

### 目标

建立清晰的 LAN DNS 行为，解决普通 NAT、透明代理、IPv6 拒止和 DNS 劫持之间的冲突。

### 设计要求

1. LAN 客户端优先使用网关作为 DNS。
2. 普通 NAT 模式下，DNS 请求转发至配置的上游。
3. 透明代理模式下，保留当前 Xray `dns-in` 和国内/境外分流策略。
4. IPv6 DNS 不能因为粗暴拒止造成 2～7 秒超时。
5. DNS 失败时必须提供状态和日志，不能把失败伪装成空响应。
6. DNS 监听端口、iptables REDIRECT 和 DHCP 下发地址必须一致。

### 任务

- DNS 配置结构和状态 API；
- 上游连通性测试；
- IPv4 UDP/TCP 53；
- IPv6 DNS 查询策略；
- 缓存和超时；
- 代理开启/关闭切换；
- DNS 规则启动顺序；
- DNS 配置回滚。

### 专项测试

- 国内域名；
- 境外域名；
- 不存在域名；
- 上游超时；
- 上游不可达；
- UDP 53 和 TCP 53；
- IPv6 DNS；
- 清空客户端缓存后的首次访问；
- 开启/关闭代理后重复解析；
- DNS 服务重启；
- 设备冷启动。

---

## 第 6 步：实现路由管理 API 和诊断 API

### 目标

把配置、应用、回滚、状态和诊断暴露给认证网关。

### 任务

1. 在 `gateway.go` 中增加路由服务分派。
2. 保持管理员 Basic/Session 认证兼容。
3. 按现有访客模式规则限制写操作。
4. API handler 只负责：
   - 解析请求；
   - 调用服务；
   - 返回统一 JSON。
5. 不在 handler 中直接运行 shell。
6. 所有长操作设置超时和并发限制。
7. 对配置应用提供状态查询，避免前端长轮询无终止。
8. 增加审计日志：操作人角色、动作、结果、错误码；不记录密码和订阅凭据。

### 测试

- 管理员 GET/PUT/POST/DELETE；
- 访客 GET；
- 访客写操作返回 403；
- 未认证返回正确 401/跳转；
- 错误 JSON；
- 越界端口；
- 并发 apply；
- apply 超时；
- 回滚失败；
- 后端服务异常时返回明确 5xx。

---

## 第 7 步：实现管理页面

### 页面范围

第一版建议只包含：

1. 路由模式开关；
2. WAN 接口和状态；
3. LAN 网桥地址；
4. DHCP 地址池和租期；
5. DNS 上游；
6. NAT/代理组合状态；
7. 应用、回滚和恢复默认配置；
8. DHCP 租约摘要；
9. 诊断结果和最后错误。

### UI 要求

- 管理员显示编辑和应用按钮；
- 访客只显示状态，不显示写操作；
- 应用中显示进度和超时；
- 应用失败显示稳定错误信息和回滚结果；
- 不因后台轮询 403 弹出重复弹窗；
- 移动端和桌面端均可使用；
- 深色模式保持现有风格；
- 不把“已保存”显示成“已生效”；
- 版本查询参数与已有资源约定一致。

### 验收

- 页面加载失败可恢复；
- 设备重启后页面显示实际状态；
- 配置保存后刷新仍存在；
- 应用失败后页面显示失败而不是成功；
- 访客无法通过深链接或手工请求修改配置。

---

## 第 8 步：启动、守护、回滚和部署

### 目标

让路由能力成为设备启动链的一部分，同时不破坏已有自启和回滚流程。

### 任务

1. 在 `start.sh` 中加入路由初始化入口，保持幂等。
2. 同步更新设备端 `/etc/rcS.d/S38admin-auth`。
3. 在 `supervise.sh` 增加：
   - 路由配置文件存在性检查；
   - DHCP/DNS 服务状态检查；
   - LAN/WAN 接口状态检查；
   - 失败时记录原因；
   - 仅恢复本项目负责的服务。
4. 启动顺序固定为：

```text
驱动/ConnMan
  -> LAN/tether 状态
  -> WAN 地址
  -> DHCP/DNS
  -> forwarding/NAT
  -> 透明代理
  -> admin-gateway API
```

5. 实现配置和规则的回滚脚本。
6. 部署脚本采用临时文件和原子替换。
7. 部署前保存：
   - `admin-gateway`；
   - `start.sh`；
   - `supervise.sh`；
   - `router.json`；
   - 当前规则快照；
   - 当前日志。

### 部署禁止事项

- 不使用未核对 PID 的 `killall`；
- 不直接覆盖唯一可回滚二进制；
- 不在未备份 `S38admin-auth` 的情况下修改启动规则；
- 不在 Wi-Fi 唯一连接通道上进行无法回退的网络切换；
- 不把真实凭据复制进源码或日志；
- 不把“部署成功”建立在单次页面打开上。

---

## 8. 测试策略

### 8.1 PC 单元测试

在 `admin-auth` 目录执行：

```powershell
$env:GO111MODULE = "off"
go test .
```

完整构建和测试：

```powershell
.\build.ps1
```

重点覆盖：

- 配置默认值；
- 配置校验；
- IPv4/CIDR；
- DHCP 地址池；
- 端口转发；
- 规则生成；
- 规则幂等；
- 回滚顺序；
- 命令失败和超时；
- 访客权限；
- API JSON 结构；
- 并发应用和状态转换。

### 8.2 fake runner 测试

所有依赖设备命令的代码必须可通过 fake runner 验证：

- 模拟 `ip`；
- 模拟 `iptables`；
- 模拟 `sysctl`；
- 模拟 DHCP/DNS 服务；
- 模拟 ConnMan；
- 模拟超时、非零退出和半成功状态。

不得为了让 Windows 测试通过而返回成功形状的伪数据。

### 8.3 设备功能测试

每次设备测试必须记录：

- 固件版本；
- 当前配置；
- 测试时间；
- 客户端类型；
- WAN 网络和信号；
- 运行命令；
- 期望结果；
- 实际结果；
- 日志路径；
- 规则快照；
- 结论。

### 8.4 网络验收矩阵

| 场景 | 预期 |
|---|---|
| Wi-Fi 客户端 DHCP | 获取 LAN 地址、网关和 DNS |
| USB 客户端 DHCP | 获取 LAN 地址并可上网 |
| 普通 NAT | 代理关闭时可访问 WAN |
| 透明代理 | 代理开启时按现有规则分流 |
| 国内直连 | 统计归入直连 |
| 境外代理 | 统计归入代理 |
| IPv6 DNS | 不出现长时间 DNS 超时 |
| 客户端隔离 | 不允许访问 WAN 管理端口 |
| 管理页面 | 管理员可写，访客只读 |
| WAN 重连 | 地址变化后路由恢复 |
| 网关重启 | 路由和代理规则恢复 |
| 设备冷启动 | DHCP/DNS/NAT/代理全链路恢复 |
| 配置损坏 | 使用备份或默认安全配置启动 |
| 规则重复应用 | 不产生重复或冲突规则 |

### 8.5 故障注入

- 手动删除路由链；
- 手动关闭 IPv4 forwarding；
- 停止 DHCP 服务；
- 停止 DNS 服务；
- 删除或截断 `router.json`；
- WAN 地址变化；
- ConnMan 重启；
- `iptables` 锁竞争；
- 网关进程重启；
- apply 过程强制中断；
- 设备断电后重启；
- 开启 SFP 后对统计准确性做对比。

故障注入必须有恢复命令，不能只验证故障而不验证恢复。

---

## 9. 性能和稳定性目标

这些是验收目标，不是已经测得的结果，必须通过设备实测确认：

- 路由配置读取不阻塞网关主请求；
- 单次配置应用有明确超时；
- 不产生无界 goroutine 或无界日志；
- DHCP/DNS 服务异常不会导致网关整体退出；
- 设备内存持续增长可解释；
- 路由状态轮询不会显著增加现有每分钟进程创建负担；
- 代理、tc 统计和路由功能并行运行至少 30 分钟无明显错误；
- 冷启动、WAN 重连和网关重启后业务可恢复；
- 24 小时稳定性测试中无规则泄漏、重复规则和配置丢失。

性能报告必须包含环境、样本数、命令、原始输出和结论。

---

## 10. Git 分支和提交策略

当前开发分支：

```text
feature/router-function
```

建议按可回滚模块提交：

```text
docs: add router feature implementation plan
docs: record router baseline and network ownership
feat(router): add config model and validation
feat(router): add idempotent ipv4 forwarding and nat
feat(router): add dhcp management
feat(router): add dns and proxy coordination
feat(router): add router management api
feat(ui): add router settings page
feat(router): add startup recovery and rollback
test(router): add device integration scenarios
docs(router): record deployment and acceptance results
```

每次提交前执行：

```powershell
git status --short
git diff --check
git diff --stat
```

提交前必须确认：

- 修改范围只属于当前模块；
- 没有真实凭据；
- 没有误提交二进制、抓包和设备运行数据；
- 单元测试结果已记录；
- 未完成的设备测试明确标为“待设备实测”；
- 回滚方式已经验证或明确未验证。

---

## 11. 每个模块的 Definition of Done

一个模块只有满足以下条件才算完成：

- [ ] 有设计说明和边界；
- [ ] 明确修改文件；
- [ ] 复用了现有模式；
- [ ] 正常路径已实现；
- [ ] 错误路径已实现；
- [ ] 有最小单元测试；
- [ ] 有 fake runner 或设备测试；
- [ ] 有可复制的测试命令；
- [ ] 有实际输出或日志证据；
- [ ] 有回滚方法；
- [ ] 与透明代理、认证和现有服务完成联调；
- [ ] 相关文档已更新；
- [ ] Git diff 已审查；
- [ ] 独立提交已完成。

---

## 12. Worklog 模板

每个开发日或模块完成后，建议在 `docs/lwj-docs/worklog/` 保存记录：

```markdown
# YYYY-MM-DD：路由模块名称

## 今日目标

## 相关设计

## 预计修改文件

## 实际修改文件

## PC 命令

## PC 测试结果

## 设备环境

## 设备测试命令

## 正常路径结果

## 异常路径结果

## 规则/配置快照

## 日志和截图

## 性能数据

## 问题与根因

## 回滚结果

## Git commit

## 未验证事项

## 下一步入口条件
```

PC 测试和设备测试必须分开记录。不能将“配置目标”“理论能力”写成“实测结果”。

---

## 13. 推荐执行顺序和停工条件

### 推荐顺序

```text
第 0 步 基线审计
  -> 第 1 步 配置模型
  -> 第 2 步 命令/规则适配
  -> 第 3 步 IPv4 NAT
  -> 第 4 步 DHCP
  -> 第 5 步 DNS/代理协同
  -> 第 6 步 API
  -> 第 7 步 UI
  -> 第 8 步 启动/部署/回滚
  -> 集成、故障注入、稳定性
```

### 必须停工并重新设计的情况

- 不知道设备实际 DHCP/DNS 服务归属；
- 需要通过清空整张 iptables 表才能应用规则；
- 代理开启后无法确定流量统计归属；
- 配置应用失败无法恢复旧配置；
- 设备重启后地址池或 NAT 丢失；
- 访客可通过 API 修改路由；
- 只能通过 `killall` 维持功能；
- PC 测试通过但设备行为没有证据；
- 新功能导致现有热点、代理或认证入口不可用。

---

## 14. 最终发布验收

路由器功能只有同时满足以下条件才允许合并到主分支：

- [ ] 第一阶段范围全部实现；
- [ ] IPv4 NAT、DHCP、DNS、代理组合全部通过；
- [ ] Wi-Fi 和 USB 客户端均完成测试；
- [ ] 管理员/访客权限通过；
- [ ] 配置持久化和回滚通过；
- [ ] 冷启动和 WAN 重连通过；
- [ ] 规则重复应用不会污染系统；
- [ ] 透明代理统计没有明显误计；
- [ ] 无真实凭据和运行时数据进入提交；
- [ ] 提供部署、回滚和故障诊断命令；
- [ ] 提供 PC 测试报告；
- [ ] 提供设备实测报告；
- [ ] 提供已知限制；
- [ ] 所有工作日志和 Git 提交可追溯；
- [ ] Git diff、测试结果和文档经过人工审查。

---

## 15. 当前第一项实际任务

下一步不要直接编写路由代码，先执行“第 0 步：冻结范围和建立基线”：

1. 确认设备当前 DHCP/DNS 服务；
2. 确认 LAN/WAN 接口和 ConnMan 状态；
3. 保存 `iptables-save`、`ip6tables-save`、`ip route`、`brctl show`；
4. 确认普通 NAT 当前是否已经存在；
5. 确认透明代理关闭时客户端是否仍能上网；
6. 将结果写入 `router-baseline-YYYYMMDD.md`；
7. 人工确认第一阶段默认地址池、DNS 策略和代理组合语义；
8. 基线确认后才开始设计 `RouterConfig`。
