# 官方 8080 服务逆向分析报告与技术归档

## 1. 概览

- **归档路径**：`docs/reverse_engineering/official_8080/`
- **目标程序**：`/home/root/8080/8080` (ELF 64-bit LSB executable, ARM aarch64, version 1)
- **编译语言与版本**：Go 1.20.5 (带有段表抹除与混淆壳压缩)
- **常驻内存特性**：VSZ 约 1204MB (Go 64-bit 运行时内存预留分配)，常驻物理内存 RSS 约 10MB~15MB
- **对应前端**：`/home/root/8080/dist/` (基于 Vue.js 开发的原厂微型管理面板)
- **鉴权密钥**：`official.key` (Token: `f369b6527e981dc755d8dd4e809d9d03`)

---

## 2. 内存解密提取的完整 API 接口清单

| 路由路径 | 请求方法 | 功能说明 | 依赖的底层展锐指令/系统节点 |
| :--- | :--- | :--- | :--- |
| `/api/get/network` | GET | 获取 4G/5G 状态、频段、ARFCN、PCI、RSRP、RSRQ、SINR、QoS | `AT+SPENGMD=0,6,0`, `AT+CGEQOSRDP=1` |
| `/api/get/sysinfo` | GET | 获取系统负载、内存及热区温度 | `/sys/class/thermal/`, `/proc/stat` |
| `/api/get/band/info`| GET | 获取当前射频支持的 4G/5G 频段能力清单 | `AT+SPLBAND=?` |
| `/api/set/band/lock`| POST | 锁定指定频段（NR/LTE 频段锁定） | `AT+SPLBAND=1,...` |
| `/api/set/band/cleanlock` | POST | 清除频段锁定，恢复全自动搜网 | `AT+SPLBAND=0` |
| `/api/set/station/lock` | POST | 锁定基站物理小区（锁 PCI/频点） | `AT+SPFORCEFRQ=...` |
| `/api/set/station/cleanlock` | POST | 清除锁小区，恢复自动小区重选 | `AT+SPFORCEFRQ=0` |
| `/api/set/charge/state` | POST | 启闭快充与电池充电管理 | `/sys/devices/platform/charger-manager/power_supply/battery/charger.0/stop_charge` |
| `/api/get/reg` | GET | 读取基带寄存器参数 | 底层工模通信接口 |
| `/api/set/reg` | POST | 写入基带寄存器参数 | 底层工模通信接口 |
| `/api/set/send/sms` | POST | 发送短信 | `AT+CMGS` |
| `/api/exec/atcmd` | POST | 底层直接执行任意自定义 AT 指令 | 直通通信 Unix Socket |

---

## 3. 核心 AT 指令与通信通道技术细节

1. **展锐专有工程指令集**：
   - `AT+SPENGMD=0,6,0` / `AT+SPENGMD=0,14,1`：展锐春藤 V510 / UDX710 专有的基站多小区测量命令，返回包含服务小区与邻小区的物理参数（Band, ARFCN, PCI, RSRP, RSRQ, RSSI, SINR）。
   - `AT+SPLBAND=1,...`：设置 LTE 频段掩码与 NR 频段掩码。
   - `AT+SPFORCEFRQ=12,0...`：展锐强制频点与小区驻留控制。
   - `AT+SFUN=4`：飞行模式与射频通道复位。
2. **底层 IPC 句柄**：
   - 官方 8080 服务并非通过打开普通串口 `/dev/ttyUSB*` 与基带交互（因为展锐基带串口由 `sprdrild` 独占），而是通过连接 `sprdrild` 的本地 Unix Domain Socket `/dev/socket/rild` 或展锐内部 RIL 管道收发 AT 指令。
3. **硬件控制节点**：
   - 充电控制：`/sys/devices/platform/charger-manager/power_supply/battery/charger.0/stop_charge`（写入 1 停止充电，写入 0 恢复充电）。

---

## 4. 自研替代与重构路线（任务三指引）

官方 8080 的逻辑十分精简清晰，无需保留其带有加壳混淆、占用 1204MB 虚拟地址空间的臃肿进程：
1. 在 `admin-gateway` 中自研 **AT 调度引擎**，直接复用 Unix Socket 通信；
2. 原生实现 `/api/get/network` 和 `/api/exec/atcmd` 两个核心路由，解析展锐专有 AT 响应；
3. 自研完成后，直接停用并下线 `/home/root/8080/8080` 二进制与启动脚本，释放全部系统资源。
