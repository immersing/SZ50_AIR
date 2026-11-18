# SZ50_AIR admin-auth 后端 HTTP API 契约清单

> 来源：`admin-auth/*.go`（跳过 `*_test.go`）。行号均为该文件内真实行号。
> 所有 `/air-api/*` 端点先经网关 `authHandler`（`gateway.go:74`）认证；`/cgi-bin/traffic.cgi` **不由 Go 网关处理**，直接反代到上游 webui（`gateway.go:154` `proxy.ServeHTTP`），契约取自前端调用方与仓库自带 mock。

## 0. 网关通用行为（gateway.go）

| 项 | 值 | 位置 |
|---|---|---|
| 路由入口 | `authHandler` | gateway.go:74 |
| 认证 | Basic 或 Cookie `SZ50_ADMIN_SESSION`（HMAC，8h） | gateway.go:26,64,101-121 |
| 失败响应 | `401` + 文本 `Login required\n`（HTML 导航则 302 → `/air-login?next=`） | gateway.go:110,120 |
| 免认证路径 | `/air-login`(loginHandler, login_page.go:382)、`/air-logout`(logoutHandler, login_page.go:443)、`/favicon.ico`(204)、`/air-bg.js` | gateway.go:97-100 |
| 其他错误 | `403 Forbidden` / `400 Bad request` / `413 Body too large`（>16MiB）/ `503 Busy` | gateway.go:124,128,129,95 |
| 后端不可达 | `502` + 文本 `Backend unavailable` | gateway.go:91 |
| 响应头 | 全部 `Cache-Control: no-store` | gateway.go:94 |

分发顺序（gateway.go:139-154）：`/air-api/credentials` → `/air-api/speedtest` → `/air-api/wifi-security` → `/air-api/wifi/*` → `/air-api/monitor` → `/air-api/traffic`(+`/`) → `/air-api/proxy*` **或** `/air-api/network*` → `/air-api/charge*` → `/air-api/system*` → 其它 `/air-api/*`(=devices) → 反代。

---

## 1. `/air-api/monitor`

- **GET** — `monitorService.ServeHTTP` — monitor.go:223
- 非 GET → `405` + `Allow: GET`（文本体）
- 依赖：`/proc/stat`、`/proc/meminfo`、`/proc/uptime`、外部命令 `/bin/df -Pk /home/root`(monitor.go:158)、`/sys/class/thermal/thermal_zone*`、`/sys/class/power_supply/battery/{capacity,status}`、`http://127.0.0.1:8080/api/get/network`（signal.go:23）
- 后台每 5s 采样，最多保留 30 条（monitor.go:16,216）

```jsonc
{
  "samples": [                       // monitorSample, monitor.go:22-34；数组，可空/可为 []
    {
      "signal": {                    // *cellularSignal, signal.go:13-18；失败为 null
        "cell":  "LTE|3|1650|123",   // string, 由 Technology|Band|ARFCN|PCI 拼成 (signal.go:72)
        "rsrp":  -95.0,              // *float64 dBm, 有效区间 [-160,-20] (signal.go:72)
        "rsrq":  -10.0,              // *float64 dB,  有效区间 [-50,20]
        "sinr":   20.0               // *float64 dB,  有效区间 [-40,60]
      },
      "signal_error": "",            // string，失败时非空（当前仅 "信号读取失败"）
      "at": "2026-09-24T13:48:00+08:00", // time.Time RFC3339 (monitor.go:25)
      "cpu_percent": 12.3,           // *float64 0-100，首次采样无历史时为 null (monitor.go:126)
      "memory":   {                  // *resourceUsage, monitor.go:18-21；读取失败为 null
        "total_bytes": 536870912,
        "available_bytes": 268435456
      },
      "storage":  { "total_bytes": 0, "available_bytes": 0 }, // 同上，/home/root 分区，1 分钟缓存
      "uptime_seconds": 12345.6,     // *float64
      "temperatures": {              // map[string]float64，单位 °C
        "soc-thermal (thermal_zone0)": 42.5  // key = 类型 + " (" + 目录名 + ")" (monitor.go:179)
      },
      "battery_percent": 88.0,       // *float64 0-100，越界/读取失败为 null
      "charging": "Charging",        // string，/sys/.../battery/status 原文，可空
      "errors": ["CPU 读取失败"]     // []string，可为空数组；可能值：CPU/内存/运行时间/存储/温度读取失败 (monitor.go:133,145,155,167,185)
    }
  ],
  "interval_seconds": 5              // int，固定 5 (monitor.go:236)
}
```

---

## 2. `/air-api/devices`

- **GET** / **PUT** / **DELETE** — `deviceService.ServeHTTP` — devices.go:272（GET 见 :324，PUT :342，DELETE :384）
- 依赖：`/usr/sbin/wpa_cli -i wlan0 status|all_sta`、`/sbin/ip neigh show dev tether`、`/usr/bin/brctl showmacs tether`（devices.go:167-217）；持久化 `/home/root/admin-auth/devices.json`
- 需采样到 `mode=AP` + `wpa_state=COMPLETED`，否则 `error` 填 `热点状态暂不可用，保留上次记录`

**GET 成功**（devices.go:335-341）
```jsonc
{
  "devices": [                       // []wifiDevice, devices.go:20-27；无线在线优先 + MAC 升序
    {
      "mac": "12:c4:6a:d2:17:d6",    // string 规范化 MAC
      "online": true,                // bool（flags 含 [ASSOC]）
      "connected_seconds": 3661,     // *int64；离线为 null，在线但无 connected_time 亦为 null
      "addresses": ["192.168.0.2"],  // []string（IPv4+IPv6），离线恒为 []
      "note": "华为笔记本电脑",       // string，≤64 字符；USB 桥接自动填 "USB 连接设备"
      "last_seen": "2026-09-24T13:48:00+08:00" // time.Time，离线保留上次值（可为 0001-01-01）
    }
  ],
  "sampled_at": "2026-09-24T13:48:00+08:00", // time.Time，从未采样为 0001-01-01T00:00:00Z
  "error": "",                       // string，正常为 ""；见上
  "address_warning": false,          // bool，ip neigh 失败置 true (devices.go:192)
  "storage_warning": false           // bool，读/写 devices.json 失败置 true (:67,79,259)
}
```
无数据：`{"devices":[],...}`（空数组，非 null）。

**PUT 请求** `Content-Type: application/json`，body `{"mac":"...","note":"..."}`（严格字段，拒绝未知字段）
- 成功 `{"saved": true}`（devices.go:383）
- `415 {"error":"JSON required"}`（非 JSON）| `400 Invalid JSON`（文本体）| `404 Unknown device` | `400 Note too long` | `500 Cannot save note`

**DELETE 请求** body `{"mac":"..."}`
- 成功 `{"deleted": true}`（devices.go:417）
- `400 Invalid JSON` | `404 Unknown device` | `409 Online device cannot be deleted` | `500 Cannot delete device`

## 3. `/air-api/devices/kick`

- **POST** — 同上 `deviceService.ServeHTTP` — devices.go:281
- body `{"mac":"..."}`（严格）
- 成功 `{"disconnected": true}`（devices.go:320）
- `400 Invalid JSON` | `404 Unknown device` | `409 Device is already offline` | `502 Cannot disconnect device`
- 非 POST → `405` + `Allow: POST`

---

## 4. `/air-api/traffic`

- **GET** / **PUT** / **DELETE** — `trafficService.ServeHTTP` — traffic.go:667
- 依赖：`/sbin/tc`、`iptables`（链 `AIR_CLIENT_PROXY_STATS`、`AIR_PROXY_BYPASS`）、`/usr/bin/brctl`、`/sbin/ip`、`/sbin/modprobe ifb`、`/proc/net/sfp/enable`（traffic.go:241-522）；持久化 `/home/root/admin-auth/traffic.json`
- 每 2s 刷新（traffic.go:643）；`error` 非空可能为：`限速组件初始化失败` / `限速规则应用失败`

**GET 成功**（traffic.go:678-682）
```jsonc
{
  "clients": [                       // []clientTraffic, traffic.go:69-98；按 last_seen 倒序
    {
      "mac": "12:c4:6a:d2:17:d6",    // string
      "ip": "192.168.0.2",           // string，无 IPv4 时 ""
      "ipv6_addresses": ["2408::1"], // []string, omitempty（空则字段不出现，traffic.go:72）
      "down_bytes":     1073741824,  // uint64 字节
      "up_bytes":       268435456,   // uint64 字节
      "proxy_down_bytes":  536870912,// uint64 字节
      "proxy_up_bytes":    134217728,// uint64 字节
      "direct_down_bytes": 536870912,// uint64 字节
      "direct_up_bytes":   134217728,// uint64 字节
      "limit_down_kbps": 0,          // uint64 kbps，0=不限速 (>0 时 tc 用 %dkbit)
      "limit_up_kbps":  0,           // uint64 kbps
      "quota_mb":       1024,        // uint64 MiB，0=不限额
      "blocked": false,              // bool，超配额或手动封禁
      "proxy_disabled": false,       // bool
      "proxy_enabled": true,         // bool，恒 = !proxy_disabled
      "last_seen": "2026-09-24T13:48:00+08:00", // time.Time
      "note": "华为笔记本电脑",       // string
      "samples": [                   // []trafficSample, traffic.go:59-67；最多 30 条（:362）
        {
          "at": "2026-09-24T13:48:00+08:00", // time.Time
          "down_bps": 10485760,        // uint64 比特/秒
          "up_bps":    2097152,        // uint64 比特/秒
          "proxy_down_bps":  8388608,  // uint64 比特/秒
          "proxy_up_bps":    1048576,  // uint64 比特/秒
          "direct_down_bps": 2097152,  // uint64 比特/秒
          "direct_up_bps":   1048576   // uint64 比特/秒
        }
      ]
    }
  ],
  "sampled_at": "2026-09-24T13:48:00+08:00", // time.Time
  "error": ""                        // string，正常 ""
}
```
无数据：`{"clients":[],...}`。

**PUT 请求** `Content-Type: application/json`，body（严格字段）
```jsonc
{ "mac":"12:c4:6a:d2:17:d6",
  "limit_down_kbps": 1000,   // *uint64 ≤1000000，越界 400 Limit out of range
  "limit_up_kbps":   1000,   // *uint64 ≤1000000
  "quota_mb":        1024,   // *uint64 ≤1048576；0 会解除 blocked
  "proxy_enabled":   true,   // *bool
  "reset":  false,           // bool 清零全部计数并解除 blocked
  "unblock": false }
```
- 成功 `{"saved": true}`（traffic.go:767）
- `415 {"error":"JSON required"}` | `400 Invalid JSON` | `404 Unknown device` | `400 Limit out of range` | `400 Quota out of range`

**DELETE 请求** body `{"mac":"..."}` → 成功 `{"deleted": true}`（traffic.go:809；MAC 非法 `400 Invalid MAC`；写失败 `500 Cannot delete traffic record`；不存在也返回 `deleted`）

---

## 5. `/air-api/traffic/daily`

- **GET** / **DELETE** — `proxyManager.ServeDailyVnstat` — proxy.go:1227
- 依赖：外部命令 `/webui/vnstat -i sipa_eth0 --json d 30`（proxy.go:1243，5s 超时）；持久化 `/home/root/admin-auth/proxy/daily_traffic.json`
- DELETE → `{"ok": true, "message": "代理流量统计已清空"}`（proxy.go:1235），并把 proxy_days/today/month 归零

**GET 成功**（proxy.go:1302-1308）
```jsonc
{
  "ok": true,
  "days": [                          // []map；来自 vnstat，取不到则为 []
    { "date": "2026-09-24",          // "%04d-%02d-%02d"
      "rx_bytes":    1073741824,     // uint64 字节
      "tx_bytes":    268435456,      // uint64 字节
      "total_bytes": 1342177280 }    // uint64 字节 = rx+tx
  ],
  "proxy_days": [                    // []ProxyDayRecord, proxy.go:22-27；最多 30 条
    { "date": "2026-09-24", "rx_bytes": 0, "tx_bytes": 0, "total_bytes": 0 }
  ],
  "proxy_today": {                   // ProxyDayRecord；固定 date = 今天
    "date": "2026-09-24", "rx_bytes": 0, "tx_bytes": 0, "total_bytes": 0 },
  "proxy_month": {                   // ProxyDayRecord；date = "YYYY-MM"，rx/tx/total 为当月累加
    "date": "2026-09", "rx_bytes": 0, "tx_bytes": 0, "total_bytes": 0 }
}
```
空数据：`days: []`、`proxy_days: []`，today/month 为零值对象。

---

## 6. `/air-api/traffic/vnstatd`

- **GET** / **POST**（+OPTIONS）— `trafficService.ServeVnstatdHTTP` — traffic.go:825
- 响应头额外含 `Access-Control-Allow-Origin: *`（traffic.go:827）
- 依赖：`pidof vnstatd` / `pgrep vnstatd`；启动 `/webui/vnstatd -d`（失败回退 `vnstatd -d`）；停止 `pkill vnstatd`（traffic.go:816-859）

**GET 成功**
```jsonc
{ "ok": true, "running": true }      // traffic.go:837-840
```
**POST 请求** `{"enabled": true}`
```jsonc
{ "ok": true, "running": true, "message": "统计服务已启动" }  // 停止时 message="统计服务已停止" (traffic.go:862-870)
```
- 错误：`400` + 文本 `{"error":"Invalid JSON"}`（traffic.go:846）；其它方法 `405 Method not allowed`
- 操作后固定 `sleep 300ms` 再探测（traffic.go:855,859）

---

## 7. `/air-api/proxy` 及子路径

路由：`proxyManager.ServeHTTP` — proxy.go:1312；子路径 = `TrimPrefix(path, "/air-api/proxy")`（proxy.go:1342）。
共同错误体：`405` + 文本 `{"error":"Method not allowed"}`；未匹配子路径 → `404`（proxy.go:1864）。
依赖：`xray` 二进制 `/home/root/admin-auth/xray`、`/sbin/start-stop-daemon`、iptables 脚本 `/home/root/admin-auth/proxy_iptables.sh`、`/var/run/xray.pid`、`/proc/<pid>/status`；状态文件 `proxy/state.json`（proxy.go:109-116）。

### 7.1 `GET /air-api/proxy`（或 `/air-api/proxy/`）

→ `proxyStatus`，proxy.go:1365-1385
```jsonc
{
  "enabled": true,                   // bool（state.Enabled）
  "running": true,                   // bool（xray.pid 存在且 /proc/<pid> 在）
  "routing_mode": "bypass_cn",       // string: "bypass_cn" | "global"
  "active_node_id": "node-1",        // string，可为 ""
  "nodes": [                         // []ProxyNode, proxy.go:29-38；无节点为 []/null
    {
      "id": "node-1",                // string
      "name": "VLESS-hk.example.com:443",
      "protocol": "vless",           // "vless"|"vmess"|"trojan"|"shadowsocks"
      "server": "hk.example.com",    // string 主机名
      "port": 443,                   // int
      "link": "vless://...",         // string 原始链接
      "latency_ms": 87,              // int，未测为 0，失败为 -1
      "added_at": "2026-09-24T13:48:00+08:00" // time.Time
    }
  ],
  "bypass_list": ["example.com"],    // []string，恒非 null（proxy.go:1362）
  "bypass_enabled": true,            // bool 排除名单总开关；字段缺省视为 true
  "quic_block": false,               // bool QUIC 收口（缺省 false）
  "ipv6_reject": true,               // bool IPv6 拒止；缺省视为 true；回显的是配置值本身，不乘代理总开关
  "ipv6_udp_block": true,            // bool IPv6 UDP 拒止；缺省视为 true
  "udp_strict": false,               // bool 超级严格模式（缺省 false）
  "node_name": "VLESS-hk.example.com:443", // string 活动节点名
  "protocol": "vless",               // string
  "server": "hk.example.com",        // string
  "port": 443,                       // int
  "node_link": "vless://...",        // string
  "memory_rss_kb": 8192,             // int KB；not running 时为 0
  "latency_ms": 87,                  // int，取活动节点 LatencyMS（无活动节点为 0）
  "last_error": "",                  // string
  "updated_at": "2026-09-24T13:48:00+08:00" // string RFC3339
}
```

### 7.2 `POST /air-api/proxy/toggle`
body `{"enabled": true}` → 成功 `{"ok": true, "enabled": true}`（proxy.go:1415）
- `400` `{"error":"无效的请求参数: <err>"}`；`500` `{"error":"操作失败: <err>"}`（未选节点等，proxy.go:1412）

### 7.3 `POST /air-api/proxy/mode`
body `{"mode":"bypass_cn"}`（仅 `bypass_cn`|`global`）→ `{"ok": true, "mode": "bypass_cn"}`（proxy.go:1447）
- `400` `{"error":"无效的分流模式，支持 bypass_cn 或 global"}`；`500` `{"error":"切换分流模式失败: <err>"}`

### 7.4 `POST /air-api/proxy/node`（新增节点）
请求（三选一：`sub_url` 优先，其次 `link`，再 `text`；可含多行/Base64 订阅文本）
```jsonc
{ "link": "vless://...", "sub_url": "https://...", "text": "多行节点" }
```
成功（proxy.go:1522-1528）
```jsonc
{ "ok": true,
  "added_count": 3,                // int 去重后实际新增
  "total_nodes": 5,                // int
  "active_id": "node-1",           // string
  "active_node": { ...ProxyNode }  // 可为 null
}
```
- ID 生成规则：`node-<unix秒>-<序号>`（proxy.go:760）
- `400 {"error":"无效的请求体"|"缺少节点链接或内容"|<解析错误>}`；订阅拉取失败 `400 {"error":"拉取订阅失败: ..."}`（proxy.go:1460-1486, 795-801）

### 7.5 `POST /air-api/proxy/node/select`
body `{"id":"node-1"}` → `{"ok": true, "active_id":"node-1", "active_node":{...ProxyNode}}`（proxy.go:1576-1580）
- `400 {"error":"缺少节点 ID"}`；`404 {"error":"未找到指定节点"}`；`500 {"error":"应用节点失败: <err>"}`

### 7.6 `POST /air-api/proxy/node/delete`（也接受 **DELETE**）
body `{"id":"node-1"}` → `{"ok": true, "total_nodes": 4, "active_id": "node-2"}`（proxy.go:1624-1628；删空时 `active_id` 为 `""`）
- `400 {"error":"缺少节点 ID"}`

### 7.7 `POST /air-api/proxy/node/rename`
body `{"id":"node-1","name":"香港"}` → `{"ok": true, "id":"node-1", "name":"香港"}`（proxy.go:1669-1673）
- `400 {"error":"缺少节点 ID"|"节点名称不能为空"}`；`404 {"error":"未找到指定节点"}`

### 7.8 `POST /air-api/proxy/node/clear`
无请求体 → `{"ok": true}`（proxy.go:1689）；清空 nodes 与 active_id

### 7.9 `POST /air-api/proxy/test`
body `{"id":"node-1"}`（`id` 可省略/空 → 测当前活动节点）→ 成功（proxy.go:1734-1738）
```jsonc
{ "ok": true, "id": "node-1", "latency_ms": 87 }   // TCP 连接耗时 ms，3s 超时
```
- 失败**仍为 HTTP 200**：`{"ok": false, "error": "节点连接测试失败: ..."}`（proxy.go:1719）或未配置节点时 `{"ok": false, "error":"未配置代理节点"}`

### 7.10 `POST /air-api/proxy/test-all`
无请求体，并发测所有节点并回写 latency。**注意：此分支不写任何响应体**（proxy.go:1740-1791），实际返回 **HTTP 200 空 body**（仅 `Content-Type: application/json; charset=utf-8`）。latency 失败写 -1。

### 7.11 `/air-api/proxy/bypass`
- **GET** → `{"ok": true, "bypass_list": ["example.com"]}`（proxy.go:1801-1804；恒非 null）
- **POST** body `{"bypass_list": ["Example.com:443","https://x.com/y"]}` → 清洗（去 scheme/path/端口、小写、去重）后 `{"ok": true, "bypass_list": [...]}`（proxy.go:1858-1861）
- 可只传 `{"bypass_enabled": true|false}`（部分更新，`*bool`）
- `400 {"error":"无效的请求格式: <err>"}`；`500 {"error":"应用排除名单失败: <err>"}`
- 🔒 **超级严格模式开启期间**：`bypass_enabled=true` 被拒 → `400 {"error":"超级严格模式已开启，排除名单被锁定，不可启用"}`；**名单内容仍可编辑**（`bypass_list` 正常写入）。

### 7.12 `POST /air-api/proxy/udp`（UDP 与 IPv6 策略）
body（可只传其中一项，部分更新）
```jsonc
{ "quic_block": true,          // *bool
  "ipv6_udp_block": true,      // *bool
  "ipv6_reject": true,         // bool 显式设置；null = 清除显式设置、回到默认（拒止）→ 用 json.RawMessage 区分
  "udp_strict": true }         // *bool
```
成功 → `{"ok": true, "quic_block": …, "ipv6_reject": …, "ipv6_udp_block": …, "udp_strict": …}`（回读后的真实值）
- `400 {"error":"缺少参数"}`（四项全缺）；`400 {"error":"ipv6_reject 需为布尔值或 null"}`；`500 {"error":"更新 UDP 策略失败: <err>"}`
- **联动（单请求内原子完成）**：`udp_strict=true` → 强制 `quic_block=true`、`ipv6_reject=true`、`ipv6_udp_block=true`，并把 `bypass_enabled` 置 false（名单内容保留）；`udp_strict=false`（显式关闭）→ 恢复 `bypass_enabled=true`。
- 🔒 **锁定期**：`udp_strict` 已开启时，把 `quic_block` / `ipv6_reject`（含 `null`）/ `ipv6_udp_block` 改成关闭一律 **`400 {"error":"超级严格模式已开启，<项名>被锁定，不可更改"}`**，状态不变；幂等写入锁定值（如 `quic_block=true`）仍返回 200。解锁只有一条路：显式传 `udp_strict=false`。

### 7.13 `GET /air-api/network/speed`（等价 `/air-api/proxy/speed`）
处理于 proxy.go:1317-1339，`proxyManager.ServeHTTP`
```jsonc
{
  "ok": true,
  "proxy_enabled": true,             // bool = state.Enabled && running
  "samples": [                       // []NetworkSpeedPoint, proxy.go:40-48；最多 30 条，2s 间隔
    { "at": "2026-09-24T13:48:00+08:00", // time.Time
      "total_down_bps": 125000000,   // uint64 比特/秒（WAN sipa_eth0 全部）
      "total_up_bps":   34000000,
      "proxy_down_bps": 95000000,    // uint64 比特/秒（AIR_PROXY_STATS）
      "proxy_up_bps":   28000000,
      "direct_down_bps": 30000000,   // uint64 比特/秒（total-proxy，下限 0）
      "direct_up_bps":    6000000 }
  ],
  "last": { /* 同上 NetworkSpeedPoint；无样本时为全零值对象（at 为 0001-01-01T00:00:00Z） */ }
}
```
- 非 GET → `405` + 文本 `{"error":"Method not allowed"}`

---

## 8. `/air-api/charge`

- **GET** / **POST**（+OPTIONS）— `ChargeManager.ServeHTTP` — charge.go:311
- 响应头：`Content-Type: application/json`、`Access-Control-Allow-Origin: *`（charge.go:312-315）；
- 依赖：`/sys/class/power_supply/battery/{capacity,status,voltage_now,current_now}`、`.../charger.0/stop_charge`、`/sys/class/power_supply/sgm4154x-charger/constant_charge_current`、`/webui/traffic.ini`；持久化 `charge_rule.json`（charge.go:54-63）
- OPTIONS → 200 空体（charge.go:317）

**GET 成功 → `ChargeStatus`**（charge.go:330-343, struct :21-32）
```jsonc
{
  "charging_enabled": true,   // bool 硬件充电总开关
  "enabled": false,           // bool 智能保护规则开关
  "start_percent": 20,        // int 恢复充电阈值（≤95）
  "stop_percent": 80,         // int 停止充电阈值（10-100，且 > start_percent）
  "capacity": 88,             // int % 当前电量
  "status": "Charging",       // string 电池状态原文，读取失败 "Unknown"
  "voltage_v": 4.123,         // float64 伏（原始 µV/1e6 取 3 位）
  "current_ma": 1234,         // int 毫安（原始 µA/1000）
  "charging_stopped": false,  // bool 硬件是否已停止充电
  "message": "智能保护未启用，维持正常充电"  // string 中文状态描述（charge.go:250,259,269,275,288,294）
}
```
**POST 请求**（全部可选指针字段）
```jsonc
{ "charging_enabled": true, "enabled": true, "start_percent": 20, "stop_percent": 80 }
```
- 成功：返回与 GET 同结构的 `ChargeStatus`
- `400` + 文本 `{"error":"请求格式无效"}`；其它方法 `405` + 文本 `{"error":"方法不受支持"}`

---

## 9. `/air-api/speedtest`

- **GET** / **POST** / **DELETE** — `speedService.ServeHTTP` — speedtest.go:80
- 依赖：外网 `https://speed.nuaa.edu.cn`（`/backend/empty.php`、`/backend/garbage.php`）速度测试节点"南航·南京"（speedtest.go:20,50）
- 预算：下载 100MiB + 上传 4MiB，下载测量 15s，整体 75s 超时（speedtest.go:16-18,103）

**响应体恒为 `speedResult`**（speedtest.go:22-36）
```jsonc
{
  "download_seconds": 15.0,   // float64 秒
  "download_limited": false,  // bool 是否因跑满 100MiB 提前结束
  "state": "idle",            // string: "idle"|"running"|"done"|"failed"|"cancelled"
  "phase": "",                // string: ""|"latency"|"warmup"|"download"|"upload"
  "download_mbps": 92.5,      // *float64 兆比特/秒，未测为 null
  "upload_mbps":   35.1,      // *float64 兆比特/秒，未测为 null
  "latency_ms":    12.3,      // *float64 毫秒，未测为 null
  "bytes": 1048576,           // int64 本次已传输字节（实时，speedtest.go:77）
  "budget_bytes": 109051904,  // int64 预算 = 100MiB+4MiB
  "node": "南航·南京",         // string 节点名，未测为 ""
  "error": "",                // string；失败为 "测速节点连接失败或超时，请重试"
  "started_at":  "2026-09-24T13:48:00+08:00", // time.Time，未开始为零值
  "finished_at": "0001-01-01T00:00:00Z"       // time.Time，未结束为零值
}
```
- **GET** → 200 当前快照（speedtest.go:83）
- **POST** body `{"confirm": true}`（严格字段，需 `Content-Type: application/json`）→ `202` 快照（speedtest.go:109）
  - `400 {"error":"请确认测速流量"}`（未确认/非 JSON/多余字段）；`409 {"error":"已有测速正在进行"}`；`429 {"error":"请稍后再测"}`（<10s）
- **DELETE** → `202` 快照（触发取消，speedtest.go:116）
- 其它方法 → `405` + `Allow: GET, POST, DELETE`

---

## 10. `/air-api/wifi/power`

- **GET** / **POST** / **PUT** — `wifiRadarService.ServeHTTP` — wifi_radar.go:1092
- 依赖：`/usr/bin/connmanctl technologies|enable/disable wifi|tether wifi on`、`/sbin/lsmod`、`/sbin/modprobe sprdwl_ng`、`/sys/class/leds/wifi_green/brightness`、`/var/lib/connman/settings`、`wpa_cli status`（wifi_radar.go:961-1045）

**GET 成功**（wifi_radar.go:1118-1125）
```jsonc
{
  "enabled": true,             // bool（实为 connman Tethering 状态）
  "tethering": true,           // bool（同 enabled，getWifiPower 两返回值相同）
  "channel": 44,               // int 实测射频信道，取不到默认 44 (wifi_radar.go:583)
  "freq": 5220,                // int MHz
  "mode": "5G",                // string "2.4G"|"5G"
  "ssid": "SZ50_AIR"           // string，取不到为 ""
}
```
**POST/PUT 请求** `{"enable": true}`
- 成功 `{"status":"success","enabled":true,"message":"Wi-Fi 热点已开启"}`（关时 `"已关闭"`，wifi_radar.go:1109-1113）
- `400 {"error":"缺少或无效的 enable 参数"}`；`500 {"error":"<err>"}`

## 11. `/air-api/wifi/channel`

- **GET** / **POST** / **PUT** — 同上 — wifi_radar.go:1129
- 依赖：`wpa_cli scan/status`、`/bin/dmesg`、`/data/vendor/wifi/hostapd/softap.ini`、`connmanctl tethering_channel|tethering_5g_channel`、`/var/lib/connman/settings`、异步 `restartTethering`（wifi_radar.go:1047-1086）

**GET 成功**（wifi_radar.go:1151-1156）
```jsonc
{ "current_channel": 44, "current_freq": 5220, "current_mode": "5G", "current_ssid": "SZ50_AIR" }
```
**POST/PUT 请求** `{"channel": 149, "mode": "5G"}`（`mode` 可空，按 channel≤14 自动判定）
- 成功 `{"status":"success","channel":149,"message":"信道已切换至 149，热点正在重启"}`（wifi_radar.go:1143-1147）
- `400 {"error":"无效的信道参数"}`；`500 {"error":"无效的信道"|"不支持的信道: N"}`（channelToFreq=0，wifi_radar.go:1052,1066）

## 12. `/air-api/wifi/radar`

- **GET**（其它方法 405）— 同上 — wifi_radar.go:1160-1172
- 依赖：多轮 `wpa_cli scan / scan_results`（scanPlan，全频段+5G），5s 结果缓存；带宽解析读 hostapd `ie=` 行（wifi_radar.go:167,178-238,793-864）
- 成功 200 → `RadarResponse`（wifi_radar.go:38-50, 847-859）
```jsonc
{
  "current_channel": 44,        // int
  "current_freq": 5220,         // int MHz
  "current_mode": "5G",         // string "2.4G"|"5G"
  "current_ssid": "SZ50_AIR",   // string
  "recommended_channel": 149,   // int 按当前频段推荐
  "best_channel_24g": 6,        // int
  "best_channel_5g": 149,       // int
  "networks": [                 // []ScannedNetwork, wifi_radar.go:20-29；按 RSSI 降序
    {
      "bssid": "aa:bb:cc:dd:ee:ff", // string
      "ssid": "CMCC-5G",        // string 可空（隐藏 SSID）
      "freq": 5180,             // int MHz
      "channel": 36,            // int
      "band": "5G",             // string "2.4G"|"5G"
      "rssi": -62,              // int dBm（负值）
      "flags": "[WPA2-PSK-CCMP][ESS]", // string 原始 flags
      "bandwidth": 80           // int MHz ∈ {20,40,80,160}（解析失败默认 20）
    }
  ],
  "scores_24g": [               // []ChannelScore, wifi_radar.go:31-36；信道 1..13
    { "channel": 1, "score": 100, "ap_count": 0, "max_rssi": -100 }
  ],
  "scores_5g":  [ /* 同上，5G 可用信道 */ ],
  "timestamp": 1758700080       // int64 Unix 秒
}
```
- 失败（`scan failed: no results`）→ `500 {"error":"scan failed: no results"}`（wifi_radar.go:829,1168）
- `score` 0-100（100 最干净）；`max_rssi` 为该信道最强信号 dBm

---

## 13. `/air-api/wifi-security`

- **GET** / **PUT**（其它方法 405 + `Allow: GET, PUT`）— `securityService.ServeHTTP` — wifi_security.go:241
- 依赖：`/usr/bin/dbus-send … net.connman.Technology`（GetProperties/SetProperty）、回退 `/var/lib/connman/settings`、`wpa_cli -i wlan0 status`（wifi_security.go:72-145）
- 响应体恒为 `securityResult`（wifi_security.go:54-61）
```jsonc
{
  "current": "wpa2",       // string 当前加密: "none"|"wpa"|"wpa2"
  "requested": "wpa2",     // string 请求值（GET 时通常为 ""）
  "state": "done",         // string: "idle"|"applying"|"done"|"failed"
  "error": "",             // string 中文提示，如 "修改失败，已恢复原设置"
  "available": true,       // bool 热点管理服务是否可用
  "enabled": true          // bool 热点是否开启
}
```
- **GET** → 200；服务不可用 → `503` + `{...,"available":false,"error":"热点管理服务不可用"}`
- **PUT** body `{"mode":"wpa2","confirm":true}`（严格 JSON；`mode` ∈ none/wpa/wpa2）
  - `400 {"error":"请选择有效加密方式并确认修改"}`；需密码但未保存 → `400 {"error":"请先保存 8–63 字节的热点密码"}`
  - 异步执行：立即 `202` `state:"applying"`；过程中再次 PUT → `409`（GET 则 200）；已相同 → 200 `state:"done"`；失败 → 后台完成时 `state:"failed"`

---

## 14. `/air-api/system/sfp`

- **GET** / **POST** / **PUT** — `systemService.ServeHTTP` — system.go:99（GET :104，POST/PUT :119）
- 依赖：`/proc/net/sfp/enable`、持久化 `/home/root/admin-auth/sfp.json`（system.go:21,44,72）
- 其它路径 → `404`

**GET 成功**（system.go:110-115）
```jsonc
{ "ok": true, "enabled": false, "status": "0", "name": "紫光展锐 SFP 硬件加速旁路" }
```
**POST/PUT 请求** `{"enabled": true}`
```jsonc
{ "ok": true, "enabled": true, "status": "1" }   // system.go:133-137，无 name 字段
```
- `400` + 文本 `{"error":"invalid json"}`；其它方法 `405` + 文本 `{"error":"method not allowed"}`

---

## 15. `/air-api/credentials`

- **PUT**（仅 PUT）— `credentialsHandler` — credentials.go:82
- 请求 body
```jsonc
{ "old_password": "旧密码",     // 必填，验证身份
  "new_username": "admin",      // 可选，留空=不改（沿用现有用户名）
  "new_password": "新密码" }     // 必填，6~64 字符且不含空白
```
- 成功（credentials.go:152-156）
```jsonc
{ "status": "success", "username": "admin", "message": "凭据已更新，请用新密码重新登录" }
```
- 副作用：写 `credentials.json` → 更新内存哈希 → 轮换会话密钥（**所有旧会话立即失效**，credentials.go:144-150）
- 错误（均为 JSON 文本体 + 对应状态码）：
  - `405 {"error":"method not allowed"}`
  - `400 {"error":"请求格式错误"}`
  - `403 {"error":"当前密码不正确"}`（前有 150ms 延迟）
  - `400 {"error":"新密码长度需为 6~64 个字符"}` / `{"error":"新密码不能包含空白字符"}` / `{"error":"用户名长度需为 1~32 个字符"}`
  - `500 {"error":"读取当前凭据失败"}` / `{"error":"写入凭据失败"}`

---

## 16. `/cgi-bin/traffic.cgi`（上游固件 CGI，非 Go 实现）

网关不拦截，直接反代到 `127.0.0.1:80`（gateway.go:154）。契约取自前端调用方（`ui/inner-pages/*.html`、`ui/air-*.js`）与仓库自带 mock（`.tools/test_proxy_daily_and_device_stats.py`）。

### `GET ?action=get_stats`（流量页 liuliang）
```jsonc
{
  "today_result": "下载: 1.25 GiB | 上传: 120.5 MiB | 总计: 1.37 GiB", // string 中文摘要
  "month_result": "下载: 18.60 GiB | 上传: 2.10 GiB | 总计: 20.70 GiB",// string
  "limit_enabled": "1",       // string "1"=开启 "0"=关闭
  "current_limit": "15",      // string 数值(GiB)
  "flight_status": "已禁用",   // string 含 "已启用"/"已禁用"
  "vnstatd_status": "运行中",  // string "运行中"/"未运行"
  "service_status": "运行中",  // string
  "compare_result": "较昨日 +12%"  // string 可选，比较提示（liuliang.html:842）
}
```
### `GET ?action=get_wifi`（WiFi 页 / 分享二维码 / 概览）
```jsonc
{
  "wifi_enabled": "on",       // string "on"|"off"
  "wifi_ssid": "SZ50_AIR",    // string；"unknown"/空 视为不可用
  "wifi_key": "********",     // string；加密非 none 时必需
  "wifi_mode": "5G",          // string "2.4G"|"5G"
  "wifi_channel": "44",       // string 数字（注意是字符串）
  "wifi_encryption": "wpa2",  // string "none"|"wpa"|"wpa2"
  "sim_status": "SIM1"        // string "SIM1"|"SIM2"|"未知"
}
```
### `GET ?action=get_network_mode`
```jsonc
{ "mode_code": "4g_only", "mode_desc": "仅 4G" }  // 均 string；缺省前端显示 "未知"
```
### `POST`（`Content-Type: application/x-www-form-urlencoded`）
| body | 用途 | 前端读取字段 |
|---|---|---|
| `action=set_limit&limit=15` | 设置流量限制 | `message` |
| `action=toggle_limit` | 开关流量限制 | `message` |
| `action=toggle_flight` | 开关飞行模式 | `message` |
| `action=clear_stats` | 清空统计 | `message` |
| `action=switch_sim&target_sim=SIM2` | 切卡 | `message` |
| `action=switch_network_mode&target_mode=4g_only` | 切网络模式 | `message` |
| `action=switch_wifi_mode&target_mode=5G` | 切频段 | 无（静默） |
| `action=update_wifi_settings&ssid=<url&key=<url>` | 改热点 SSID/密码 | `message` |
| `action=reboot` | 重启（`air-system.js:34` / `system.html:561`） | `status==="success"`, `message` |
| `action=shutdown` | 关机 | `status==="success"`, `message` |

- 成功统一形状：`{"status":"success","message":"..."}`；执行失败/异常时前端回退为 `{"status":"success","message":"操作已执行"}`（`air-system.js:46`）。
- 错误形状（前端读取）：`{"error":"..."}` 或 `{"status":"<非 success>","message":"..."}`。

---

## 附：字段命名/单位速查

| 单位 | 字段 |
|---|---|
| 字节 | `*_bytes`（monitor/traffic/daily）、`bytes`、`budget_bytes` |
| 比特/秒 | `*_bps`（traffic samples、network/speed） |
| 兆比特/秒 | `download_mbps`/`upload_mbps` |
| kbps（限速） | `limit_down_kbps`/`limit_up_kbps` |
| MiB（配额） | `quota_mb` |
| KB（内存） | `memory_rss_kb` |
| 秒 | `connected_seconds`、`uptime_seconds`、`download_seconds` |
| ms | `latency_ms`、`latency_ms`(节点) |
| % | `cpu_percent`、`battery_percent`、`capacity`、`score` |
| °C | `temperatures.*` |
| MHz | `freq`、`current_freq` |
| 时间 | time.Time → RFC3339；`timestamp`(radar) 为 Unix 秒；`updated_at`(proxy) 为 RFC3339 字符串 |
| 可空指针 | `connected_seconds`、`cpu_percent`、`memory`、`storage`、`uptime_seconds`、`battery_percent`、`signal`、`download_mbps`、`upload_mbps`、`latency_ms` → JSON `null` |
