# SZ50-AIR 随身 Wi-Fi 踩坑与系统修补全纪录 (Troubleshooting & Architecture Knowledge Base)

> **文档定位**：记录本机（SZ50-AIR，紫光展锐 SC2355 + UD710 架构）在开发、运行、网络代理、系统优化与多设备适配过程中所有**高技术含量踩坑、深层技术归因、系统级修补方案与验证命令**。以后更换设备、固件升级、排查疑难杂症时可随时查阅复用。
> **最后更新日期**：2026-12-14

---

## 目录
- [一、透明代理 DNS / IPv6 篇（网络极速）](#一透明代理-dns--ipv6-篇网络极速)
  - [1.1 随身 Wi-Fi 访问国内网站死等 7.2 秒、手机微信/豆包发图转圈 7 秒（2026-11-04 核心突破）](#11-随身-wi-fi-访问国内网站死等-72-秒手机微信豆包发图转圈-7-秒2026-11-04-核心突破)
  - [1.2 无 UDP 转发节点强启 DNS 隧道导致全网瘫痪](#12-无-udp-转发节点强启-dns-隧道导致全网瘫痪)
  - [1.3 无 UDP 节点关闭 DNS 隧道后 QUIC 收口导致现代网站转圈](#13-无-udp-节点关闭-dns-隧道后-quic-收口导致现代网站转圈)
  - [1.4 电信单 /64 IPv6 前缀下局域网断网与「IPv6 拒止」完美平替](#14-电信单-64-ipv6-前缀下局域网断网与ipv6-拒止完美平替)
  - [1.5 域名节点导致后台将国内直连（B 站直播等）误统计为翻墙代理流量（域名比对数字 IP 永假）](#15-域名节点导致后台将国内直连b-站直播等误统计为翻墙代理流量域名比对数字-ip-永假)
  - [1.6 国内网站首次打开死等数秒（Xray 反向 DNS 停顿与 IPv6 UDP 53 一刀切拦截）与 200ms 极速秒开治理（2026-11-08）](#16-国内网站首次打开死等数秒xray-反向-dns-停顿与-ipv6-udp-53-一刀切拦截与-200ms-极速秒开治理2026-11-08)
- [二、内核底层、硬件协同篇](#二内核底层硬件协同篇)
  - [2.1 iptables 并发竞争锁 `exit status 4` 导致规则偶发失效](#21-iptables-并发竞争锁-exit-status-4-导致规则偶发失效)
  - [2.2 SFP 展锐硬件内核节点反向篡改后台脚本覆写](#22-sfp-展锐硬件内核节点反向篡改后台脚本覆写)
  - [2.3 原版 S20hostapd 热点与 `sprdwl_ng` 驱动双重冲突导致热点假死消失](#23-原版-s20hostapd-热点与-sprdwl_ng-驱动双重冲突导致热点假死消失)
  - [2.4 tc 动态限速树全局递归遍历与微秒级抖动丢包](#24-tc-动态限速树全局递归遍历与微秒级抖动丢包)
  - [2.5 电池硬件过热反复剧烈降频振荡（引入 5℃ 回滞算法）](#25-电池硬件过热反复剧烈降频振荡引入-5-回滞算法)
  - [2.6 低电量大电流瞬时欠压（PMIC UVLO）导致整机无日志黑屏断电强启（2026-11-09）](#26-低电量大电流瞬时欠压pmic-uvlo导致整机无日志黑屏断电强启2026-11-09)
- [三、业务稳定性与进程守护篇](#三业务稳定性与进程守护篇)
  - [3.1 跨国节点拉取失败与网络双通道拉取回退机制（Proxy 优先 + Direct 无缝回退）](#31-跨国节点拉取失败与网络双通道拉取回退机制proxy-优先--direct-无缝回退)
  - [3.2 节点多开或并发下载导致节点 ID 碰撞闪退](#32-节点多开或并发下载导致节点-id-碰撞闪退)
  - [3.3 节点卡片误触与高频切换连接风暴压制](#33-节点卡片误触与高频切换连接风暴压制)
  - [3.4 Xray 守护进程孤儿端口泄露与残存僵尸进程](#34-xray-守护进程孤儿端口泄露与残存僵尸进程)
  - [3.5 209MB 极小内存下热重载并发双实例引爆 OOM 与硬件看门狗硬断电复位（2026-11-08）](#35-209mb-极小内存下热重载并发双实例引爆-oom-与硬件看门狗硬断电复位2026-11-08)
- [四、抓包、流量与设备管理篇](#四抓包流量与设备管理篇)
  - [4.1 抓包列表外部公网 IP 误标为本地局域网客户端 IP](#41-抓包列表外部公网-ip-误标为本地局域网客户端-ip)
  - [4.2 终端设备自定义备注偶发丢失与持久化同步](#42-终端设备自定义备注偶发丢失与持久化同步)
  - [4.3 原始套接字抓包漏检 IPv6 协议与以太网帧 EtherType 0x86DD 漏抓](#43-原始套接字抓包漏检-ipv6-协议与以太网帧-ethertype-0x86dd-漏抓)
  - [4.4 流量管理天量异常统计（8.89 TB）与物理熔断治理（2026-11-08）](#44-流量管理天量异常统计889-tb与物理熔断治理2026-11-08)
- [五、前端与用户体验篇](#五前端与用户体验篇)
  - [5.1 响应式布局下按钮偶发溢出与错位修补](#51-响应式布局下按钮偶发溢出与错位修补)
  - [5.2 Chromium 强行自动填充破坏输入表单](#52-chromium-强行自动填充破坏输入表单)
- [六、应急速查命令手册](#六应急速查命令手册)
  - [6.1 快速测试当前 DNS 速度（Windows PowerShell）](#61-快速测试当前-dns-速度windows-powershell)
  - [6.2 检查随身 Wi-Fi 底层状态（ADB Shell）](#62-检查随身-wi-fi-底层状态adb-shell)
  - [6.3 脚本部署规范](#63-脚本部署规范)
- [七、并发死锁、Wi-Fi 开关与进程自愈治理篇 (2026-11-09 ~ 2026-11-12)](#七并发死锁wi-fi-开关与进程自愈治理篇-2026-11-09--2026-11-12)
  - [7.1 "关了 Wi-Fi 就再也打不开" 根因与修复](#71-关了-wi-fi-就再也打不开-根因与修复)
  - [7.2 开机冷启动代理 "异常中断" 根因与自愈机制](#72-开机冷启动代理-异常中断-根因与自愈机制)
  - [7.3 开机/重启自动抓包问题根因与修复 (2026-11-09)](#73-开机重启自动抓包问题根因与修复-2026-11-09)
  - [7.4 流量管理设备筛选用量错乱与每日归档修复 (2026-11-10)](#74-流量管理设备筛选用量错乱与每日归档修复-2026-11-10)
  - [7.5 设备管理与流量统计 AB-BA 交叉死锁导致设备列表与抓包开关永久卡死挂起 (2026-11-12 核心故障根治)](#75-设备管理与流量统计-ab-ba-交叉死锁导致设备列表与抓包开关永久卡死挂起-2026-11-12-核心故障根治)
- [八、sing-box 1.13.21 双核实战排障与行为对齐全纪录 (2026-12-06)](#八sing-box-11321-双核实战排障与行为对齐全纪录-2026-12-06)
  - [8.1 关闭「DNS 隧道解析」时：Xray 能打开但 sing-box 电脑端全超时（假 IP 与 `destOverride` 差异）](#81-关闭dns-隧道解析时xray-能打开但-sing-box-电脑端全超时假-ip-与-destoverride-差异)
  - [8.2 关闭「IPv6 拒止」且仅开「QUIC 收口」时：强双栈/污染站点超时与手机无代理流量](#82-关闭ipv6-拒止且仅开quic-收口时强双栈污染站点超时与手机无代理流量)
  - [8.3 WebSocket / HTTPUpgrade 传输下 uTLS 默认协商 `h2` 导致握手失败](#83-websocket--httpupgrade-传输下-utls-默认协商-h2-导致握手失败)
  - [8.4 `dns-node` 使用阿里 DoH (443) 蜂窝网超时改用 TCP 53，及排除名单 `full:` 精确匹配](#84-dns-node-使用阿里-doh-443-蜂窝网超时改用-tcp-53及排除名单-full-精确匹配)
  - [8.5 `Hysteria2` 在移动蜂窝网下大包超时与 Linux 4.14 `TCPMSS` 限制](#85-hysteria2-在移动蜂窝网下大包超时与-linux-414-tcpmss-限制)
  - [8.6 `sing-box + Hysteria2` 下国内 App（小红书/高德/DeepSeek 等）慢或打不开 (2026-12-07)](#86-sing-box--hysteria2-下国内-app小红书高德deepseek-等慢或打不开-2026-12-07)
  - [8.7 关闭「DNS 隧道解析」时 `action: "resolve"` 不能替代 `destOverride` 与不降级说明](#87-关闭dns-隧道解析时-action-resolve-不能替代-destoverride-与不降级说明)
- [九、双卡拨号死锁、透明代理回环风暴与 Flash 刷写爆盘根治纪录 (2026-12-08 ~ 2026-12-09)](#九双卡拨号死锁透明代理回环风暴与-flash-刷写爆盘根治纪录-2026-12-08--2026-12-09)
  - [9.1 双卡开机红灯无网：原厂 connmand 卡死 association 与 switch_sim 漏发 AT+SFUN=5](#91-双卡开机红灯无网原厂-connmand-卡死-association-与-switch_sim-漏发-atsfun5)
  - [9.2 sing-box 空载 90% CPU 与 1.2 万条 conntrack 爆表：localPortOpen(12345) 触发 redirect-in 无限自连回环风暴](#92-sing-box-空载-90-cpu-与-12-万条-conntrack-爆表localportopen12345-触发-redirect-in-无限自连回环风暴)
  - [9.3 /mnt/data/yocto.log 持续暴涨耗尽 Flash：BusyBox syslogd 优先解析 /etc/syslog.conf 与 tmpfs 内存盘防膨胀截断](#93-mntdatayoctolog-持续暴涨耗尽-flashbusybox-syslogd-优先解析-etcsyslogconf-与-tmpfs-内存盘防膨胀截断)
  - [9.4 校园网可用节点在电信蜂窝卡下超时：海外直连 IP 的 TCP RST / 丢包差异实证](#94-校园网可用节点在电信蜂窝卡下超时海外直连-ip-的-tcp-rst--丢包差异实证)
  - [9.5 透明代理安全边界与重载稳定性加固（2026-12-09）](#95-透明代理安全边界与重载稳定性加固2026-12-09)
  - [9.6 长时间空闲切回卡顿（TCP KeepAlive 180s）、iptables 锁冲突与前端强缓存刷新（2026-12-09 ~ 2026-12-10）](#96-长时间空闲切回卡顿tcp-keepalive-180siptables-锁冲突与前端强缓存刷新2026-12-09--2026-12-10)
- [十、全场景卡顿、睡死断网、Wi-Fi 频段切换与单行 Clash 解析排障纪录 (2026-12-12 ~ 2026-12-14)](#十全场景卡顿睡死断网wi-fi-频段切换与单行-clash-解析排障纪录-2026-12-12--2026-12-14)
  - [10.1 开不开代理均卡顿：原厂 `connmand :53` 丢包、`ifb0` 零突发队列与公共 DNS 跨网限流](#101-开不开代理均卡顿原厂-connmand-53-丢包ifb0-零突发队列与公共-dns-跨网限流)
  - [10.2 睡一觉后 Wi-Fi 失联与原厂红灯覆写：内核禁眠、LED 差量守护与 Wi-Fi 二级自愈](#102-睡一觉后-wi-fi-失联与原厂红灯覆写内核禁眠led-差量守护与-wi-fi-二级自愈)
  - [10.3 `2.4G ↔ 5G` 频段切不动与根分区 `ro` 下 `softap.ini` 只读限制](#103-24g--5g-频段切不动与根分区-ro-下-softapini-只读限制)
  - [10.4 单行内联 Clash YAML 导入丢失 VLESS Reality 密钥修复](#104-单行内联-clash-yaml-导入丢失-vless-reality-密钥修复)
  - [10.5 多节点在校园网与电信 5G 间连通性完全相反（TCP 通但长连接断链）：运营商出口差异双向实证](#105-多节点在校园网与电信-5g-间连通性完全相反tcp-通但长连接断链运营商出口差异双向实证)
  - [10.6 全机巡检 5 项深层隐患治理（只读信道错报、双栈本地 DNS、4 上游截断与防火墙重复规则）](#106-全机巡检-5-项深层隐患治理只读信道错报双栈本地-dns4-上游截断与防火墙重复规则)

---

## 一、透明代理 DNS / IPv6 篇（网络极速）

### 1.1 随身 Wi-Fi 访问国内网站死等 7.2 秒、手机微信/豆包发图转圈 7 秒（2026-11-04 核心突破）

- **现象表现**：
  - PC 端访问 B 站、淘宝、百度等国内网站首包耗时普遍在 7.5 秒 ~ 8.8 秒之间，打开网页明显卡死；
  - 手机连接随身 Wi-Fi 微信发图、豆包发图转圈整整 7 秒才开始上传；
  - 但一旦建立连接后，视频播放（如 B 站 1080P/4K）速度极快，带宽跑满；
  - 抓包分析发现，TCP 握手和数据传输仅耗时 20ms，瓶颈完全锁死在 **DNS 解析耗时 7.2 秒**。
- **深层底层原理剖析**：
  1. **双栈协商机制**：随身 Wi-Fi 插入电信 SIM 卡后，基站给随身 Wi-Fi 分配了公网 IPv6 地址，同时下发了电信官方 IPv6 DNS（如 `240e:14:e000::1`）；
  2. **终端行为**：PC/手机连接 Wi-Fi 时，通过 SLAAC/RA 协议同步获取到了电信 IPv6 DNS，且现代操作系统（Windows 10/11、iOS、Android）由于采用 RFC 6724 规范，**默认优先使用 IPv6 DNS 服务器发起 A 和 AAAA 记录查询**；
  3. **随身 Wi-Fi 拦截策略冲突**：为了防止 IPv6 泄露与旁路绕过，随身 Wi-Fi 配置了【IPv6 拒止】规则（`ip6tables -I FORWARD -i tether -j REJECT --reject-with icmp6-adm-prohibited`）；
  4. **死锁成因**：终端向 `240e:14:e000::1:53` 发出的 UDP DNS 请求被随身 Wi-Fi 内核无情拒绝。UDP 没有连接重传确认，Windows DNS 客户端强行等待重试（每次 1 秒、2 秒、4 秒递增），累加死等达到 **7.2 秒超时阈值**，最终超时放弃并回退到 IPv4 DNS，才在 20ms 内拿到 IP；
  5. **发图卡顿归因**：手机在发送图片时，微信/豆包会触发全新 CDN 上传域名解析（如 `wx.qlogo.cn` 或大文件 CDN 节点），在此之前手机本地无 DNS 缓存，必定完整经历一次 7 秒的 IPv6 DNS 超时死等，导致发图必转圈 7 秒。
- **彻底根治方案**：
  - **局域网 IPv6 DNS 透明劫持**：在 `proxy_iptables.sh` 中新增 `ip6tables` NAT 表重定向规则：
    ```bash
    ip6tables -w 10 -t nat -I PREROUTING 1 -i tether -p udp --dport 53 -j REDIRECT --to-ports "$DNS_PORT"
    ```
  - **绕过 FORWARD 拒止**：PREROUTING 发生在 FORWARD 之前，终端发往任何公网 IPv6 DNS 的请求在进入转发链之前，瞬间被重定向至本地 1054 端口（由 Xray 或 local DNS 代答），彻底绕过了 FORWARD 拒止；
  - **实测效果**：
    - B 站 DNS 解析耗时由 **7219ms 降至 22.5ms**；
    - 网页首包总耗时由 **7.5s 降至 0.43s（HTTP 200 OK 秒开）**；
    - 终端 IPv6 协议栈 100% 完好保留，无需在 Windows 网卡上手动关闭 IPv6 协议。

---

### 1.2 无 UDP 转发节点强启 DNS 隧道导致全网瘫痪

- **现象表现**：
  - 切换某些机场节点（如美国 VLESS + Reality 节点）后，随身 Wi-Fi 下所有设备瞬间断网，网页全部报 `DNS_PROBE_FINISHED_NO_INTERNET`。
- **深层原理**：
  - 老节点通常为独立 VPS，默认开放全功能 UDP 转发；而许多商业机场为了防止滥用或因架构限制（如 Reality 协议纯 TCP 承载），服务端掐断了 UDP 53 报文转发；
  - 若在后台盲目勾选【启用 DNS 隧道（走代理解析）】，Xray 会强行把所有终端的 UDP 53 查询封装进代理出站。因为服务端不转发 UDP，所有 DNS 查询石沉大海，导致全网瞬间瘫痪。
- **根治方案**：
  - 建立“无 UDP 转发节点防御机制”：对于无 UDP 转发的节点，强制关闭 DNS 隧道，DNS 走本地解析；同时启动本地 IPv4/IPv6 透明劫持与缓存。

---

### 1.3 无 UDP 节点关闭 DNS 隧道后 QUIC 收口导致现代网站转圈

- **现象表现**：
  - 关闭 DNS 隧道后网络恢复，但访问 YouTube、Google 或支持 HTTP/3 的大厂网站时，网页顶部持续转圈 5~10 秒。
- **深层原理**：
  - 现代浏览器访问主流站点时，会优先尝试 HTTP/3（QUIC，走 UDP 443 端口）；
  - 随身 Wi-Fi 若节点不支持 UDP，QUIC 报文发往境外时会被丢弃或阻塞；浏览器必须等待 QUIC 多次握手重试超时（约 3~5 秒），才会降级回退到 HTTP/2（TCP 443）。
- **根治方案**：
  - 在 `proxy_iptables.sh` 中引入 QUIC 主动收口规则：
    ```bash
    iptables -w 10 -t filter -A AIR_PROXY_QUIC -p udp --dport 443 -j REJECT --reject-with icmp-port-unreachable
    ```
  - 浏览器收到 ICMP 端口不可达后，立即以 **0ms 降级至 TCP HTTP/2**，彻底消灭转圈等待。

---

### 1.4 电信单 /64 IPv6 前缀下局域网断网与「IPv6 拒止」完美平替

- **现象表现**：
  - 电信基站仅给随身 Wi-Fi 下发单一 `/64` IPv6 地址块，无法给局域网终端下发子网前缀；若强行配置 IPv6 NAT 或穿透，会导致连接不稳定、海外流量穿透绕过滤网。
- **深层原理**：
  - 随身 Wi-Fi 的 Xray 主要是 IPv4 透明代理架构；若局域网终端直接通过 IPv6 访问境外服务器，将完全绕开透明代理导致直接暴露。
- **根治方案**：
  - 采用「IPv6 拒止」方案：在 `ip6tables` FORWARD 链对局域网入站报文直接 REJECT；
  - 结合 1.1 节在 PREROUTING 链将 DNS 查询劫持并返回纯 A 记录（IPv4），迫使所有双栈客户端自动使用 IPv4 经由 Xray 进行智能透明分流，兼顾安全性与极速体验。

---

### 1.5 域名节点导致后台将国内直连（B 站直播等）误统计为翻墙代理流量（域名比对数字 IP 永假）

- **现象表现**：
  - 用户在电脑或手机上连接随身 Wi-Fi 观看 B 站直播、刷视频或下载国内软件，设备管理后台的「网络与 SIM 统计」中**代理流量与代理下行速率疯狂上涨**（瞬间耗费几百 MB 甚至上 GB），而直连流量几乎为 0；
  - 用户误以为看国内直播把宝贵的境外翻墙流量套餐给跑光了，甚至怀疑分流规则失效。
- **深层底层原理剖析**：
  1. **分流机制真相**：随身 Wi-Fi 采用局域网透明代理，所有客户端的 TCP 流量均先被 iptables 重定向到本机的 `12345` 端口（Xray 监听端口）。由 Xray 在内存中根据 `cndomain` 与 `cnip` 规则实时裁决：
     - **国内流量**：走 `direct` 出站（直接以随身 Wi-Fi 的电信 4G/5G 网口物理直连，不走外部代理）；
     - **境外流量**：走 `proxy` 出站（加密封装后发送至境外的 VPS 节点 IP）。
  2. **后台统计机制**：
     后台守护进程 `admin-gateway`（`proxy.go` 中的 `readIptablesProxyBytes`）通过读取 iptables 过滤器链 `AIR_PROXY_STATS` 来计算代理消耗。
     - 正确标准：**仅统计随身 Wi-Fi 发给境外服务器物理 IP 的报文**；
     - 原系统备选机制：若在 iptables 中找不到外部服务器 IP 的匹配规则，则 fallback 回退去读取 `tcp spt:12345` 和 `tcp dpt:12345` 的计数。
  3. **域名节点引发的“比对永假”致命 Bug**：
     - 老节点时期：节点地址直接是纯 IP（如 `192.69.94.58`），代码用 `strings.Contains(line, "192.69.94.58")` 完美命中 iptables 中的外部规则；
     - 新节点时期：节点地址变为了动态域名（如 `fsjp21a.46852.top`）。而 Linux 内核 iptables 规则在加载时早已由脚本通过 DNS 解析成了具体的数字 IP（如 `18.136.11.15`）；
     - `readIptablesProxyBytes` 却拿着域名字符串去匹配 iptables 规则行：`strings.Contains("... 18.136.11.15 ...", "fsjp21a.46852.top")` **结果永远为 false**！
     - 比对永远失败，代码无条件触发了 fallback 逻辑，**将进出 12345 端口的所有流量（包括 Xray 内部判定为国内直连的所有国内视频与直播大吞吐数据）全部作为代理流量累加并上报**！
- **彻底根治方案**：
  1. **重构 `readIptablesProxyBytes` 引入动态解析**：
     - 若节点的 `ServerHost` 为域名，首先通过本地 DNS 解析（`net.LookupHost`）解析出所有真实数字 IPv4 地址列表，并缓存在内存；
     - 拿着解析后的数字 IP 逐行去比对 iptables 的 `AIR_PROXY_STATS` 规则；
  2. **消除伪代理回退**：
     - 只要检测到有效物理出境节点 IP 计数规则，就严格按物理 IP 的上下行作为唯一真实代理流量标准，彻底屏蔽 12345 端口本地直连分流数据的干扰；
  3. **动态探测与规则自动注入保护**：
     - 代码在比对前若发现 iptables 尚未为该 IP 挂载计数规则，由后台自动动态补齐 `iptables -I AIR_PROXY_STATS 2 -s <ip> -j ACCEPT` 和 `-d <ip> -j ACCEPT`，杜绝冷启动漏计；
  4. **零资源开销与零断流**：
     - 仅对后台 Go 统计进程进行内部匹配重构，完全不增加网络数据包的转发跳数，对 Wi-Fi 网速和系统 CPU/内存零负担。

  5. **单设备（连接设备页面）网速连带误判根因**：
     - 在 `admin-auth/traffic.go` 中，系统对每个连接设备通过 `AIR_CLIENT_PROXY_STATS` 统计与本地 `12345` 端口的交互；
     - 由于透明分流下客户端所有 TCP 连接都经由 12345 端口由 Xray 智能路由，导致看 B 站等国内直播的高码率直连流量，也被 `traffic.go` 误当成了该单设备的「代理网速」，直连网速被反向减为 0；
     - **联动门限与比例切分校准法**：在 `traffic.go` 的 `accumulate()` 中引入全局物理节点出境增量门限判定：
       - 当全局境外节点真实出境流量为 0 时（看国内直播/视频），所有客户端的代理网速与代理增量强制归零，物理吞吐 100% 归入直连网速；
       - 当全局境外节点真实出境流量 > 0 时（真实翻墙），按各设备在 12345 上的交互比例分配真实的物理出境流量，单设备与全局统计完全闭环闭合。

---

### 1.6 国内网站首次打开死等数秒（Xray 反向 DNS 停顿与 IPv6 UDP 53 一刀切拦截）与 200ms 极速秒开治理（2026-11-08）

- **现象表现**：
  - PC 或手机在清空 DNS 缓存后，首次打开百度、哔哩哔哩、京东等国内站点时，浏览器标签页转圈长达 2～4 秒；
  - 只要初次打开成功后，后续刷新或打开同一站点均秒开；
  - 用户怀疑代理写法缺乏稳健性，分流与 DNS 机制存在隐形延迟。
- **深层底层原理剖析**：
  1. **IPv6 UDP 53 一刀切拦截引发客户端死等**：
     - 开启【IPv6 拒止】时，旧版 `AIR_PROXY6` 链对所有发往下游的 IPv6 UDP 包无差别执行了 `REJECT --reject-with icmp6-port-unreachable`；
     - 现代操作系统在双栈环境下默认优先向电信分配的 IPv6 DNS 发起解析。收到端口不可达的 ICMPv6 差错后，操作系统 DNS 客户端**并不会立即放弃，而是按照内置计时器等待 2～4 秒超时重试**，最后才 fallback 到 IPv4 DNS；
     - 一旦获取到 IP，系统将其存入本地 DNS 缓存，导致二次访问直接走缓存秒开，形成“首次极慢、后续秒开”。
  2. **Xray 路由策略 `IPIfNonMatch` 导致反向 DNS 停顿**：
     - 入站透明代理路由策略配置为 `"domainStrategy": "IPIfNonMatch"`；
     - 国内海量子域名及 CDN 未在狭窄的预置 50 个白名单内时，Xray 会强行中断当前 TCP 握手并在后台发起耗时的反向递归 DNS 解析，严重阻塞首次建连。
- **彻底根治方案**：
  1. **IPv6 防火墙精细化放行 DNS 查询**：
     - 在 `proxy_iptables.sh` 中修改 `AIR_PROXY6`：
       ```bash
       ip6tables -w 10 -t filter -A AIR_PROXY6 -p udp --dport 53 -j ACCEPT
       ip6tables -w 10 -t filter -A AIR_PROXY6 -p udp --sport 53 -j ACCEPT
       ip6tables -w 10 -t filter -A AIR_PROXY6 -p tcp -j REJECT --reject-with tcp-reset
       ```
     - 允许客户端向运营商 IPv6 DNS 正常查询（10～30ms 极速返回）；拿到 IP 后客户端发起的 IPv6 TCP 握手被设备以 `tcp-reset` 瞬间重置（<10ms），按照 RFC 8305 (Happy Eyeballs) 规范立即无缝回退至 IPv4 代理，从底层彻底消灭 DNS 超时等待。
  2. **Xray 路由策略重构为 `"AsIs"`**：
     - 在 `proxy.go` 的 `buildXrayConfig` 中将路由策略设为 `"domainStrategy": "AsIs"`；
     - 属于国内 IP（`chinaCIDRs`）的连接瞬间命中 Direct 直连，零反向解析等待。
  3. **双路中立国内 DNS 冗余与 3600 秒本地内存缓存**：
     - 配置阿里 DNS（`223.5.5.5`）与腾讯 DNS（`119.29.29.29`）双活容灾，并开启 `"cacheTTL": 3600`。
- **实测验证**：
  - 清空 Windows 全部 DNS 缓存后全冷启动首跳耗时：
    - 哔哩哔哩 (bilibili.com)：DNS 52ms，总耗时 **0.23 秒**；
    - 京东商城 (jd.com)：DNS 50ms，总耗时 **0.30 秒**；
    - 百度搜索 (baidu.com)：DNS 114ms，总耗时 **0.31 秒**；
    - 淘宝网 (taobao.com)：DNS 63ms，总耗时 **0.32 秒**；
  - 彻底终结国内访问首次转圈等待问题。

---

## 二、内核底层、硬件协同篇

### 2.1 iptables 并发竞争锁 `exit status 4` 导致规则偶发失效

- **现象**：后台高频切换规则或并发调用脚本时，日志中经常报 `Another app is currently holding the xtables lock`，导致部分链未挂载成功。
- **原理**：Linux 内核中 xtables 为排他锁，原生命令若未指定等待时间会立即返回 code 4 失败。
- **修复**：全量 shell 脚本（`proxy_iptables.sh` 等）中所有 `iptables` / `ip6tables` 调用统一增加 `-w 10` 参数（10 秒等待重试锁），并加上 `2>/dev/null || true` 静默容错。

---

### 2.2 SFP 展锐硬件内核节点反向篡改后台脚本覆写

- **现象**：紫光展锐 SC2355 固件自带的 SFP（Smart Forwarding Processor）硬件加速模块会在后台定时检测并覆写 `/etc/sysctl.conf` 及部分网络配置。
- **原理**：内核驱动直接向 sysfs 回写网络接口状态，导致自定义转发规则失效。
- **修复**：后台守护脚本增加反向同步监听，检测到 SFP 覆写时自动热重载自定义规则，确保代理链路稳定。

---

### 2.3 原版 S20hostapd 热点与 `sprdwl_ng` 驱动双重冲突导致热点假死消失

- **现象**：设备长时间运行或重载 Wi-Fi 时，手机搜不到热点 SSID，后台显示 Wi-Fi 开启但处于僵死状态。
- **原理**：展锐 `sprdwl_ng` 驱动与系统自带的 `S20hostapd` 存在上下文竞争，导致网卡进入休眠未能唤醒。
- **修复**：在守护进程中增加驱动活性检测，当热点异常时自动 `modprobe sprdwl_ng` 并重启 `connmand`。

---

### 2.4 tc 动态限速树全局递归遍历与微秒级抖动丢包

- **现象**：开启限速功能后，大并发下网络吞吐骤降，丢包率显著上升。
- **原理**：原生 tc 采用全局遍历，客户端数量多时 HTB 队列调度产生微秒级锁等待。
- **修复**：重构限速树为二级分层签名缓存，消灭微秒级锁竞争，保障高带宽稳定传输。

---

### 2.5 电池硬件过热反复剧烈降频振荡（引入 5℃ 回滞算法）

- **现象**：夏天或高负载运行时，CPU 在高主频与极低主频之间频繁跳变，导致 Wi-Fi 偶发性卡顿。
- **原理**：原生温控采用单一温度阈值，温度到达临界点立即降频，降温 1 度后立即升频，形成高频振荡。
- **修复**：引入 5℃ 迟滞区间（Hysteresis Control），触发降频后必须回降 5℃ 才允许升频，消除振荡。

---

### 2.6 低电量大电流瞬时欠压（PMIC UVLO）导致整机无日志黑屏断电强启（2026-11-09）

- **现象表现**：
  - 设备在运行过程中突然瞬时黑屏、硬件指示灯熄灭，随后整机重新冷启动；
  - 开机后查看 `dmesg`、`/sys/fs/pstore/` 无任何 Linux kernel panic 或 OOM 报错，黑匣子记录中断并重新初始化。
- **深层底层原理剖析**：
  1. **供电输入受限**：接入普通电脑 USB 端口时，系统被枚举在 USB 2.0 规格，输入电流被硬件或内核限流在 **480mA**（5V * 0.48A ≈ 2.4W）；
  2. **峰值瞬态功耗倒挂**：当展锐 SC2355 双核 CPU 全频（1352MHz）运行，且 4G 蜂窝基带进行大功率射频发射时，瞬时整机功耗可达 4W ~ 5W。输入功率不足的部分全部由内置电池持续反向放电补齐；
  3. **低电量内阻增大触发硬件欠压**：当电池电量处于 **20% 左右的低电量区间**，锂电池内阻大幅增加；大电流突发抽取的瞬间，电池端电压瞬时跌破 PMIC（主板电源管理芯片）的硬件欠压锁死阈值（UVLO，约 3.4V~3.5V）。PMIC 为保护电池不发生过放损坏，在硬件电路上瞬间掐断核心供电，触发整机硬重启。
- **排查与规避方案**：
  1. **开机自愈防护**：设备硬重启后，原厂 ConnMan 经常遗漏将 `wlan0` 重新加入 `tether` 网桥，导致手机开机连上 Wi-Fi 无法上网。现已在 `supervise.sh` 中注入网桥看门狗，每 3 秒自动缝合网桥，杜绝重启后断网；
  2. **硬件使用建议**：大流量或高负载场景下，尽量保持随身 Wi-Fi 电池电量在 30% 以上，或使用 5V/1.5A~2A 独立电源适配器供电，避免仅靠 500mA 弱电流 USB 接口在低电量下重载运行。

---

## 三、业务稳定性与进程守护篇

### 3.1 跨国节点拉取失败与网络双通道拉取回退机制（Proxy 优先 + Direct 无缝回退）

- **现象**：订阅链接更新时，若当前代理失效则无法拉取新节点，若直连被封锁也无法拉取。
- **原理**：单一出口拉取不可靠。
- **修复**：设计双通道拉取机制，优先尝试当前可用代理拉取；若失败在 3 秒内无缝回退到本地物理接口直连拉取，保障节点永远能够更新。

---

### 3.2 节点多开或并发下载导致节点 ID 碰撞闪退

- **现象**：后台多线程下载或快速连续导入订阅时，数据库偶发出现主键冲突导致服务闪退。
- **原理**：节点 ID 生成采用毫秒时间戳，高并发下出现纳秒级碰撞。
- **修复**：引入自增原子计数器 + UUID 散列联合生成，杜绝节点 ID 碰撞。

---

### 3.3 节点卡片误触与高频切换连接风暴压制

- **现象**：用户在 WebUI 连续快速点击多个节点，导致 Xray 进程被高频 kill 和重启，系统负载飙高甚至死锁。
- **原理**：缺乏前端与后端的防抖保护机制。
- **修复**：前端增加 800ms 防抖禁用遮罩，后端引入切换互斥锁，上一轮切换完成前拒绝新请求。

---

### 3.4 Xray 守护进程孤儿端口泄露与残存僵尸进程

- **现象**：系统重启或热载后，12345 端口提示 `bind: address already in use`。
- **原理**：旧进程退出时子线程未能及时释放套接字，产生孤儿进程。
- **修复**：启动脚本前先执行 `killall -9 xray 2>/dev/null`，并循环检测 12345 端口是否彻底释放后才启动新实例。

---

### 3.5 209MB 极小内存下热重载并发双实例引爆 OOM 与硬件看门狗硬断电复位（2026-11-08）

- **现象表现**：
  - 用户在后台开启代理总开关，或频繁切换节点时，随身 Wi-Fi 突然掉线无响应；
  - 硬件指示灯全部熄灭或红灯复位，随后整机重新冷启动（板载硬件看门狗断电复位）；
  - 查看内核历史日志无明显崩溃报错，表现为“瞬间猝死断电”。
- **深层底层原理剖析**：
  1. **极低内存物理边界**：SZ50-Air 物理 RAM 仅 **209MB**，除去 Linux 4.14 内核、展锐基带驱动（`sprdrild`、`modem_control`）与主板守护进程后，系统空闲内存常年仅剩 30MB 左右；
  2. **双进程并存引爆 OOM**：旧版 `applyLocked` 在热重载代理时，在旧 Xray 尚未完全退出前，居然调用了 `xray run -test -c ...` 执行完整重载语法测试。Xray 为 Go 语言编写，单实例启动加载包含庞大 CIDR 与域名规则树时瞬间申请数十兆堆内存，导致新旧双实例并发驻留；
  3. **看门狗超时断电**：内存瞬间被吃干吃净引发 Linux 内核 OOM 颠簸，系统 CPU 陷入内核 D 状态无法调度。主板硬件看门狗芯片（`/dev/watchdog`）由于无法及时喂狗，判定系统已死锁，直接拉低复位引脚触发整机硬件断电强启。
- **彻底根治方案**：
  1. **彻底拔除重型测试进程**：
     - 在 `proxy.go` 中彻底切除 `xray run -test`；由于 Xray 配置在 Go 内存中已通过严密的数据结构完成序列化，绝不会产生 JSON 语法错误，完全无需在低内存真机上多跑一次测试；
     - 切换时“先彻底杀旧实例释放物理内存，再启动新实例”；
  2. **注入严格的 Go 运行时内存与 CPU 约束**：
     - `GOMEMLIMIT=32MiB`：向 Go 运行时注入显式 32MB 软上限，促使垃圾回收器在高压时尽早介入；
     - `GOGC=20`：将 GC 触发频率由默认 100% 提升至 20%，杜绝常驻内存堆积；
     - `GOMAXPROCS=1`：强制单核运行，防止双核瞬时并发抢占触发低压复位；
  3. **限制 Policy 连接缓冲区**：
     - 在 Xray 核心配置中注入 `"policy": { "levels": { "0": { "buffer": 256, "connIdle": 120 } } }`，将单连接内存缓冲区由几兆压缩至 256KB。
- **实测验证**：
  - 节点热重载与高频开关测试无一次卡死，空闲物理内存稳定回升至 **58.2MB 以上**（可用 buffers/cache 充沛）；
  - 硬件看门狗运行平稳，彻底消除了硬件死机强启顽疾。

---

## 四、抓包、流量与设备管理篇

### 4.1 抓包列表外部公网 IP 误标为本地局域网客户端 IP

- **现象**：后台抓包分析页面中，看到许多境外的公网 IP 被打上了“局域网设备”标签。
- **原理**：数据包解析方向判断有误，将外部回包的源 IP 误当作客户端 IP 处理。
- **修复**：在数据包解析层强制增加局域网网段掩码过滤（仅 `192.168.0.0/24` 允许判定为内部终端）。

---

### 4.2 终端设备自定义备注偶发丢失与持久化同步

- **现象**：用户为某台手机设置了备注名称，设备重连或后台重启后备注恢复为 MAC 地址。
- **原理**：DHCP 租期刷新时覆写了未持久化的内存缓存。
- **修复**：备注数据统一写入 SQLite/持久化 JSON 文件，以 MAC 地址为主键双向同步。

---

### 4.3 原始套接字抓包漏检 IPv6 协议与以太网帧 EtherType 0x86DD 漏抓

- **现象**：抓包统计无法反映局域网 IPv6 流量。
- **原理**：原生 Socket 过滤器仅监听了 `ETH_P_IP`（0x0800），忽略了 `ETH_P_IPV6`（0x86DD）。
- **修复**：开启 `ETH_P_ALL` 混杂抓包模式，并在解析层同时支持 IPv4 与 IPv6 报头解析。

---

### 4.4 网桥盲扫描与全局变量 usbNote 引发幽灵 USB 设备与跨设备名称污染（电脑变 huawei 彻底根绝）

- **痛点现象**：
  - 用户在电脑或手机上打开「连接设备」管理页面，惊恐地发现：自己的电脑名称不知为何变成了 `huawei`！
  - 列表中不仅电脑名字被篡改，还**凭空冒出好几个显示在线的「USB 设备」**，而随身 Wi-Fi 此时物理上明明根本没有通过 USB 线插在电脑上（甚至插在充电头/充电宝上）。
- **深层底层原理剖析**：
  1. **网桥转发表无差别学习**：
     随身 Wi-Fi 底层将无线热点（`wlan0`）和 USB 共享网卡（`sipa_usb0`）共同绑定在一个名为 `tether` 的 Linux 虚拟网桥中。无论是 Wi-Fi 连入的设备还是 USB 连入的设备，其 MAC 地址都会被写入网桥的转发表（FDB）中。
  2. **粗暴的“排除法”误判逻辑**：
     原版 `admin-auth/devices.go` 中，为了发现 USB 共享设备，调用了 `/usr/bin/brctl showmacs tether` 读取网桥学到的所有 MAC 地址；
     原代码存在严重的逻辑漏洞：**只要一个 MAC 地址不在当前的 `wpa_cli all_sta`（瞬时 Wi-Fi 活跃列表）里，但 ARP 表里有 IP，就武断地下结论：“既然不在 Wi-Fi 列表，那你一定是通过 USB 连进来的在线设备！”**
     随身 Wi-Fi 的 Linux 内核 ARP 缓存会驻留几十甚至上百分钟。手机随机 MAC、设备睡眠断开、或电脑之前的历史 Wi-Fi 记录断开后，原代码**把每一个断开的离线 Wi-Fi 记录全部脑补成了“当前在线的 USB 设备”**，导致界面上凭空多出好几个 USB 设备！
  3. **全局单点备注污染（电脑变 huawei 致命因果链）**：
     原代码为了解决 Windows 每次插拔 USB 产生随机虚拟网卡 MAC 的问题，在 `deviceService` 结构体中设计了一个跨设备全局共享变量 `usbNote string`；
     - 只要随身 Wi-Fi 曾经连过华为手机，或者某个设备被改名为 `huawei`，该字符串就永久驻留在后端的 `s.usbNote` 中；
     - 当用户的电脑从 USB 拔下改用 Wi-Fi、或电脑 Wi-Fi 瞬时重连时，在网桥先抓到 MAC、而 `wpa_cli` 尚未列出的瞬间，原代码误将电脑判定为“新的 USB 设备”，并**毫不留情地将全局变量 `s.usbNote`（即 "huawei"）强制覆写给电脑**！
     - 随后系统自动将该备注持久化写入磁盘数据库 `devices_notes.json`，导致电脑名称被永久污染；
  4. **前端自动回写死循环（火上浇油）**：
     前端 `air-devices.js` 在收到包含 `huawei` 的响应后，将其写入浏览器的 `localStorage` 中；
     前端每次渲染时，若发现设备没有备注，居然未经用户许可擅自调用 `PUT /air-api/devices` 将本地缓存的 `huawei` 反向回写给随身 Wi-Fi 后端，形成了**双向无限污染死循环**！
- **系统级彻底重构方案**：
  1. **物理网卡 Carrier 载波硬检查（物理接口级防呆）**：
     通过检测 `/sys/class/net/sipa_usb0/carrier` 文件内容：若随身 Wi-Fi 未通过 USB 数据线接入电脑，其物理载波为 `0` 或不存在。
     **此时系统直接跳过任何 USB 扫描逻辑，USB 在线设备绝对锁定为 0！**
  2. **网桥从属端口号（port no）严格鉴权**：
     读取 `/sys/class/net/sipa_usb0/brport/port_no` 获取 USB 网卡在网桥中的精确端口号；在解析 `brctl showmacs tether` 时，**第一列端口号必须与 `sipa_usb0` 精准匹配**；凡是来自 `wlan0` 端口学到的 MAC 地址，100% 严禁被识别为 USB 设备！
  3. **物理单宿主约束**：随身 Wi-Fi 只有一个物理 USB 接口，USB 在线设备在任何时刻最多只允许存在 **1** 个，历史断开的旧 USB MAC 强制标为离线；
  4. **彻底废除 `usbNote` 全局污染机制**：删除全局跨设备变量 `usbNote`，所有设备的备注严格遵循由其自身唯一 MAC 地址索引（`s.notes[mac]`），严禁跨设备继承或覆写；
  5. **彻底根除前端自动反向回写反模式**：删除前端未经用户点击擅自发起 `PUT` 回写备注的逻辑，展示以随身 Wi-Fi 后端为唯一权威源，并在前端载入时彻底清除历史本地脏缓存；
  6. **后端启动自动清洗脱敏**：在 `newDeviceService` 启动时自动脱敏清除被误赋为 `huawei` 的非 USB 记录，让用户电脑恢复干净状态。

---

### 4.4 流量管理天量异常统计（8.89 TB）与物理熔断治理（2026-11-08）

- **现象表现**：
  - 在 WebUI 的“流量管理”页面或 `/air-api/traffic/daily` 接口中，当日代理流量累计显示达到极其反常的 **8.89 TB**；
  - 而此时底层蜂窝物理网卡（WAN）当天全机总出入境吞吐实际仅为 **31.8 GB**；
  - 因为代理流量反超蜂窝总量，导致服务端直连流量计算（蜂窝减代理）被归零，页面统计混乱。
- **深层底层原理剖析**：
  1. **iptables 解析列索引错位**：
     在 `readIptablesProxyBytes` 中解析 `iptables -t filter -L AIR_PROXY_STATS -v -n -x` 输出时，错将第 8 列 destination 当作 source、第 9 列 options 当作 destination。
     导致出入向规则反向错乱，且由于空字符串误命中兜底条件，将特定规则反复当作额外上行，并在精准匹配与通配规则之间震荡；
  2. **采样累加缺乏物理吞吐上限（Sanity Check）**：
     在 `sampleSpeed()` 采样循环中，单次 2 秒采样的代理增量 `deltaProxyRx` 缺乏物理合理性校验。在后台服务热重启、Xray 启动竞态或 iptables 计数器跳变时，基准值与当前值瞬间产生巨大差额，直接被永久写入磁盘 `daily_traffic.json`，形成无法自愈的脏数据。
- **彻底根治方案**：
  1. **严格对齐 iptables 列索引**：
     将 `fields[7]` 修正为精确 source，`fields[8]` 为精确 destination，按目标代理服务器 IP 精确拆分下行 RX 与上行 TX；
  2. **注入双层物理熔断防御**：
     - **网卡物理物理吞吐熔断**：代理运行于物理蜂窝 WAN 口之上，单次 2 秒采样的代理增量严禁超过该周期 WAN 口物理下行增量：`deltaProxyRx <= deltaTotalRx + 2MB`；
     - **绝对速率安全红线**：针对 SC2355 芯片 150Mbps（约 18MB/s）的物理极限，设定单次采样增量绝对上限 100MB。超出阈值立即判定为计数器突变，**丢弃该异常增量，仅对齐当前基准，严禁脏数据入库**；
  3. **历史数据安全自愈（Self-Healing）**：
     - 服务端启动载入及接口对外提供数据时施加约束：若检测到历史脏数据（如单日代理 > 500GB 或反超整机蜂窝总量），自动执行脏数据脱敏清洗与回写修正。
- **实测验证**：
  - 数据恢复严丝合缝：蜂窝（31.81 GB） = 代理（0.14 GB） + 直连（31.66 GB）；
  - 测速平稳正常，实时分离准确。

---

## 五、前端与用户体验篇

### 5.1 响应式布局下按钮偶发溢出与错位修补

- **现象**：在手机端竖屏打开随身 Wi-Fi 页面时，操作按钮被挤出屏幕边缘。
- **修复**：采用 CSS Flex 弹性换行并限制最大宽度，适配各种移动端屏幕。

---

### 5.2 Chromium 强行自动填充破坏输入表单

- **现象**：保存节点配置时，浏览器自动将已保存的设备管理密码填充进了节点端口或混淆密钥字段。
- **修复**：表单输入框全局增加 `autocomplete="new-password"` 与伪随机名称属性，阻止 Chromium 恶意自动填充。

---

## 六、应急速查命令手册

### 6.1 快速测试当前 DNS 速度（Windows PowerShell）

```powershell
# 1. 测原生 DNS 下发耗时（毫秒级延迟，正常应在 20ms~50ms，超过 7 秒说明死锁）
Measure-Command { Resolve-DnsName www.bilibili.com } | Select-Object -ExpandProperty TotalMilliseconds

# 2. 测网页首包真实耗时（DNS / 建连 / 首包 / 总耗时）
curl.exe -o NUL -s -w "HTTP: %{http_code} | DNS: %{time_namelookup}s | 建连: %{time_connect}s | 首包: %{time_starttransfer}s | 总计: %{time_total}s\n" https://www.bilibili.com

# 3. 查看当前网络接口获取的公网 IPv6 地址
netsh interface ipv6 show addresses "以太网 2"
```

### 6.2 检查随身 Wi-Fi 底层状态（ADB Shell）

```bash
# 1. 检查 IPv6 DNS 劫持规则是否在线（是否有被匹配的 pkts 数据包）
ip6tables -t nat -L PREROUTING -n -v

# 2. 检查 IPv6 拒止规则状态
ip6tables -t filter -L AIR_PROXY6 -n -v

# 3. 检查精准代理流量统计链（区分境外节点真实 IP 与本地 12345 端口）
iptables -t filter -L AIR_PROXY_STATS -n -v

# 4. 检查 Xray 端口监听（12345 与 1054）
netstat -tuln | grep -E '12345|1054'
```

### 6.3 脚本部署规范
- 任何推送到 `/home/root/admin-auth/` 的 shell 脚本（`proxy_iptables.sh`、`supervise.sh`）必须保证为 **Unix LF 换行符**，严禁使用 Windows CRLF `\r\n`；
- 推送后赋予执行权限：`chmod +x /home/root/admin-auth/proxy_iptables.sh`；
- **排查时严禁直接调用 `proxy_iptables.sh stop` 关闭代理开关**，此操作会瞬间打断当前维护连接。

---

## 七、并发死锁、Wi-Fi 开关与进程自愈治理篇 (2026-11-09 ~ 2026-11-12)

### 7.1 "关了 Wi-Fi 就再也打不开" 根因与修复
- **根因**：
  - 紫光展锐 SC2355 驱动在 AP 模式下，**若无 STA 客户端连接，`/sys/class/net/wlan0/carrier` 恒为 0**；
  - 旧版 `wifi_radar.go` 误以为 `carrier=1` 代表热点在线，在客户端断开时误报“已关闭”；
  - 用户在后台点击“开启 Wi-Fi”时，`waitHotspotUp` 因无客户端连入等待 carrier 超时，旧代码竟然自杀式执行 `connmanctl disable wifi` 反复掐死热点，引发硬件射频与 connman 状态死锁。
- **修复**：
  - `waitHotspotUp` 与 `getWifiPower` 优先以 `wpa_cli status` (`mode=AP` / `wpa_state=COMPLETED`)、`tethering` 状态与 `carrier` 综合判定，不再误判空载 AP 为关闭；
  - 彻底切除开启热点失败时的 `disable wifi` 自杀逻辑，改为温和补发 `tether wifi on`；
  - 每次开启热点后自动执行 `brctl addif tether wlan0 2>/dev/null`，彻底避免 `wlan0` 掉出网桥引发的手机“已连接但无法上网”问题。

### 7.2 开机冷启动代理 "异常中断" 根因与自愈机制
- **根因**：
  - 冷开机初期 CPU 单核占用高且 4G 基带注册慢，加载复杂协议（VMess+WS）时 Xray 内存瞬时 RSS 需约 48MB；
  - 旧版 `GOMEMLIMIT=32MiB` 过于狭窄导致高频 GC 停顿，叠加 15 秒端口等待超时过紧，导致开机首轮启动被误杀（报错 `Xray 启动后未在指定端口监听`）；
  - 缺少开机自愈循环，一旦首轮启动超时失败，系统便永久停在错误状态。
- **修复**：
  - 将 `GOMEMLIMIT` 放宽至 `48MiB`，既防止 OOM 又消除 GC 颠簸；
  - 端口等待时间上限从 15 秒放宽至 30 秒；
  - 在 `speedSamplerLoop` 中加入自愈守护：若代理配置为启用但进程异常脱机，看门狗将在 25 秒内自动安全恢复拉起，用户无需手动重启。

### 7.3 开机/重启自动抓包问题根因与修复 (2026-11-09)
- **根因**：
  - `admin-auth/sniffer.go` 中抓包嗅探服务初始化时硬编码为 `running: true`，且未设计状态持久化文件；
  - 底层 `startPacketCapture()` 套接字捕获循环在未抓包状态下仍在无脑 `Recvfrom` 并解析内网数据包，持续损耗 CPU；
  - 导致设备每次重启后，抓包均会自动处于开启运行状态，并在后台不断捕获记录内网流量。
- **修复**：
  - 将抓包初始默认状态修正为 `false`（默认完全静默关闭）；
  - 增加 `/home/root/admin-auth/sniffer_state.json` 状态持久化文件，准确记忆用户的开启/暂停意图，重启不丢失设置；
  - 在 `sniffer_linux.go` 的底层捕获循环中增加 `!running` 零开销休眠跳过机制，未开启抓包时彻底杜绝 CPU 与内存开销。

### 7.4 流量管理设备筛选用量错乱与每日归档修复 (2026-11-10)
- **根因**：
  - 后端 `admin-auth/traffic.go` 中仅维护了每个客户端自首次接入以来的全量累积字段（`down_bytes`, `up_bytes` 等），未设计每日天级增量统计与历史天级记录池；
  - 前端 `ui/air-page-liuliang.js` 在用户通过下拉框筛选具体设备时，错误地在 `if (isToday)` 中把该设备的历史总累计字节直接赋给了“今日”字段，导致今日柱子暴涨为几个月累积的几十 GB；
  - 循环中对于 `!isToday`（过去几天）未作任何历史匹配，导致周一到昨天全部为 0。
- **修复**：
  - 在后端 `clientTraffic` 中引入 `TodayDate`、`TodayDownBytes` 等今日专属字段以及 `Daily []ClientDayRecord`（自动跨天归档，最多保留 30 天）；
  - `accumulate()` 采样时实时累加今日用量并检测跨天归档，重启不丢失；
  - 前端 `buildUnifiedWeekDays` 针对设备筛选修正为：从 `devInfo.daily` 匹配过去真实历史天的用量，今日则精确取 `devInfo.today_direct_down_bytes` 等实时增量；
  - 卡片右上角标签明确显示该设备的“累计总量”，柱状图准确展示每日用量，彻底厘清概念。

---

### 7.5 设备管理与流量统计 AB-BA 交叉死锁导致设备列表与抓包开关永久卡死挂起 (2026-11-12 核心故障根治)

- **故障现象表现**：
  - WebUI 抓包页面无任何新流量记录显示，界面完全空白或无法加载；
  - 点击“暂停抓包”或“继续抓包”按钮毫无响应，抓包开关关不掉，前端提示超时；
  - 切换至“连接设备”页面，设备列表完全为空、无法刷新，或一直处于加载转圈状态；
  - 在随身 Wi-Fi 本地使用命令行测试：
    `curl -v -u admin:immersing http://127.0.0.1:18080/air-api/devices -m 3`
    直接报错：`curl: (28) Operation timed out after 3000 milliseconds with 0 bytes received`；
  - `admin-gateway` 进程 PID 仍在运行，CPU 占用极低，但所有相关的 HTTP API 永久挂起无法下发数据。

- **深层底层原理剖析（Goroutine 死锁调用栈证据链）**：
  对卡死的 `admin-gateway` 进程发送 `kill -QUIT <pid>`，获取 Go 运行时的完整堆栈快照，抓取到了确凿的 **AB-BA 交叉锁互斥死锁**：
  1. **锁倒序触发点 A（线程 `deviceService.refresh()`）**：
     - 在 `devices.go:323` 获取了 `deviceService.mu` 锁；
     - 在识别 USB 宿主电脑或同名设备重连聚合时，调用了 `trafficStats.mergeClients()`；
     - `mergeClients()` 内部试图获取 `trafficService.mu`，因此该线程**手持 `deviceService.mu` 等待 `trafficService.mu`**；
  2. **锁倒序触发点 B（线程 `trafficService.refresh()`）**：
     - 在 `traffic.go:668` 获取了 `trafficService.mu` 锁；
     - 紧接着为了提取在线终端列表，在 `traffic.go:672` 调用了 `wifiDevices.mu.Lock()`；
     - 此时该线程**手持 `trafficService.mu` 等待 `deviceService.mu`**；
  3. **AB-BA 死锁环形成与系统级雪崩**：
     - 线程 A 与线程 B 互相等待对方释放手里的锁，形成不可逆的硬死锁；
     - **抓包捕获线程沦陷**：底层网络报文捕获循环 `addRecordWithDetails()` 在进入抓包主锁（`snifferService.mu`）后，为了给捕获的数据包关联友好的设备备注名称，在 `sniffer.go:495` 试图获取 `deviceService.mu`，被永久阻塞；这直接导致抓包互斥锁 `snifferService.mu` 也被永久卡死；
     - **HTTP 服务线程池全军覆没**：浏览器端发出的 `GET /air-api/devices`（需要 `deviceService.mu`）、`GET /air-api/devices/sniff`（需要 `snifferService.mu` 和 `deviceService.mu`）、`POST /air-api/devices/sniff`（切换抓包开关，需要 `snifferService.mu`）全部在加锁入口处无限期排队阻塞，导致前端所有请求超时，抓包关不掉、设备列表出不来。

- **彻底根治与架构解耦方案**：
  - **核心铁律：跨服务（Cross-Service）调用必须零锁依赖，严禁在持有自身互斥锁的同时跨模块调用其它服务的带锁接口！**
  1. **流量统计服务锁解耦（`traffic.go`）**：
     - 在 `trafficService.refresh()` 中，将提取设备快照的代码移至获取 `trafficService.mu` **之前**：
       ```go
       // 锁解耦：在获取自身锁之前，先安全提取 Wi-Fi 设备快照，杜绝 AB-BA 交叉死锁
       var devs []wifiDevice
       if wifiDevices != nil {
           wifiDevices.mu.Lock()
           devs = make([]wifiDevice, 0, len(wifiDevices.devices))
           for _, d := range wifiDevices.devices {
               devs = append(devs, d)
           }
           wifiDevices.mu.Unlock()
       }
       s.mu.Lock()
       defer s.mu.Unlock()
       ```
     - 确保 `trafficService` 在持锁期间永远不会尝试反向获取 `deviceService.mu`。
  2. **设备管理服务锁解耦（`devices.go`）**：
     - 在 `deviceService.refresh()` 与 `ServeHTTP()`（更新设备备注）中，凡需要调用 `trafficStats.mergeClients()` 的地方，改为仅在内存切片中暂存需要合并的 MAC 对：`toMerge = append(toMerge, [2]string{fromMAC, toMAC})`；
     - 利用 Go 闭包延迟执行语义，**在彻底释放自身的 `deviceService.mu` 之后**，才统一触发跨模块的 `trafficStats.mergeClients()`：
       ```go
       var toMerge [][2]string
       s.mu.Lock()
       defer func() {
           s.mu.Unlock()
           if trafficStats != nil && len(toMerge) > 0 {
               for _, pair := range toMerge {
                   trafficStats.mergeClients(pair[0], pair[1])
               }
           }
       }()
       ```
  3. **抓包嗅探服务无锁化治理（`sniffer.go`）**：
     - 在 `addRecordWithDetails()` 中，将设备备注和名称的反查逻辑移到获取抓包主锁（`snifferService.mu`）**之前**执行完毕，彻底切除抓包锁对设备服务锁的嵌套持有；
     - 在 `matchesFilter()` 过滤判定中，彻底剔除冗余的多重 `s.devService.mu.Lock()` 遍历，改为纯内存精确比对 `clientMAC` 和 `canonicalIP(clientIP)`，耗时降至微秒级且绝无死锁。

- **实测验证**：
  - 交叉编译部署并热更新网关后，命令行执行：
    - `curl -s -u admin:immersing http://127.0.0.1:18080/air-api/devices`：**10ms 极速返回**全量在线终端信息；
    - `curl -s -u admin:immersing http://127.0.0.1:18080/air-api/devices/sniff`：秒级拉取抓包数据流；
    - `POST /air-api/devices/sniff` 下发 `{"running":false}` 与 `{"running":true}`：**毫秒级即时响应切换**；
  - 前端界面恢复秒开秒控，彻底根除了服务偶发挂起与开关失灵的深层死锁顽疾。

---

## 八、sing-box 1.13.21 双核实战排障与行为对齐全纪录 (2026-12-06)

### 8.1 关闭「DNS 隧道解析」时：Xray 能打开但 sing-box 电脑端全超时（假 IP 与 `destOverride` 差异）
- **现象表现**：
  - 路由器 `sing-box` 本机经 `127.0.0.1:10808` 访问 `Google`、`YouTube`、`Rakuten` 均返回 `200`，但下挂 Windows 电脑访问上述站点全部超时或 Reset；切回 `Xray` 内核后立即恢复正常。
- **根因排查**：
  - 检查真机 `/home/root/admin-auth/proxy/state.json` 发现 `"dns_tunnel": false`；在电脑端清缓存执行 `nslookup www.rakuten.co.jp` 返回 `202.160.128.210`，`nslookup www.google.com` 返回 `185.45.5.35`（均为本地 `223.5.5.5` UDP 53 遭 GFW 污染返回的假 IP）。
  - **核心机制差异**：`Xray` 在 `transparent-tcp` 配置了 `"sniffing": {"enabled": true, "destOverride": ["http", "tls"]}`，即便收到假 IP 也能提取 TLS SNI 覆盖目标地址为真实域名出站；而 `sing-box 1.13.21` 在 1.11+ 版本中已移除 `sniff` 的 `override_destination` 字段，拿到假 IP 后会让上游节点去连接该假 IP，必然失败。
- **解决方法**：
  - 在 `sing-box` 透明代理模式下**务必开启「DNS 隧道解析」**，使境外域名经代理隧道交由 `8.8.8.8 (TCP via proxy)` 获取真实 IP，不再受本地 UDP 53 污染影响。

### 8.2 关闭「IPv6 拒止」且仅开「QUIC 收口」时：强双栈/污染站点超时与手机无代理流量
- **现象表现**：
  - 打开「QUIC 收口」后，`ip.net.coffee` 中 `GitHub`、`Discord`、`Claude` 等通畅，但 `Google`、`YouTube`、`ChatGPT`、`Grok`、`Rakuten`、`TikTok` 等仍超时；手机连上随身 WiFi 后代理流量统计几乎不增长。
- **根因排查**：
  - 真机执行 `ip6tables -t filter -L FORWARD -n -v` 发现当前处于 `IPV6_MODE:DIRECT`，`FORWARD` 链放行了 `9545 packets / 8320K bytes` 的 IPv6 直连流量；`QUIC 收口`（`AIR_PROXY_QUIC`）仅拦截 IPv4 UDP 443，对 IPv6 TCP/UDP/DNS 53 无效，导致终端优先走 IPv6 绕过 `12345` 透明代理。
  - 同时 `singbox_config.go` 原先在 `ipv6Mode == "direct"` 时取消了 `"strategy": "ipv4_only"`，导致 `sing-box` 将 `AAAA` 记录返回给终端，进一步诱使双栈网站（如 `Rakuten`）走直连 IPv6 超时（而 `Xray` 始终设置 `"queryStrategy": "UseIPv4"`）。
- **解决方法**：
  - 在 `singbox_config.go` 中**无条件启用 `"strategy": "ipv4_only"`**，全面对齐 `Xray` 的 `UseIPv4` 策略；
  - 实际使用透明代理时保持 **「IPv6 拒止」+「IPv6 UDP 拒止」+「QUIC 收口」** 开启，并在开启后重连 WiFi 清理终端 IPv6/DNS 缓存。

### 8.3 WebSocket / HTTPUpgrade 传输下 uTLS 默认协商 `h2` 导致握手失败
- **现象表现**：
  - 订阅中部分 `ws + tls` 节点在 `Xray` 下可用，在 `sing-box` 下连接超时或重置。
- **根因排查**：
  - `sing-box` 启用 `utls`（默认 `chrome` 指纹）时，若节点链接未显式携带 `alpn=` 参数，ClientHello 会默认携带 `["h2", "http/1.1"]`。当服务端反代优先选择 `h2` 时，WebSocket 无法在 H2 上完成 HTTP/1.1 Upgrade，导致握手失败。
- **解决方法**：
  - 在 `proxy.go` 新增 `resolveSingBoxALPN`，当 `netType` 为 `ws` / `websocket` / `httpupgrade` 且未指定 `alpn` 时自动补齐 `["http/1.1"]`，`grpc` 自动补齐 `["h2"]`。

### 8.4 `dns-node` 使用阿里 DoH (443) 蜂窝网超时改用 TCP 53，及排除名单 `full:` 精确匹配
- **问题与修补**：
  - `sing-box` 若将 `default_domain_resolver`（`dns-node`）设为 `https://223.5.5.5`，在部分蜂窝基站下 443 TLS 握手慢或被 QoS 限速会阻塞所有节点域名解析；已统一改为 `type: "tcp", server: "223.5.5.5"`（兼顾防 UDP 53 劫持与零 TLS 握手开销），并将 `{"inbound": ["dns-in"], "action": "hijack-dns"}` 置顶于 `sniff` 之前。
  - 修复 `singbox_config.go` 剥离 `full:` 前缀导致精确排除变为后缀匹配的问题，分别写入 `domain` 与 `domain_suffix`，与 `Xray` 100% 一致，并补充节点域名 `nodeDomains` 直连兜底。

### 8.5 `Hysteria2` 在移动蜂窝网下大包超时与 Linux 4.14 `TCPMSS` 限制
- **问题与修补**：
  - 修复 `parseHysteria2` 未传 `alpn` 时默认补齐 `["h3"]` 及带空格带宽参数（如 `"100 Mbps"`）解析失败的问题。此外若移动蜂窝网络对特定节点存在 UDP QoS 丢包或 PMTU 黑洞，基于 UDP/QUIC 的 `Hysteria2` 在大流量 TLS 握手时更易超时，建议蜂窝环境下优先使用 TCP 系协议（`VLESS`/`VMess`/`Trojan`/`AnyTLS`）。
  - 展锐 Linux 4.14 内核 `xt_TCPMSS` 不支持 `INPUT` 链 `--clamp-mss-to-pmtu`，在 `proxy_iptables.sh` 中改为 `PREROUTING -i tether --set-mss 1360` 配合 `OUTPUT --clamp-mss-to-pmtu`，保障热点下挂终端大包吞吐不卡顿。

### 8.6 `sing-box + Hysteria2` 下国内 App（小红书/高德/DeepSeek 等）慢或打不开 (2026-12-07)
- **现象表现**：
  - 使用 `sing-box` 配合 `Hysteria2` 节点时，部分国内网页加载明显变慢，小红书等国内手机 App 页面直接超时打不开，而切换回 `Xray` 或补充直连后恢复。
- **根因排查**：
  - 原内置直连域名与 `chinaCIDRs` 未完整覆盖部分高频国内 App、CDN 及新兴 AI 域名（如小红书图片/风控域名、部分高德/DeepSeek/云厂商静态资源网段），导致这部分本应直连的国内流量误走海外 `Hysteria2` 节点迂回访问，在蜂窝 UDP 环境下极易卡顿甚至超时。
- **解决方法与实测**：
  - 在 `admin-auth/proxy_rules.go` 大幅补全小红书、高德、DeepSeek/豆包/Kimi、抖音/淘宝/微信 CDN、WPS/银行域名及阿里云/腾讯云等 `chinaCIDRs` 直连网段。
  - 真机 `sing-box + Hysteria2` 实测恢复：`xiaohongshu.com` 由 `000` 恢复为 `302 (0.332s)`、DeepSeek `200 (0.421s)`、高德 `200 (0.288s)`、百度 `200 (0.275s)`。如仍有极个别冷门国内站点误走代理，可在「代理排除名单」中手动添加直连。

### 8.7 关闭「DNS 隧道解析」时 `action: "resolve"` 不能替代 `destOverride` 与不降级说明
- **机制实测**：
  - 经真机实测验证，`sing-box 1.13.21` 路由规则中的 `action: "resolve"` 仅用于规则匹配阶段解析域名并填充 IP 供 GeoIP/CIDR 判断，**无法像 `Xray` 的 `destOverride: ["http", "tls"]` 那样改写 `redirect-in` 透明代理接管到的假 IP 目标地址**。
- **为何不降级旧版 `sing-box`**：
  - 虽然 `sing-box 1.10.x` 及更早版本曾提供 `override_destination`，但 1.10 系列**不支持 `AnyTLS` 协议**，降级会导致现有主流 `AnyTLS` 订阅节点全部失效。因此坚持保留 `sing-box 1.13.21`，使用时保持开启「DNS 隧道解析」，冷门国内站点交由「代理排除名单」放行。

---

## 九、双卡拨号死锁、透明代理回环风暴与 Flash 刷写爆盘根治纪录 (2026-12-08 ~ 2026-12-09)

### 9.1 双卡开机红灯无网：原厂 connmand 卡死 association 与 switch_sim 漏发 AT+SFUN=5
- **现象表现**：
  - 无论切换 SIM1 还是 SIM2 均无法入网，`nr_red` 与 `lte_red` 指示灯全红，蜂窝接口 `sipa_eth0` 无 IP 地址。
- **根因排查**：
  - 真机测试确认：`SIM1`（`AT+SPCONFIGSIMSLOT=66051`）对应机内内置卡，因处于未激活状态基站仅返回 `+C5GREG: 2,8`（仅紧急服务）；`SIM2`（`AT+SPCONFIGSIMSLOT=16777731`）对应外置物理电信卡。
  - 外置电信卡切不过来及开机红灯由双重原因导致：① `traffic_gateway.go` `switch_sim` 下发 `AT+SFUN=2` 后直接发 `AT+CFUN=1`，**漏发 `AT+SFUN=5`** 恢复协议栈，且 `syncOfonoDataConnection()` 仅等 4 秒即尝试激活上下文（实际搜网附着常需 10~15 秒），也未清理 `/ril_1` 的 `Online=true` 占用；② 重启后 `/ril_0` 虽已 5G 驻网且 `Attached=true`，但原厂 `connmand` 经常卡在 `State = association`，不激活 `/ril_0/context1`（手动对 `/ril_0/context1` 下发 `Active=true` 后 3 秒内即获得 IP）。
- **解决方法与验证**：
  - 在 `traffic_gateway.go` 切卡流程补发 `AT+SFUN=5`；升级 `at_engine.go` `syncOfonoDataConnection()` 释放 `/ril_1` 并轮询拨号最长 18 秒；新增 `[CellHeal]`（`healCellularDataIfNeeded()`，由 `extras_ctrl.go` 每 20 秒节流触发）自动恢复 `/ril_0 Online=true`、唤醒 `+CFUN: 0` 并拉起卡死的 `/ril_0/context1`。真机冷重启后无需人工干预自动获取 IP 并恢复 `nr_green=1`，`SIM1 → SIM2` 往返切卡 `ping 223.5.5.5` 延迟 `47.6ms`（0% 丢包）。

### 9.2 sing-box 空载 90% CPU 与 1.2 万条 conntrack 爆表：localPortOpen(12345) 触发 redirect-in 无限自连回环风暴
- **现象表现**：
  - 设备空载时双核 CPU `0%~1.9% idle`（满频 `1.35 GHz`，温度 `46.4°C`），`sing-box` 进程单核占 `78.6% ~ 90.0%` CPU 且被 `supervise.sh` `MemGuard` 强杀重启多次；`/proc/net/nf_conntrack` 暴涨至 `12,204 / 16,384`，不可回收内核 `SUnreclaim` Slab 达 `57.3 MB`。
- **根因排查**：
  - 检查 `nf_conntrack` 明细发现 **`9,969` 条**全部为 `src=127.0.0.1 dst=127.0.0.1 dport=12345`。
  - `proxy.go` `localPortOpen(12345)` 通过 `net.DialTimeout("tcp", "127.0.0.1:12345")` 检查监听状态；裸 TCP 连接无 `iptables REDIRECT` 原始目的地址映射，`sing-box` 的 `redirect-in` 读到 `SO_ORIGINAL_DST=127.0.0.1:12345`，随后命中 `ip_is_private -> direct` 规则再次拨号连接 `127.0.0.1:12345`，形成指数级递归自连风暴；叠加 `GOMEMLIMIT=26MiB` 低于规则集常驻堆导致 Go GC 持续狂转。
- **解决方法与验证**：
  - `proxy.go` 新增 `isProcTCPListening()` 读取 `/proc/net/tcp` 与 `/proc/net/tcp6` `0A (LISTEN)` 状态，禁止向透明代理口发起 TCP 探测；
  - `singbox_config.go` 与 `xray_config.go` 在路由规则头部加入 `redirect-in` / `transparent-tcp` 对 `127.0.0.0/8`、`::1/128` 及私有地址 `12345` 端口的 `reject`/`block` 防回环铁闸，同时调整 `sing-box` `GOMEMLIMIT=48MiB`、`Xray` `36MiB`，并调优 `nf_conntrack_tcp_timeout_established=1800` 与 `time_wait=30`。
  - 重启验收：`12345` 回环连接降为 **`0`**，`nf_conntrack` 降至 `296~381`，空载 CPU 闲置率恢复至 **`86.1% idle`**，隔夜连续运行 `9h51m` `admin-gateway` 零重启、`loop12345=0`。

### 9.3 /mnt/data/yocto.log 持续暴涨耗尽 Flash：BusyBox syslogd 优先解析 /etc/syslog.conf 与 tmpfs 内存盘防膨胀截断
- **现象表现**：
  - `/mnt/userdata` 可用空间仅剩 `14.5 MB`，`/mnt/data/yocto.log` 每分钟增长 ~30 KB（与 `.0/.1` 合计占 `9.58 MB` Flash），全是 `sc2355 sprd-wlan` 驱动调试刷屏。
- **根因排查**：
  - 系统进程虽以 `syslogd -n -O /tmp/yocto.log` 启动，但 BusyBox `syslogd` 检测到 `/etc/syslog.conf` 存在时优先按其内 `*.warn /mnt/data/yocto.log` 路径写入 NAND Flash，导致全天持续磨损擦写；且 `system.go` 一键清理命令未截断已被占用的活跃 `yocto.log` 本体。
- **解决方法与验证**：
  - 修改真机 `/etc/syslog.conf` 与 `/mnt/data/syslog.conf` 将日志写入内存盘 `/var/volatile/yocto.log` 与 `/var/volatile/cirt.log`；在 `supervise.sh` 新增 `trim_tmpfs_logs()` 对超过 `512 KB` 的 tmpfs 日志通过 `tail -n 200` + `cat >` 原地截断（保持 inode 不变防句柄泄漏）并清理 `.tmp` 残留；`system.go` 一键清理同步加入 `: > /mnt/data/yocto.log`。`/mnt/userdata` 释放至 `20.3~20.6 MB` 可用，且 `/mnt/data/yocto.log` 隔夜零增长（停留在 `76B`），tmpfs 日志截断至 `23.4 KB`。

### 9.4 校园网可用节点在电信蜂窝卡下超时：海外直连 IP 的 TCP RST / 丢包差异实证
- **现象表现**：
  - 电脑接入校园网用 Clash Verge 可正常使用的多条节点，在随身 WiFi 设备侧无论切换 `sing-box` 还是 `Xray` 均报真穿透超时或失败（部分节点 TCP 握手仅 80~120ms 仍穿透失败）。
- **根因排查**：
  - 在设备端以 `sing-box` `debug` 日志复测：`vless` 与 `anytls` 超时节点均解析为海外直连 IP，在设备完成 TCP 握手并发送首包后，1 个 RTT 内收到 **`read: connection reset by peer`（TCP RST 重置）**；另一组 `vmess` 节点解析为海外 IP 后则直接 **`i/o timeout`**；而同在电脑校园网直连同批 IP/端口则可正常完成 `TLSv1.3` 握手，同设备换用国内中转入口或未受阻断节点则 `0.13s~0.18s` 返回 `204`。
- **结论与建议**：
  - 属于中国电信蜂窝网出口与校园网/教育网（CERNET）出口对海外直连 IP/端口的阻断策略差异，非代理内核故障。建议蜂窝网环境下选用带国内中转或 `穿透` 测速通过的节点，或通过「链式代理」以前置稳定节点中转绕行。

### 9.5 透明代理安全边界与重载稳定性加固（2026-12-09）
- **问题表现**：
  - ① 设备端 `iptables v1.6.2` 执行 `! -i lo ! -i tether` 报错 `multiple -i flags not allowed` 导致启动端口防护规则未生效；② `10808` 混合代理端口未纳入外网 `sipa_eth+` 封堵清单；③ `AIR_PROXY_STATS` 规则使用 `-j ACCEPT` 存在绕过 `FORWARD` 后续隔离策略的越权风险；④ `proxy_iptables.sh start` 阶段误清空单设备排除名单；⑤ 突发断电写入配置文件存在半截损坏隐患。
- **根因排查与解决**：
  - **单 `-i` 防护链 `AIR_PORT_GUARD`**：`start.sh` 与 `/etc/rcS.d/S38admin-auth` 将 `10808` 加入 `MANAGED_PORTS` 及双栈 `sipa_eth+` `mangle PREROUTING`，并拆分为 `AIR_PORT_GUARD` 子链先 `RETURN` `lo`/`tether` 再 `DROP` 其他来源访问 `12345/10808/1054`，彻底规避 `iptables v1.6.2` 多 `-i` 限制。
  - **统计链与排除名单隔离**：`proxy_iptables.sh` 将 `AIR_PROXY_STATS` 改为 `-j RETURN`，并移除 `start` 时的 `-F AIR_PROXY_BYPASS` / `-F AIR_CLIENT_PROXY_STATS`，切换模式或重启核心时单设备排除列表保持有效。
  - **原子落盘与 DNS/白名单稳态**：`proxy.go` 引入 `writeFileAtomic()` 保护 `state.json`/`config.json`/`daily_traffic.json`/`cellular_base.json`；`singbox_config.go` 仅在 `bypass_cn` 下令国内域名走 `dns-cn` 避免 `global` 模式漏出本地 DNS；容灾白名单同步改用非破坏性刷新并合并 `AutoFailover` 节点 IP。

### 9.6 长时间空闲切回卡顿（TCP KeepAlive 180s）、iptables 锁冲突与前端强缓存刷新（2026-12-09 ~ 2026-12-10）
- **① 长时间不操作后重开 B 站等网页先卡死数秒随后秒开**：
  - **根因**：透明代理将数据连接拆为「终端↔路由器:12345」与「路由器↔蜂窝 CGNAT↔服务端」两段，运营商蜂窝 CGNAT 会在数分钟内静默回收空闲 TCP 映射，而系统默认 `tcp_keepalive_time=7200`（2 小时）与 `tcp_retries2=15`，导致旧连接沦为静默黑洞直至重传超时重建。
  - **修复**：在 `start.sh` 与 `supervise.sh` 写入 `tcp_keepalive_time=180`、`tcp_keepalive_intvl=15`、`tcp_keepalive_probes=3`、`tcp_retries2=6`，在不增加高频唤醒功耗的前提下 3 分钟自动保活或及时收口僵死连接。
- **② 诊断接口偶发 `mangle=exit status 4` 提醒**：
  - **根因**：Linux `iptables` 退出码 `4` 表示 `xtables` 并发锁冲突；后台流量采样与体检并发读表时，漏加 `-w` 参数的调用不等待锁而直接退出。
  - **修复**：为 `proxy_diag.go`、`proxy.go`、`net_hub.go`、`extras_ctrl.go` 及 `traffic.go`（`trafficCommand` 自动补齐）全部加入 `"-w", "5"`（或 `-w 3`），真机连续多次复测 0 冲突。
- **③ WebUI 修改子模块脚本后普通刷新无效**：
  - **根因**：`embedded_webui.go` 对带 `?v=` 的静态 JS/CSS 启用 `public, max-age=604800`（7 天强缓存）；仅升级 `air-proxy.js?v=6.9` 而未同步升级 `index.html` 对 `air-ui.js?v=` 的引用版本时，浏览器仍从本地缓存加载旧版路由表。
  - **规范**：修改任一按需加载页面模块时，必须同步递增 `air-ui.js` 中的子脚本版本号及 `index.html` 中 `/air-ui.js?v=` 版本号，彻底击穿浏览器旧缓存。

---

## 十、全场景卡顿、睡死断网、Wi-Fi 频段切换与单行 Clash 解析排障纪录 (2026-12-12 ~ 2026-12-14)

### 10.1 开不开代理均卡顿：原厂 `connmand :53` 丢包、`ifb0` 零突发队列与公共 DNS 跨网限流
- **现象表现**：
  - 无论开启 `Xray` / `sing-box` 还是彻底关闭透明代理，手机端（如闲鱼商品列表）与电脑端（如 B 站首页/封面）均频繁转圈加载缓慢；`Xray` + `destOverride` 模式下国内冷门页面也会随机卡顿数秒。
- **根因排查**：
  1. **原厂 `connmand :53` 高并发丢包**：关闭代理时下游 `:53` DNS 落到原厂 `connmand`，高并发下丢失 40%–50% 请求；且本机脚本若经 `/etc/resolv.conf`（`127.0.0.1:53`）同样受此影响（20 路并发裸 `curl` 实测仅通 `7/20`，走 `:1053` 则 `20/20`）。
  2. **公共 DNS 跨网调度与限流**：阿里 `tcp://223.5.5.5` 在蜂窝高并发下会触发限流并跨网解析出偏远节点 IP；而直接读取 `oFono` 本省运营商原生 DNS 在本省网关侧响应快且 CDN 调度精准。
  3. **`ifb0` 队列与单栈缺口**：`ifb0` 默认队列及 HTB 类未配突发缓冲，上行突发易触发丢包/限流；同时 `Xray` `direct` 缺少 `UseIPv4` 导致回退系统 IPv6 停顿，单设备免代理缺少 `ip6tables` 对称规则，且 `103.0.0.0/8` 误纳入直连规则会误伤部分亚太海外节点/服务。
- **解决方法与验证**：
  - 新建 `local_dns.go` 启动内置 `:1053` 本省运营商 DNS 竞速缓存引擎（`oFono` 动态取址 + 300ms 重传 + 2048 缓存），`supervise.sh` 新增 `sync_local_dns_redirect()` 经 `AIR_LOCAL_DNS` 接管关代理后的下游 `:53`；`traffic.go` 配置 `ifb0 txqueuelen 1000` 与 HTB 显式 `burst/cburst`；`proxy.go`/`xray_config.go`/`singbox_config.go`/`proxy_rules.go` 完成双栈 `dns-in`、DoH/DoT 降级、`UseIPv4`、`AIR_PROXY6_BYPASS` 与规则纠偏。全场景 S1–S7 实测 DNS `16/16`、国内 20 路 HTTPS `20/20`、`AAAA_Leak=0`、`ifb0 dropped=0`。

### 10.2 睡一觉后 Wi-Fi 失联与原厂红灯覆写：内核禁眠、LED 差量守护与 Wi-Fi 二级自愈
- **现象表现**：
  - 设备长时静置或隔夜后 Wi-Fi 热点消失无法搜到（需重启恢复）；原厂 `connmand` 还会周期性往 `/sys/class/leds/wifi_red/brightness` 写值，顶掉网关控制的指示灯状态。
- **根因排查**：
  - 设备误触发挂起（`mem` 睡眠）或空闲挂起后，展锐 `sprdwl_ng` 与 `connmand` 偶发 AP 状态僵死（单次 `tether wifi on` 无效）；同时未持有内核唤醒锁且按键还保留了单按休眠逻辑。
- **解决方法与验证**：
  - 彻底删除 `extras_ctrl.go` 与 `index.html` 的睡眠模式，`start.sh` 与 `supervise.sh` 常驻写入 `/sys/power/wake_lock` (`sz50_always_on`)；LED 守护改为 1 秒差量纠偏（实测 `connmand` 覆写后 2 秒内自动拉回）；`wifi_radar.go` 新增 `deepRecoverConnmanWifi()` 在僵死时自动重建 `connmand` 并恢复网桥，`netlink_bridge.go` 在重载持锁期避让 `wlan0` 防竞态报错。

### 10.3 `2.4G ↔ 5G` 频段切不动与根分区 `ro` 下 `softap.ini` 只读限制
- **现象表现**：
  - 后台调用信道切换接口跨频段切换（`2.4G ↔ 5G`）时，`wpa_cli` 频率纹丝不动，始终停留在原频段。
- **根因排查**：
  - `wifi_radar.go` `switchChannel()` 仅调用了 `connmanctl tethering_channel` / `tethering_5g_channel` 并修改磁盘 `/var/lib/connman/settings`，**未调用 `connmanctl tethering_mode 2.4|5`**，导致运行中的 `connmand` 内存状态仍留在旧频段；且前端调用的 `/cgi-bin/traffic.cgi?action=switch_wifi_mode` 在原厂二进制中并无生效实现；同时 `/etc/fstab` 默认 `/` 为 `ro`，`/data/vendor/wifi/hostapd/softap.ini` 写会报错 `Read-only file system`，而 `connmand` 在 5G 模式下重启后会自动回落至 36 信道（`5180MHz`）。
- **解决方法与验证**：
  - 在 `switchChannel()` 写入 `connmanctl tethering_mode 2.4` / `5` 作为前置必发指令；补齐 `TestSwitchChannelInvokesTetheringMode` 与真机集成测试 `TestLiveSwitchChannelRoundTrip`。真机端到端实测：`switchChannel(44, "5G")` 实际切至 `freq=5180 (5G)`，随后 `switchChannel(13, "2.4G")` 恢复 `freq=2472 (2.4G)`，`wlan0` 保持在 `tether` 桥内，复测 `:1053` DNS `16/16`、HTTPS `20/20`。

### 10.4 单行内联 Clash YAML 导入丢失 VLESS Reality 密钥修复
- **现象表现**：
  - 手动粘贴单行 `{name: ..., type: vless, reality-opts: {public-key: ..., short-id: ...}}` Clash YAML 节点时，转换出的 `vless://` 链接丢失 `pbk` 与 `sid`。
- **根因排查**：
  - `singbox_config.go` 中多行分支 `parseClashKV()` 将 `public-key`/`short-id`/`grpc-service-name` 映射到 `pbk`/`sid`/`servicename`，但内联解析 `parseClashInlineFields()` 直接写入原始键名，导致后续 `clashMapToLink()` 读不到 `p["pbk"]`/`p["sid"]`。
- **解决方法与验证**：
  - 抽取统一字段映射函数 `assignClashField()` 供多行与单行解析共享调用，补强 `TestParseClashYAMLSubscription` 验证 `sing-box` 与 `Xray` 出站完整保留 `publicKey`/`shortId`/`serverName`/`service_name`。

### 10.5 多节点在校园网与电信 5G 间连通性完全相反（TCP 通但长连接断链）：运营商出口差异双向实证
- **排查背景与现象**：
  - 同一份订阅中的节点，电脑接入校园网用 Clash Verge 可顺利连通（~177ms），但随身 WiFi 电信 5G 端却出现 TCP 握手成功但随后立即断链或超时；反之，电脑端在默认路由走校园网 WLAN 时连接自建 VLESS Reality 节点频繁超时，走随身 WiFi 电信 5G 出口则秒通。
- **双向控制变量实证**：
  1. **设备端查证排除设备自身故障**：脱敏哈希比对确认真机与 Clash Verge 节点字段 100% 一致；真机电信 5G 下对入口 IP:443 发起 TCP 握手瞬间成功，但发送 TLS `ClientHello` 后立即收到 `SSL_ERROR_SYSCALL` / `connection reset by peer`——甚至将 SNI 替换为普通域名 `www.apple.com` 连该入口 IP:443 仍秒收断开，且 `ping -M do` 全包长均不通；换同订阅 `ws+tls` 备用节点或变更 `spiderX`/`fingerprint` 均被断链或超时，而同机同 `Xray` 连自建 VLESS Reality 则稳定返回 `204`。
  2. **电脑端 `v2rayN` 超时查证**：电脑 `v2rayN`（V7.24.9）中自建节点参数配置完整且无误；经随身 WiFi USB 网卡测试自带 `xray.exe` 与配置可直接返回 `204`；绑定双网卡直连对照发现，校园网 WLAN 出口本身联网正常（`ping 223.5.5.5` 通），但直连该自建节点 443 端口 5 秒超时无回包，叠加开启 Clash Verge TUN 时还会产生虚拟网卡路由抢占。
- **结论**：两类“单边可用、另一边超时/断链”均属**不同运营商出口策略差异**（电信 5G 与校园网分别对特定海外 IP/特征存在单边阻断），并非随身 WiFi 设备或客户端配置错误；建议按当前所在网络出口选用对应穿透通过的节点，或在多网卡电脑测试 `v2rayN` 时先关闭 Clash TUN 并确认默认路由出口网卡。

### 10.6 全机巡检 5 项深层隐患治理（只读信道错报、双栈本地 DNS、4 上游截断与防火墙重复规则）
- **现象表现**：
  1. 根分区 `ro` 只读且内核日志冲刷掉早期记录后，`5G` 或 `2.4G ch13` 下 `getCurrentWifi()` 可能回退读取滞留的 `softap.ini=6` 错报为 `2.4G ch6`，导致切频段方向判断反转；
  2. 关代理后 `supervise.sh` 仅给 IPv4 `iptables` 挂了 `AIR_LOCAL_DNS`，IPv6 查询仍漏回丢包的 `connmand :53`；
  3. `proxy_diag.go` 体检仍探测外网 `223.5.5.5` 且未校验双栈 `AIR_LOCAL_DNS`；
  4. `local_dns.go` `startHedge()` 只拉起到索引 `2` 导致第 4 兜底上游永不触发，且 `parseOfonoDNSIPv4()` 若遇 `IPv6.Settings` 排在前面会提空；
  5. `net_hub.go` 与 `connman-POSTROUTING` 同时存在两份 `MASQUERADE`，`start.sh` 多次热升级会在 `mangle PREROUTING` 留下历史规则残留。
- **真机实测新认知（避坑要点）**：
  - **只读 `softap.ini=6` 的双面效应**：在 `/` 为 `ro` 的设备上，`5G` 模式须屏蔽滞留的 `softap.ini=6`（实测 `getCurrentWifi()` 准确返回 `ch=36, mode=5G`）；而切回 `2.4G ch13` 时，`wpa_cli` 虽报 `freq=2472`，但展锐驱动 `sprdwl_ng.ko` 建 AP 时仍会读取只读 `softap.ini=6` 并在 `dmesg` 打印 `sprdwl_hook_reset_channel done, reset channel 13 -> 6` 把真实射频拉回 `ch=6`，因此 `getCurrentWifi()` 回报 `(ch=6, mode=2.4G)` 恰为真实射频信道。
  - **真机测试跨进程抢桥忌讳**：在真机单独运行涉及切换热点的测试（如 `TestLiveSwitchChannelRoundTrip`）时，外部测试进程与常驻 `admin-gateway` 不共享内存锁 `tetherReloadMu`，`NetlinkBridge` / `WifiWatchdog` 会抢把刚关闭的 `wlan0` 塞回 `tether` 桥引发 `wpa_cli: Connection refused` 僵死——**必须先暂停 `supervise.sh` 与 `admin-gateway` 再测，测完再用 `start.sh` 拉回**（本次事故也顺带现场实证了 `WifiWatchdog` level-2 会在 100s 后自动重建 `connmand` 救活 AP）。
- **解决方法与验证**：
  - 修复 `wifi_radar.go`（同频段优先级 + `liveBand == "2.4G" || liveBand == "5G"`）、`supervise.sh`（双栈 `AIR_LOCAL_DNS`）、`proxy_diag.go`（接入 `:1053` 与双栈检查）、`local_dns.go`（`i <= 3` 与遍历全部 `"DomainNameServers"` 块）、`net_hub.go`（删除主链重复 `MASQUERADE`）与 `start.sh`（`AIR_WAN_GUARD` 独立子链）；本地 `go vet ./...` 零告警、`go test -timeout 45s .` 通过（`ok sz50-admin 19.768s`）；真机验证双栈 `AIR_LOCAL_DNS`、单份 `MASQUERADE`、纯净 `AIR_WAN_GUARD`、`TestLocalDNSServiceHedgeAndCache` PASS、`Proxy(10808)=204`、`/` 只读 `ro` 及 `/tmp` 零残留全部过关。
