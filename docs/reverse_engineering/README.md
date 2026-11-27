# SZ50-Air (紫光展锐春藤 V510) 逆向工程与自研白盒化全景归档

本目录汇集了对随身 WiFi 设备原厂固件、黑盒中间件的完整逆向分析报告、反编译成果、协议规范以及对应的自研白盒化重构实现。

---

## 目录索引

### 1. [官方 8080 后端逆向与自研 AT 调度替代](official_8080/README.md)
- **逆向对象**：`/home/root/8080/8080` (加壳 Go 1.20 程序，占用 1204MB 虚拟内存)
- **核心发现**：
  - 揭秘了动态解密与内存映射机制（`.key` 密钥与匿名映射）；
  - 逆向提取出全量 REST API 路由表；
  - 确认了底层与 Modem 交互并非传统串口独占，而是通过 D-Bus（`org.ofono.Modem.SendAtcmd`）发送展锐专有 AT 命令（`AT+SPENGMD` 5G NR/LTE 工模信号参数、`AT+CGEQOSRDP` QoS 速率参数、`AT+SPLBAND` 锁频参数）。
- **自研替代**：
  - 编写了 `at_engine.go`，由网关在内存中直接响应 `/api/` 路由与基站雷达；
  - **彻底杀死并下线官方 8080，永久释放 1.2GB 虚拟内存，空闲物理内存翻倍至 20MB**。

### 2. [工厂工模后门 engpc 逆向分析与自研白盒开发](engpc/README.md)
- **逆向对象**：`/usr/bin/engpc` (占用 1135MB 虚拟内存，开放 TCP 10056/10057 端口)
- **核心发现**：
  - 揭秘了展锐 PC 端产测工具与基带之间的通道转发网络架构；
  - 逆向还原了展锐 HDLC 帧结构（0x7E 定界符、0x7D 转义、8 字节 Header、CRC16-CCITT 校验）；
  - 找到了直通基带的硬件节点：`/dev/sdiag_lte` (DIAG 诊断与 NV 项读写)、`/dev/stty_lte31` (独立 AT 指令)、`/dev/slog_nr_phy` (5G NR 物理层日志)。
- **自研替代**：
  - 彻底关闭 `engpc` 并禁用自启软链接，关闭了 10056/10057 未鉴权后门端口；
  - 编写了纯 Go 实现的轻量基带诊断引擎 `unisoc_diag.go`，按需直通 `/dev/sdiag_lte`，并通过 Web BasicAuth 进行安全鉴权。

---

## 自研白盒架构全景

```mermaid
graph TD
    User["用户浏览器 / 终端客户端"] -->|HTTP / 80| Gateway["自研单二进制中枢 admin-gateway"]
    
    subgraph Core["自研内部子系统 (统一 Go 内存调度，零冗余开销)"]
        UI["//go:embed 内嵌静态资源 (100个前端文件)"]
        ATEngine["at_engine.go (D-Bus 直通 ofono 发送展锐 AT)"]
        Netlink["netlink_bridge.go (Linux 内核 Netlink 链路感知)"]
        DiagEngine["unisoc_diag.go (纯自研展锐 HDLC DIAG 引擎)"]
        Auth["BasicAuth 统一角色权限管控"]
    end
    
    Gateway --> UI
    Gateway --> ATEngine
    Gateway --> Netlink
    Gateway --> DiagEngine
    Gateway --> Auth
    
    subgraph Hardware["硬件与内核层"]
        Modem["展锐春藤 V510 Modem (/dev/sdiag_lte)"]
        Bridge["Linux 内核 tether 网桥"]
        Cellular["WAN sipa_eth0"]
    end
    
    ATEngine -->|D-Bus| Modem
    DiagEngine -->|Direct Char Dev| Modem
    Netlink -->|Kernel Socket| Bridge
```
