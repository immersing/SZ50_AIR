# 紫光展锐 Unisoc UDX710 (春藤 V510) engpc 逆向分析与二次开发报告

## 1. 概述与核心结论
- **原厂程序路径**：`/usr/bin/engpc`
- **原厂配置文件**：`/etc/engpc/` (包含 `BBAT.conf`, `PCBA.conf`, `engpc.ini`, `chnl/*`, `dev/*`)
- **原厂启动脚本**：`/etc/init.d/engpc-init` (自启挂载在 `/etc/rc2.d/` 至 `rc5.d/S97engpc-init`)
- **原厂资源开销**：虚拟内存占用高达 **1135MB**，物理常驻内存约 8MB，对外监听 TCP **10056** 与 **10057** 端口及 Unix Socket `@engpc_soc.l`。
- **结论与处置**：
  - `engpc` 是展锐出厂产测与工模调测中枢，未经密码鉴权直接暴露 TCP 端口，存在极高安全风险。
  - 常驻后台造成巨大内存浪费，日常商用网络完全不需要它。
  - 我们**彻底终止了该服务并移除了开机自启软链接**，关闭了 10056/10057 端口。
  - 同时，我们对其底层 DIAG 通信机制进行了**逆向分析与自研白盒二次开发**，在自研网关 `admin-gateway` 中实现了纯 Go 语言的高效轻量 DIAG 协议引擎（`unisoc_diag.go`），按需提供受鉴权保护的底层基带诊断能力。

---

## 2. engpc 架构与数据流逆向分析

### 2.1 通道映射关系 (Channel Topology)
通过分析 `/etc/engpc/chnl/` 与 `/etc/engpc/dev/` 的配置表，明确了 `engpc` 的核心本质是一个**多路复用透明转发中继器**：

```mermaid
flowchart LR
    subgraph Host["上位机/外部网络"]
        PC1["PC 产测工具<br/>(ResearchDownload/NVEditor)"]
        TCP["TCP 10056/10057<br/>(无鉴权裸奔后门)"]
    end

    subgraph ENGPC["原厂 engpc (1135MB 虚存)"]
        MUX["CProtolDiag 多路复用解析"]
    end

    subgraph Modem["展锐春藤 V510 基带 (CP)"]
        DIAG["/dev/sdiag_lte<br/>(CP DIAG 诊断口)"]
        AT["/dev/stty_lte31<br/>(CP 独立 AT 串口)"]
        LOG["/dev/slog_nr_phy<br/>(5G 物理层抓包)"]
    end

    PC1 -->|USB ttyGS*| MUX
    TCP -->|Socket| MUX
    MUX <--> DIAG
    MUX <--> AT
    MUX <--> LOG
```

- **CP 诊断口（`/dev/sdiag_lte`）**：负责底层射频校准数据读取、NV 核心参数（如 IMEI、SN、MAC、频段锁定策略）读写。
- **CP AT 口（`/dev/stty_lte31`）**：供产测软件下发 AT 指令。
- **5G PHY 日志口（`/dev/slog_nr_phy`）**：提供 5G 原始物理层下行/上行信令跟踪。

---

## 3. 展锐 DIAG 协议帧格式逆向 (HDLC Framing)

展锐全系列基带采用改良版 HDLC (High-Level Data Link Control) 异步帧格式：

### 3.1 帧外层结构
| 字段 | 长度 (字节) | 描述 |
| :--- | :--- | :--- |
| **Start Flag** | 1 | 固定为 `0x7E` |
| **Escaped Payload** | 变长 | 经 HDLC 规避转义后的完整数据包（包头 + 数据 + CRC） |
| **End Flag** | 1 | 固定为 `0x7E` |

### 3.2 转义规则 (Escape Rules)
若数据负载中出现保留字符，必须进行异或 `0x20` 转义：
- `0x7E` $\rightarrow$ `0x7D, 0x5E` (`0x7E ^ 0x20`)
- `0x7D` $\rightarrow$ `0x7D, 0x5D` (`0x7D ^ 0x20`)

### 3.3 解包后的内层数据报文格式 (Unescaped Frame)
| 偏移量 | 字段 | 类型 | 说明 |
| :--- | :--- | :--- | :--- |
| `0x00 ~ 0x03` | `SN` | uint32 (小端) | 序列号 / 时间戳计数器 |
| `0x04 ~ 0x05` | `Length` | uint16 (小端) | 包总长度（包含 8 字节包头 + 数据载荷） |
| `0x06` | `Type` | uint8 | 主命令代码（如 `0x00` 系统, `0x13` 读NV, `0x14` 写NV, `0x15` IMEI） |
| `0x07` | `Subtype` | uint8 | 子命令代码 |
| `0x08 ~ End-2`| `Payload` | 字节数组 | 命令具体业务数据（如 NV Item ID、数据内容） |
| `End-1 ~ End` | `CRC16` | uint16 (小端) | CRC16-CCITT 校验和 (多项式 0x1021，初始值 0xFFFF) |

---

## 4. 自研二次开发成果：unisoc_diag.go

为了彻底摒弃黑盒 `engpc` 的内存开销和后门隐患，同时保留设备对底层基带的直接掌控能力，我们在 `admin-auth` 中实现了纯自研的轻量级诊断引擎：

### 4.1 核心特性
1. **零常驻开销**：当没有诊断请求时，完全不消耗任何额外内存与 CPU，按需打开 `/dev/sdiag_lte`。
2. **完整协议栈支持**：
   - 纯 Go 实现 CRC16-CCITT 校验算法；
   - 自动处理 HDLC `0x7E` 封装与 `0x7D` 智能转义；
   - 实现了异步非阻塞读取与超时控制（Timeout），防止基带无应答导致进程假死。
3. **安全鉴权保护**：
   - 取代了原版在 `10056/10057` 端口的无密码裸奔；
   - 所有诊断接口均收拢至 `admin-gateway` 的 `/air-api/diag/` 路由下，必须通过 Web 管理员 BasicAuth 鉴权方可执行。

### 4.2 提供的 API 接口
| 接口 | 方法 | 鉴权 | 作用 |
| :--- | :--- | :--- | :--- |
| `/air-api/diag/status` | GET | 管理员 | 检测底层 `/dev/sdiag_lte` 节点健康状态与引擎状态 |
| `/air-api/diag/ping` | GET/POST | 管理员 | 向基带下发系统 Ping 报文，测量底层通信延迟 |

---

## 5. 归档文件清单
本目录下备份了逆向提取的原厂相关文件供查阅：
- `engpc`：原版 ELF 64 位可执行文件（146KB）；
- `libengpc-adapt.so`：原厂适配层动态库（14KB）；
- `engpc-init`：原厂 SysV 启动脚本；
- `etc_engpc/`：原厂完整的通道映射和硬件定义配置文件目录。
