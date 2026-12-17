# SZ50 AIR 随身 WiFi 定制透明代理与后台管理系统

<p align="center">
  <img src="ui/logo.svg" alt="SZ50 AIR Logo" width="96" height="96" onerror="this.style.display='none'"/>
</p>

<p align="center">
  <strong>专为紫光展锐 UDX710 / SC2355 随身 WiFi 打造的高性能全机透明代理网关与现代化 Web 控制台</strong>
</p>

<p align="center">
  <a href="https://github.com/immersing/SZ50_AIR/releases/tag/v2.7.0-20261217"><img src="https://img.shields.io/badge/Release-v2.7.0-blue.svg?style=flat-square" alt="Latest Release"/></a>
  <img src="https://img.shields.io/badge/Platform-Unisoc%20UDX710-orange.svg?style=flat-square" alt="Platform"/>
  <img src="https://img.shields.io/badge/Arch-ARM64%20(A55%20Dual--Core)-green.svg?style=flat-square" alt="Architecture"/>
  <img src="https://img.shields.io/badge/Engine-Xray%20%2B%20sing--box-brightgreen.svg?style=flat-square" alt="Dual Core Engine"/>
  <img src="https://img.shields.io/badge/Memory-209MB%20RAM%20Optimized-red.svg?style=flat-square" alt="RAM Optimized"/>
  <img src="https://img.shields.io/badge/License-MIT-lightgrey.svg?style=flat-square" alt="License"/>
</p>

---

## 📖 项目简介

**SZ50 AIR** 是一款基于紫光展锐（Unisoc）芯片方案的 4G/5G 随身 WiFi。本项目对其原厂复杂割裂的后台管理系统进行了**全方位深度重构与性能重铸**：
- **单进程服务收敛**：通过统一认证网关（`admin-gateway`）收纳原厂 4 个割裂服务，提供统一安全鉴权；
- **全机透明代理**：无需客户端配置，连入 Wi-Fi / USB 共享网络即可享有智能分流、DNS 隧道防污染与独立策略控制；
- **Xray + sing-box 双引擎热切**：同页一键切换 **Xray-core**（稳定低内存、多 IP 排序去重防漂移）与 **sing-box 1.13.21**（原生支持 `AnyTLS`、`Hysteria2`、`URLTest` 自动容灾及 Clash API 并发测速）；
- **工程化监控与全站现代 UI**：配备流量运行拓扑监控、TCP / 204 穿透双测速、核心 RSS 内存条、平滑流动折线看板、基站设置雷达与 USB 网卡模式热切换。

---

## ✨ 核心特性

| 模块 | 特性亮点 | 技术说明 |
| :--- | :--- | :--- |
| 🚀 **透明代理与分流** | **内置 `:1053` 竞速 DNS + 免配置透明代理**<br>8 视图置顶导航 + 链路诊断 | 基于 iptables PREROUTING 劫持 TCP 12345 端口与双栈 `::` 1054 DNS；内置 `:1053` 高并发本省运营商 DNS 竞速缓存引擎（oFono 多块 IPv4 取址 + 4 上游 `300ms` 竞速重传 + 关代理 IPv4/IPv6 双栈 `AIR_LOCAL_DNS` 接管下游 `:53` 彻底甩开 `connmand :53` 丢包）；Web 链路诊断同步接入 `:1053` 与双栈防线；支持 DoH/DoT 降级拦截、Xray `direct` `UseIPv4`、`ifb0 txqueuelen=1000` 与 HTB 显式突发缓冲、`AIR_PROXY_FWD` / `AIR_PROXY6_BYPASS` 双栈免代理豁免、单行 Clash YAML Reality 解析、QUIC 收口与 TCP / HTTP 204 穿透双测速。 |
| 🛡️ **双核心协同调度** | **Xray-core + sing-box 1.13.21**<br>三重看门狗 + 原子落盘 | 支持 **Xray-core**（`GOMEMLIMIT=36MiB`、60MB/512 FD 熔断）与 **sing-box**（`GOMEMLIMIT=48MiB`、70MB/512 FD 熔断、AnyTLS/Hy2）；采用 `/proc/net/tcp*` 零连接检测、防回环铁闸、`supervise.sh` HTTP 探活 + `Fail-Open` 断网兜底、`start.sh` `AIR_WAN_GUARD` 独立子链防热升级残留、`NetHub` `MASQUERADE` 去重、全业务模块原子写盘（`config.json` `0600`）及 Linux 4.14 `TCPMSS` / `nf_conntrack` / KeepAlive `180s` 调优。 |
| 🌐 **智能 IPv6 优化** | **终结双栈超时卡顿**<br>保留完整 IPv6 协议栈 | FORWARD 链对失效蜂窝 IPv6 DNS 秒级回退（0.01ms ICMPv6 快速拒止），彻底消灭移动终端 7.2 秒超时死锁，B站/淘宝 0.4s 秒开。 |
| 🔌 **USB 多模式热切换** | **多平台即插即用**<br>免重启快速切换 + ADB 提醒 | 适配 **RNDIS**（Windows 极速免驱）、**NCM**（Win11/macOS/Linux）、**ECM**（macOS/Linux）及 **MBIM** 直通，切回自动自愈 `sprdrild` 与网桥。 |
| 📡 **射频重构与 SIM 接管** | **官方序列锁频/切卡**<br>`[CellHeal]` 双卡开机/切卡拨号自愈 | 逆向原厂 `8080` 与 `traffic.cgi`，切卡序列补全 `AT+SFUN=5` 协议栈恢复与 18s 轮询拨号；新增 20s 节流 `[CellHeal]` 自动破解原厂 `connmand` 卡死 `association` 导致的开机双红灯无网。 |
| 📊 **平滑流动看板与极速 WebUI** | **内存 Gzip + 节点零闪烁保位**<br>后台空闲按需降频 + Flash 护盘 | 前端内嵌静态资源启用一次压缩驻留内存 Gzip（传输减 ~75%）与 7 天版本强缓存，节点列表支持结构签名原地刷新不跳顶；无人浏览后台自动降频 `traffic.cgi`/采样并收敛 10 分钟写盘，日志移入内存盘 512KB 自动截断彻底止血 Flash 刷写。 |
| 🔋 **智能电池与前置温控** | **回滞断充 + 高温提前降温**<br>防鼓包与防过热断网 | 支持电量回滞断充保护；新增 `48°C(电池)/60°C(SoC)` 前置暂停充电协同，并适度放宽系统过热降频/断网死线，UI 实时显示温控状态。 |
| 💡 **全量接管 LED 与按键** | **彻底禁眠防睡死 + 1s LED 守护**<br>替代原厂 `/sbin/test` | 停用原厂 `/sbin/test` 并彻底移除按键休眠，开机常驻写入 `/sys/power/wake_lock`（`sz50_always_on`）内核级禁眠；由 Go 独立驱动 13 路 LED（含 1 秒差量纠偏压制 `connmand` 覆写红灯）与 `EVIOCGRAB` 按键（三击切代理、长按关机）。 |
| 🛡️ **Wi-Fi 频段自愈与双核分流** | **二级深自愈 + `2.4G/5G` 真切换**<br>访客隔离 + IRQ/RPS 双核均衡 | 补齐 `connmanctl tethering_mode` 实现 `2.4G ↔ 5G` 硬件真切换，优化 `getCurrentWifi()` 同频段真值校验（屏蔽 `ro` 分区过期 `softap.ini` 跨频段错报并保留同频段驱动钩子真值）；新增二级 `deepRecoverConnmanWifi` 僵死自愈与持锁期 Netlink 避让；支持 `4–16` 台最大连接数调整、无线访客隔离及 IRQ/RPS 双核分流。 |

---

## 🏗️ 系统运行架构

```
通电开机 (Linux Init)
 ├── rcS.d/S38admin-auth (开机自启入口)
 │     ├── 检查底层网络设备 (sprdwl_ng + connman)
 │     ├── 下发全机 iptables/ip6tables 安全防护与收归规则
 │     └── 后台启动看门狗守护: supervise.sh
 │            └── 每 30 秒低频巡检 (配合 NetlinkBridge 事件驱动) → 守护: admin-gateway
 │                   │
 │                   ├── 🔐 统一认证鉴权 (Cookie 签名验证 / Basic 挑战)
 │                   ├── 🔀 端口收敛代理:
 │                   │     ├── 80   → 18080 (原厂 Web 管理台)
 │                   │     ├── 8080 → 18081 (AT 控制台 / Modem API)
 │                   │     ├── 7681 → 17681 (网页 Web 终端)
 │                   │     └── 9998 → 19998 (设备扩展控制)
 │                   │
 │                   └── ⚙️ 内嵌 8 大后台核心服务 (常驻单进程)
 │                         ├── wifiRadar (信道扫描/高斯频域雷达)
 │                         ├── trafficStats (精准流量统计与 SFP 守卫)
 │                         ├── proxyService (代理状态管理与双内核自愈拉起)
 │                         ├── localDNS (:1053 本省运营商竞速缓存 DNS 引擎)
 │                         ├── cellRadar (蜂窝基站与邻区防抖分析)
 │                         ├── deviceMonitor (CPU/内存/11路温度/SIM状态)
 │                         ├── wifiDevices (在线终端识别与物理载波鉴权)
 │                         ├── chargeManager (智能电池防鼓包保护)
 │                         └── systemManager (USB 模式热加载与系统切换)
 │
 └── 代理核心 (由 admin-gateway 按需互斥拉起，严守单实例驻留)
       ├── 🟢 Xray Core (VLESS/VMess/Trojan/SS，低内存稳健运行)
       └── 🟣 sing-box 1.13.21 (AnyTLS/Hy2/URLTest 自动容灾，Clash API 测速)
```

---

## 📁 项目目录结构

```
SZ50_AIR/
├── admin-auth/                 # 后端核心源码 (Go 静态交叉编译)
│   ├── gateway.go              # 网关主入口与统一端口反代
│   ├── local_dns.go            # 内置 :1053 高并发本省运营商 DNS 竞速缓存引擎
│   ├── proxy.go                # 双引擎透明代理控制器、状态机与 DNS 漂移同步
│   ├── xray_config.go          # Xray-core 配置生成与批量 HTTP 204 穿透测速
│   ├── singbox_config.go       # sing-box 1.13.21 配置生成、AnyTLS/Hy2/Clash YAML 解析
│   ├── proxy_rules.go          # 内嵌轻量中国域名与 CIDR 路由规则
│   ├── at_engine.go            # 自研轻量 AT 调度中枢 (接管底层 /api/ 请求)
│   ├── netlink_bridge*.go      # Linux Netlink 网卡事件监听与网桥/规则自愈
│   ├── net_hub.go              # 内核 IP 转发与 NAT MASQUERADE 守护
│   ├── unisoc_diag.go          # 紫光展锐底层诊断引擎 (/dev/sdiag_lte)
│   ├── cell_radar.go           # 蜂窝基站数据采集与解析
│   ├── system.go               # USB 模式、SFP 旁路与系统控制
│   ├── traffic.go              # 流量采样、tc 树限速与防抖
│   ├── devices.go              # 客户端设备识别与物理 Carrier 鉴权
│   ├── charge.go               # 电池回滞充电保护与前置温控协同策略
│   ├── extras_ctrl.go          # Wi-Fi 访客隔离、13路 LED 接管与按键状态机
│   ├── extras_led_*.go         # Linux EVIOCGRAB 按键独占抓取与跨平台桩实现
│   ├── supervise.sh            # 设备端进程防崩溃看门狗
│   └── start.sh                # 系统开机启动与 iptables 初始化
│
├── ui/                         # 前端现代 WebUI 源码
│   ├── index.html              # 控制台单页主入口 (整合各功能面板)
│   ├── air-core.js / .css      # 全局磨砂拟态主题与响应式框架
│   ├── air-cell-radar.js / .css# 蜂窝基站设置面板与邻区防抖渲染
│   ├── air-trend.js / .css     # 平滑流动实时数据折线看板组件
│   └── templates/              # 前端模板与构建组件
│
├── docs/                       # 详细技术与维护文档
│   ├── 更新报告.md             # 近期重大版本升级报告 (v2.7.0 ~ v2.0.0)
│   ├── TROUBLESHOOTING.md      # 常见故障排查知识库与应急自愈手册
│   └── CHANGELOG_FULL.md       # 历史全量 30 项系统重构复盘记录 (全景留档)
│
├── tools/                      # 实用工具与开发参照套件
│   ├── 激活码计算器.html        # 固件高级特权激活码离线生成器
│   ├── SZ50_AIR一键破解/       # 历史提取与固件底层刷机工具
│   └── legacy_dev_scripts/     # 💡 历史开发辅助脚本库 (重要参考)
│       ├── README.md           # 脚本库索引与功能对照说明
│       ├── apply_*.py          # 历史配置/源码自动化打补丁脚本 (可参照打补丁逻辑)
│       ├── check_*.py          # ADB 状态探测与底层网络参数提取脚本 (可参照探测逻辑)
│       └── test_*.py           # 接口断言与自动化功能回归脚本 (可参照测试逻辑)
│
├── 更新报告.md                 # 近期重大版本升级报告 (v2.1.0 & v2.0.0)
├── proxy_iptables.sh           # 透明代理 iptables / ip6tables 核心路由脚本
├── push.bat                    # 本地一键构建并部署至 ADB 设备脚本
└── .gitignore                  # Git 忽略配置文件
```

> 💡 **关于 `tools/legacy_dev_scripts/` 的开发参考价值**：  
> 该目录归纳了项目在历次技术迭代演进过程中积累的 Python 脚本套件。当需要开发新功能、调试底层网络/Modem 参数或排查异常时，开发者可以**直接参照其中的既有代码逻辑**：
> - **想做源码/配置的自动化修改？** → 参照 `apply_*.py` 中的正则替换与幂等注入实现；
> - **想提取展锐基带/底层驱动状态？** → 参照 `check_*.py` 中的 ADB dmesg / AT 探测指令；
> - **想编写自动化验证？** → 参照 `test_*.py` 中的 HTTP / SOCKS 连通性测试逻辑。

---

## 🚀 快速上手与编译部署

### 1. 环境准备
- **Go 编译器**：Go 1.21 或更高版本（需支持 `GOOS=linux GOARCH=arm64` 静态交叉编译）；
- **设备连接**：通过 USB 数据线连接 SZ50 随身 WiFi，确认 `adb devices` 在线。

### 2. 本地交叉编译
在开发机根目录下执行以下命令，生成无任何外部动态库依赖的 ARM64 静态二进制：

```bash
# 进入后台后端目录
cd admin-auth

# 交叉编译 Linux ARM64 二进制 (剥离符号表与调试信息以极致瘦身)
set GO111MODULE=off
set GOOS=linux
set GOARCH=arm64
set CGO_ENABLED=0
go build -ldflags "-s -w" -o admin-gateway .
```

### 3. 一键部署到设备
通过 ADB 推送到设备落盘目录并热重启网关：

```bash
# 推送网关二进制与脚本
adb push admin-auth/admin-gateway /home/root/admin-auth/admin-gateway
adb push admin-auth/supervise.sh /home/root/admin-auth/supervise.sh
adb push proxy_iptables.sh /home/root/admin-auth/proxy_iptables.sh

# 赋权并平滑拉起
adb shell "chmod +x /home/root/admin-auth/admin-gateway /home/root/admin-auth/*.sh"
adb shell "killall -9 admin-gateway 2>/dev/null; /home/root/admin-auth/supervise.sh &"
```

---

## 🔧 设备运维常用命令

| 需求 | 执行命令 (ADB Shell) |
| :--- | :--- |
| **查看网关与代理进程** | `ps \| grep -E 'admin-gateway\|xray'` |
| **查看实时网络监听端口** | `netstat -tuln \| grep -E '18080\|12345\|10808\|1054'` |
| **测试代理连通性 (SOCKS5)** | `curl -s -m 10 --socks5-hostname 127.0.0.1:10808 https://api.ipify.org` |
| **一键启闭透明代理** | `curl -u admin:password -X POST -d '{"enabled":true}' http://127.0.0.1:18080/air-api/proxy/toggle` |
| **查看 Xray 运行日志** | `cat /home/root/admin-auth/proxy/xray.log` |

---

## 🛠️ 待开发规划 (Roadmap)

以下高阶探索方向已列入后续待开发列表（按需推进）：

1. **基于原生 IPsec（XFRM / VTI）+ 硬件 AES 加速的异地安全组网**
   - 针对设备内核裁剪了 `/dev/net/tun` 与 `WireGuard` 的限制，直接复用内核已内置的 `xfrm4/6`、`ip_vti` 与 ARMv8 硬件加解密模块（`aes-ce-cipher` / `gcm-aes-ce` / `sha256-ce`），通过轻量级 IKEv2 / IPsec 控制面打通与家中 NAS 或云主机的三层加密隧道，实现低 CPU 占用的百兆级异地组网。
2. **本地轻量物联网 MQTT 网关、原厂僵尸进程治理与传感器实验验证**
   - 复用系统内置的 `/usr/bin/mosquitto` 配置受限内存与内网鉴权的便携/随车物联网 MQTT Broker；
   - 清理原厂 `/etc/rc5.d/S95test-init` 拉起的 `/sbin/test` 遗留僵尸子进程（`[fyapp]` / `[test]`）；
   - 对 I2C 人体接近传感器（`aw9610x_sar`）与 `/dev/gnss_dbg` 做硬件焊盘及可用性最终验证，不可用则彻底停用省电。

---

## 📚 详细文档导航

- 📋 [**更新报告 (更新报告.md)**](docs/更新报告.md) —— v2.7.0、v2.6.0、v2.5.3、v2.5.2、v2.5.1、v2.5.0、v2.4.0、v2.3.0、v2.2.0、v2.1.0 与 v2.0.0 核心改动、性能指标实测对比与避坑总结。
- 🛠️ [**排错与自愈手册 (TROUBLESHOOTING.md)**](docs/TROUBLESHOOTING.md) —— 深入剖析 209MB 内存路由器 OOM、DNS 劫持超时、进程看门狗等异常排障方案。
- 📜 [**完整历史演进记录 (CHANGELOG_FULL.md)**](docs/CHANGELOG_FULL.md) —— 包含 1180 余行从项目初创至今的所有底层击穿技术细节全量记录。

---

## 📄 开源许可证

本项目基于 [MIT License](LICENSE) 开源。仅供随身 WiFi 硬件折腾与网络工程学术交流，请勿用于非法用途。
