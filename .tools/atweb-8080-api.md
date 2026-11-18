# 8080 服务（atweb 后端）API 契约 —— 逆向所得

来源：`/home/root/8080/dist/js/app.e4a615bb.js`（**明文 Vue 打包产物**，前端未混淆）。
实测时间：2026-09-26。设备上 `/home/root/8080/8080` 二进制本身**加密/加壳**（代码段为 inode 0 匿名映射，
`strings` 全是碎片），因此契约只能从前端 + 实测反推。

## 通用约定

- 基址：`http://127.0.0.1:8080/`（前端 `mounted()` 里改成 `window.location.origin + "/"`；源码里硬编码的是 `http://192.168.2.1:8080`）
- 响应统一形如 `{"Code":0,"Error":"","Data":{...}}`；**`Code != 0` 即失败**，详情在 `Error`
- 认证：**服务本身无认证**。外部访问靠 `S38admin-auth` 的 iptables（INPUT 非 lo DROP + nat REDIRECT 8080→18081 走网关认证）

## 接口清单

| 方法 | 路径 | 请求体 | 说明 |
|---|---|---|---|
| GET | `/api/get/network` | — | 服务小区 + 邻区。`Data={Technology:"nr"\|"lte", Network:[{Band,ARFCN,PCI,RSRP,RSRQ,SINR}], Cgeqosrdp:{Qci,DL,UL}}` |
| GET | `/api/get/band/info` | — | 频段开关表 `{"TDD_41":true,...,"N78":false,...}`（19 项；`true`=已勾选/锁定） |
| POST | `/api/set/band/lock` | `{"TDD_41":bool,"N78":bool,...}` | 锁频段（全量投递，整表覆盖） |
| GET | `/api/set/band/cleanlock` | — | 解除锁频 |
| POST | `/api/set/station/lock` | `{"Technology":"nr"\|"lte","ARFCN":..,"PCI":..}` | 锁基站 |
| GET | `/api/set/station/cleanlock` | — | 解除锁基站 |
| POST | `/api/exec/atcmd` | `{"Method":"execat","Cmd":"AT+..."}` | **执行任意 AT 指令**，`Data` 为设备回显字符串 |
| POST | `/api/set/charge/state` | `{"CHARGE_STATE":bool}` | 充电开关 |
| GET | `/api/get/sysinfo` | — | `CPU_TEMP`[11 路] + 全套 `POWER_SUPPLY_*`（详见下） |
| GET | `/api/get/reg` | — | 返回 32 位 hex 设备序列号（激活机制用） |
| POST | `/api/set/reg` | `{"Key":"<32 位>"}` | 写入注册码（厂商付费激活） |
| POST | `/api/set/send/sms` | `{"To":"...","Text":"..."}` | 发短信 |

### `/api/get/sysinfo` 字段样例（2026-09-26 实测）

```json
{"Code":0,"Error":"","Data":{
 "CPU_TEMP":[49876,49140,41200,49635,49364,49364,49876,49876,48008,49243,41200],
 "POWER_SUPPLY_NAME":"battery","POWER_SUPPLY_STATUS":"Charging","POWER_SUPPLY_HEALTH":"Good",
 "POWER_SUPPLY_PRESENT":1,"POWER_SUPPLY_VOLTAGE_NOW":4029000,"POWER_SUPPLY_VOLTAGE_AVG":4024000,
 "POWER_SUPPLY_CAPACITY":4,"POWER_SUPPLY_CAPACITY_LEVEL":"Low","POWER_SUPPLY_ONLINE":1,
 "POWER_SUPPLY_CHARGE_FULL":3650000,"POWER_SUPPLY_CONSTANT_CHARGE_CURRENT":960008,
 "POWER_SUPPLY_INPUT_CURRENT_LIMIT":500009,"POWER_SUPPLY_CURRENT_NOW":-353000,
 "POWER_SUPPLY_CURRENT_AVG":-403000,"POWER_SUPPLY_CHARGE_COUNTER":131400,
 "POWER_SUPPLY_CHARGE_CONTROL_LIMIT":500000,"POWER_SUPPLY_CHARGE_FULL_DESIGN":3650000}}
```
`CPU_TEMP` 是 11 路，顺序与 `/sys/class/thermal/thermal_zone*` 一致（详见主 SKILL 的温度映射表）。
这一整个接口就是**读 sysfs**（`/sys/class/power_supply/battery/*` + thermal），是唯一能被轻易重写的部分。

### `/api/get/network` 样例

```json
{"Code":0,"Error":"","Data":{"Technology":"nr",
 "Network":[{"Band":"78","ARFCN":"633984","PCI":"300","RSRP":"-64.7","RSRQ":"-1.0","SINR":"29.1"},
            {"Band":"78","ARFCN":"627264","PCI":"228","RSRP":"-76.4","RSRQ":"-5.0","SINR":"13.9"}],
 "Cgeqosrdp":{"Qci":9,"DL":300000,"UL":100000}}}
```

## 实现机制（已证实 / 未证实）

- **已证实**：`sysinfo`、`charge/state` 走 sysfs。进程**平时不持有任何设备文件 fd**
  （只有 7 个匿名 socket + eventpoll + pipe，10 线程），说明读 sysfs / 连 AT 都是**按需打开、用完即关**。
- **未证实**：modem 相关接口走哪条通道。设备上 `sprdrild` 持有 `/dev/socket/atci_socket`（ATCI），
  `modem_control` 连着 `@modemd`，`engpc` 连着 `@engpc_soc.l`；但 8080 **不在**这些 socket 的持有者列表里。
  要定位得在发请求的**同时**高频采样它的 `/proc/<pid>/fd`。
- 前端提示：`FDD_28 FDD_20 FDD_7 FDD_2` 这几个 LTE 频段**锁不上**（基带阉割）；NR 频段默认不勾选，
  不勾选=`解除锁频`。

## 与项目的关系

- `admin-auth/gateway.go:172-177`：监听 80 时把 `/api/*` 反代到 `127.0.0.1:8080`。
- `ui/index.html` 里已有 5 处调用（`api/get/network` ×2、`api/get/sysinfo`、`api/exec/atcmd` ×3）。
- `ui/at-app.js` 就是这份原厂 Vue 前端的副本（与 `dist/js/app.e4a615bb.js` 内容一致）。

## 安全影响（重要）

`/api/exec/atcmd` 可执行**任意 AT 指令**，前端里就能拼出 `AT+SPIMEI=0,"<IMEI>"`（改 IMEI）。
该能力的唯一屏障是网关的 Basic 认证 + 会话 —— 而本项目已实测 HTTP 明文可嗅探凭据
（见主 SKILL 安全边界一节）。**连上热点的人拿到密码即可嗅探凭据 → 调用此接口改 IMEI / 锁频 / 发短信**。
这是本项目安全面里真实可利用度最高的一条，比"后台页面被看"严重得多。
