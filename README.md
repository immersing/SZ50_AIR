# SZ50 AIR 随身 WiFi 定制透明代理与后台管理系统

<p align="center">
  <img src="ui/logo.svg" alt="SZ50 AIR Logo" width="96" height="96" onerror="this.style.display='none'"/>
</p>

<p align="center">
  <strong>专为紫光展锐 UDX710 / SC2355 随身 WiFi 打造的高性能全机透明代理网关与现代化 Web 控制台</strong>
</p>

<p align="center">
  <a href="https://github.com/immersing/SZ50_AIR/releases/tag/v2.3.0"><img src="https://img.shields.io/badge/Release-v2.3.0-blue.svg?style=flat-square" alt="Latest Release"/></a>
  <img src="https://img.shields.io/badge/Platform-Unisoc%20UDX710-orange.svg?style=flat-square" alt="Platform"/>
  <img src="https://img.shields.io/badge/Arch-ARM64%20(A55%20Dual--Core)-green.svg?style=flat-square" alt="Architecture"/>
  <img src="https://img.shields.io/badge/Engine-Xray%20Core%20(Stable)-brightgreen.svg?style=flat-square" alt="Xray Core Stable"/>
  <img src="https://img.shields.io/badge/Memory-209MB%20RAM%20Optimized-red.svg?style=flat-square" alt="RAM Optimized"/>
  <img src="https://img.shields.io/badge/License-MIT-lightgrey.svg?style=flat-square" alt="License"/>
</p>

---

## 📖 项目简介

**SZ50 AIR** 是一款基于紫光展锐（Unisoc）芯片方案的 4G/5G 随身 WiFi。本项目对其原厂复杂割裂的后台管理系统进行了**全方位深度重构与性能重铸**：
- **单进程服务收敛**：通过统一认证网关（`admin-gateway`）收纳原厂 4 个割裂服务，提供统一安全鉴权；
- **全机透明代理**：无需客户端配置，连入 Wi-Fi 自动享有智能分流、高速 DNS 劫持代答与双栈直通能力；
- **坚守成熟 Xray 核心**：全面坚守经实机长期检验成熟稳健的 **Xray Core**（早前探索的 Sing-box 嵌入式裁剪方案因在真实蜂窝场景下稳定性不足，已被正式否定并全量归档），保障 100% 生产零故障；
- **全站现代 UI**：重构具有科技感的磨砂玻璃拟态交互界面，配备平滑流动折线看板、基站设置雷达与 USB 网卡模式热切换。

---

## ✨ 核心特性

| 模块 | 特性亮点 | 技术说明 |
| :--- | :--- | :--- |
| 🚀 **透明代理与分流** | **免配置入网翻墙**<br>国内直连 / 境外代理智能分流 | 基于 iptables PREROUTING 劫持 TCP 12345 端口；内置纯内存中国域名与 CIDR 路由裁决，0 磁盘开销，境外出国与国内流量 100% 精准分离。 |
| 🛡️ **成熟稳定的 Xray 基石** | **高可靠生产级核心**<br>深度内存守护与进程看门狗 | 全面运行成熟的 **Xray Core**；配合网关看门狗与 `GOMEMLIMIT=20MiB` 深度内存 GC 治理，杜绝 209MB 设备 OOM 风险。 |
| 🌐 **智能 IPv6 优化** | **终结双栈超时卡顿**<br>保留完整 IPv6 协议栈 | FORWARD 链对失效蜂窝 IPv6 DNS 秒级回退（0.01ms ICMPv6 快速拒止），彻底消灭移动终端 7.2 秒超时死锁，B站/淘宝 0.4s 秒开。 |
| 🔌 **USB 三模式热切换** | **多平台即插即用**<br>免重启快速切换 | 适配 **RNDIS**（Windows 极速免驱直连）、**ECM**（macOS / Linux 标准直连）、**NCM**（高吞吐低延迟加速），支持一键无感切换。 |
| 📡 **蜂窝基站设置** | **45s 邻区驻留防抖**<br>信号全景精细看板 | 实时采集 LTE/NR 主小区与邻区频段（RSRP/RSRQ/SINR/PCI/EARFCN），引入 45s 防抖驻留缓存，彻底消除 299/301/302 邻区刷新抖动。 |
| 📊 **平滑流动数据看板** | **硬件加速流动画**<br>告别生硬瞬移跳变 | 状态监测实时折线图采用 CSS `translateX` 硬件加速流动推移，端点微光呼吸动效柔和，支持 11 路硬件温度监控与单设备流量限速。 |
| 🔋 **智能电池养护** | **回滞温控断充保护**<br>延长电池使用寿命 | 自建守护服务循环监听电池电量与芯片温度，到达阈值自动启闭充电管脚，防止长时间插电电池鼓包。 |
| 🎮 **四大系统运行模式** | **平衡 / 下载 / 游戏 / 省电**<br>一键切换底层策略 | 游戏模式支持双核 IRQ/RPS 分流、SFQ 防缓冲膨胀、低延迟内核栈并暂停后台轮询与抓包；下载模式保留单设备/总网速统计；省电模式降频节能。 |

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
 │                         ├── cellRadar (蜂窝基站与邻区防抖分析)
 │                         ├── deviceMonitor (CPU/内存/11路温度/SIM状态)
 │                         ├── wifiDevices (在线终端识别与物理载波鉴权)
 │                         ├── chargeManager (智能电池防鼓包保护)
 │                         └── systemManager (USB 模式热加载与系统切换)
 │
 └── 代理核心 (由 admin-gateway 按需拉起)
       └── 🟢 Xray Core (成熟稳健，经实机长期运行验证的唯一生产级代理核心)
```

---

## 📁 项目目录结构

```
SZ50_AIR/
├── admin-auth/                 # 后端核心源码 (Go 静态交叉编译)
│   ├── gateway.go              # 网关主入口与统一端口反代
│   ├── proxy.go                # 透明代理控制器与状态机 (驱动 Xray + DNS 漂移同步)
│   ├── proxy_rules.go          # 内嵌轻量中国域名与 CIDR 路由规则
│   ├── at_engine.go            # 自研轻量 AT 调度中枢 (接管底层 /api/ 请求)
│   ├── netlink_bridge*.go      # Linux Netlink 网卡事件监听与网桥/规则自愈
│   ├── net_hub.go              # 内核 IP 转发与 NAT MASQUERADE 守护
│   ├── unisoc_diag.go          # 紫光展锐底层诊断引擎 (/dev/sdiag_lte)
│   ├── cell_radar.go           # 蜂窝基站数据采集与解析
│   ├── system.go               # USB 模式、SFP 旁路与系统控制
│   ├── traffic.go              # 流量采样、tc 树限速与防抖
│   ├── devices.go              # 客户端设备识别与物理 Carrier 鉴权
│   ├── charge.go               # 电池回滞充电保护策略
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
│   ├── TROUBLESHOOTING.md      # 常见故障排查知识库与应急自愈手册
│   └── CHANGELOG_FULL.md       # 历史全量 27 项系统重构复盘记录 (全景留档)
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

## 📚 详细文档导航

- 📋 [**更新报告 (更新报告.md)**](更新报告.md) —— v2.3.0、v2.2.0、v2.1.0 与 v2.0.0 核心改动、性能指标实测对比与避坑总结。
- 🛠️ [**排错与自愈手册 (TROUBLESHOOTING.md)**](docs/TROUBLESHOOTING.md) —— 深入剖析 209MB 内存路由器 OOM、DNS 劫持超时、进程看门狗等异常排障方案。
- 📜 [**完整历史演进记录 (CHANGELOG_FULL.md)**](docs/CHANGELOG_FULL.md) —— 包含 1180 余行从项目初创至今的所有底层击穿技术细节全量记录。

---

## 📄 开源许可证

本项目基于 [MIT License](LICENSE) 开源。仅供随身 WiFi 硬件折腾与网络工程学术交流，请勿用于非法用途。
