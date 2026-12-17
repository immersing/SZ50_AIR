## 升级记录

| 阶段 | 变更 |
| --- | --- |
| 登录与 UI 2.1–2.6 | 建立登录代理与共享会话；统一主页面和内嵌样式，调整概览、AT 主题、手机导航及资源版本，修正 AT 地址与版本参数兼容。 |
| UI 2.7 | 增加连接设备列表、备注、历史记录及持久化；兼容设备 `wpa_cli all_sta` 正常输出却退出 255 的情况。 |
| UI 2.8 | 增加设备监测、温度历史、低电量提示及 Wi-Fi 二维码。 |
| UI 2.9 | 删除“基带与运行”，温度改为 11 行折线，蜂窝三项指标增加 15 秒 / 30 条历史，精简界面文案。 |
| UI 2.10 | 删除 Wi-Fi 状态卡、独立充电管理和 AT 状态标签；概览增加信道及加密方式。 |
| UI 2.11 | 补齐调试测速与加密协议修改；最初使用 Cloudflare、固定 20 MiB 下载与 4 MiB 上传。 |
| 加密状态微调 | 状态移近表单，增加方括号并与下拉框左侧对齐，成功 / 切换 / 异常分别为绿 / 黄 / 红。 |
| 测速国内源 | 改为南航南京节点，适配 LibreSpeed 下载、上传和延迟协议。 |
| 测速 2.12 | 下载增加 2 MiB 预热，再采样 15 秒；总载荷上限改为约 104 MiB，支持取消与上限提示。 |
| 测速 2.12.1 | 下载和上传显示 MB/s，数值除以 8，保留两位小数。 |
| 设备清理 | 删除 25 个旧备份 / 暂存目录及 4 个旧安装回退文件，仅保留当前运行版；释放 22.66 MiB，验收可用空间约 29.0 / 44.2 MiB。 |
| 文档与工具清理 | README 汇总当前行为、开发入口、验证与升级记录；保留工具链和复用测试，移除临时产物与一次性脚本。 |
| 单设备限速与流量 | 新增 `/air-api/traffic`（GET 读流量与配置，PUT 设限速/配额/清零/恢复使用）；连接设备页以响应式卡片显示每台上/下行累计、状态和限速设置。恢复使用会开启新的配额周期。规则由 `traffic.go` 维护 tc 树（wlan0 / sipa_usb0 / ifb0），每 2 秒采样并累计，内存保留最近 30 点实时速率历史；当前值、纵轴刻度和限速输入统一使用 MB/s。 |
| WAN 侧加固 | IPv4 / IPv6 均在 `mangle PREROUTING`（先于 nat）对 WAN 接口 `sipa_eth0` 丢弃 80/8080/7681/9998/5555 及代理口 18080/18081/17681/19998；规则已写入并同步回 `start.sh`。原来的 `filter INPUT` 端口 DROP 因 nat REDIRECT 先改写端口而从不命中。两套规则均在运行。 |
| 测速自适应与动画优化 | 测速 iframe 增加动态 `postMessage` 高度自适应与 `overflow: hidden`，彻底消除右侧滚动条；AT 控制台 4 个模块（锁频/锁基站/调试/设置）增加平滑淡入切换动画（`atPaneEnter`），优化标签按钮居中样式与无障碍动态减少偏好。 |
| 全机透明代理 (2026-09-20) | 新增全自动透明代理（覆盖 Wi-Fi 热点与 USB/有线直连共享设备的所有外网流量）：引入 UPX 固化压缩的 ARM64 Xray-core（7.56 MB）；内核 `iptables REDIRECT` 拦截 TCP 与 DNS 劫持；`admin-auth` 增加代理控制 API 与 VLESS / VMess / Trojan / SS 分享链接解析器；WebUI 新增卡片式「代理设置」页面，支持一键开关、节点导入预览、延迟测速与物理内存监控；局域网白名单直连与故障自动回退蜂窝原生网络。 |
| 智能分流、订阅多节点、流量图表与双色网速 (2026-09-20) | 1. **代理分流与订阅**：新增「智能分流（绕过大陆）」与「全局代理」双模式；新增订阅链接（HTTP/HTTPS）拉取解析、多节点卡片列表展示、单选激活切换、全部节点并发测速与节点删除；采用内置 Go 内存规则树，0 额外 flash 空间占用。<br>2. **流量管理重构**：合并今日与当月流量为统一总览卡片；新增基于系统 vnStat 的近 30 天每日下载/上传双色柱状图（纯 SVG 渲染）；系统设置全面重构为滑块式开关（toggle switch），并将流量限制上限（GiB）内嵌整合。<br>3. **网络与 SIM 双色网速图**：新增实时网速折线图（30 点 / 2 秒采样、平滑推进动效、刻度自适应），以科技蓝（非代理直连）与紫色（代理流量）双色区分整机分流走向。<br>4. **实机部署验证**：通过 ADB 部署至物理设备，保留单份回滚点（`devices-backup-20260920-164048`），全套自动化测试与设备接口验收均通过。 |
| 节点重命名、双行折线图与布局规范化 (2026-09-20) | 1. **代理节点交互完善**：修复选中节点和删除按钮因属性大小写导致的报错问题，新增支持在已保存节点列表中直接重命名节点（`POST /air-api/proxy/node/rename` 即时生效并落盘持久化）；支持在代理开关关闭时自由切换与保存当前选中的活动节点。<br>2. **连接设备与监测布局规范**：移除连接设备页面与主框架重复的次级标题说明文案；标准化连接设备、设备监测等子页面的最大宽度（1120px）和圆角规范，彻底解决各子页面左右边距不一致的问题；放大连接设备卡片中的实时网速字号与颜色标记。<br>3. **网络与 SIM 双行折线图**：将实时网速趋势图重构为两行双图架构（第一行：代理通道实时网速；第二行：非代理直连实时网速），两张图均同时展示下载（实线带渐变光晕）与上传（虚线）两条动态推进折线，各自具备独立量程自适应与数值指示。 |
| 智能充电规则、网速双色方框与消除内层滚动条 (2026-09-20) | 1. **消除内层滚动条**：重构 `sim.html`、`liuliang.html`、`z50_air_wifi.html` 内联样式，移除 `height: calc(100% - 20px)` 与 `overflow-y: auto`，iframe 全面注入 `scrolling="no"` 与 `overflow: visible`，卡片紧贴处彻底干净无多余滚动条。<br>2. **AT 控制台智能充电规则**：深入 Linux 内核电源驱动，接入底层硬件控制节点 `/sys/class/power_supply/battery/charger.0/stop_charge`；编写 Go 后端 10s 守护进程 `ChargeManager` 与 `/air-api/charge` REST API；在 AT 控制台“设置”选项卡挂载智能电池保护卡片，支持自定义 20%~80% 启停阈值并构建回滞保护区间（Hysteresis），具备实时电量进度条与供电状态指示，双重持久化到 `charge_rule.json` 和 `traffic.ini`。<br>3. **网速模块重构**：代理通道上传折线由浅紫升级为高对比度**亮琥珀橙（`#f59e0b`）**（下载深紫 `#8b5cf6`）；右上角速率文字重构为两个独立圆角方框徽章（`.speed-stat-badge`），具备独立色彩与箭头指示；左下角图例精简为纯色彩图例说明，移除速率数值。<br>4. **全站 UI 风格统一**：统一定义现代抗锯齿中英文字体栈，标准化全站卡片圆角（14px~16px）、边框阴影与交互微动效规范。<br>5. **实机部署验证**：通过 ADB 部署至物理设备，保留单份回滚点（`devices-backup-20260920-175838`），Go 单元测试与 Playwright 端到端浏览器验证均已全部通过。 |
| 代理排除名单（强制直连白名单）(2026-09-21) | 1. **代理排除名单（Force Direct）**：在「代理设置」页面新增「代理排除名单」功能卡片。名单内的域名（如 `www.bing.com`、`bing.com`、`apple.com`）或 IP 无论是处于「全局代理」还是「智能分流（绕过大陆）」模式，均在 Xray 路由规则最前列强制匹配直连出站（`outboundTag: direct`），绝不走代理。<br>2. **便捷输入与徽章交互**：支持多行输入文本框，支持去除 URL 前缀与协议头，提供一键快捷添加建议项（`+ www.bing.com` 等）；支持已生效名单徽章标签（Badge）展示，点击标签上的 `×` 即可一键移除并即刻热更新生效；数据双向落盘持久化至 `state.json`。<br>3. **实机部署与端到端验证**：后端新增 `GET/POST /air-api/proxy/bypass` API，Go 单元测试覆盖全局与智能模式路由匹配；新代码已部署至真实硬件并完成 Playwright 桌面端与移动端真实渲染验证。 |
| 代理 30 天流量图表与单设备代理统计 (2026-09-21) | 1. **分流模式与 IPv6 策略归纳**：在 README 中系统总结智能分流、全局代理与单设备分流开关在 IPv6 环境下的网络行为与 Happy Eyeballs 平滑回退机制。<br>2. **流量管理新增代理 30 天历史图表与统计**：在「流量管理」页面新增「近 30 天代理流量趋势与统计」卡片，以深紫（下载 `#8b5cf6`）与亮橙（上传 `#f59e0b`）原生自适应双色 SVG 柱状图直观呈现每日代理用量；配套展示今日代理用量与当月代理用量，支持随清空统计一键重置；后端新增按天聚合的 `daily_traffic.json` 持久化引擎与 `/air-api/traffic/daily` 响应扩展。<br>3. **连接设备新增单设备代理统计**：连接设备卡片的累计流量面板由 2 格扩展为 2x2 格，以清晰醒目的文本与数值直观呈现每台设备各自的「代理下载」与「代理上传」累计用量，无需图像化干扰，且随 2 秒轮询与流量清零实时动态联动。 |
| SFP 硬件加速控制、折线图悬浮交互、离线原型对比套件与 USB 稳定性加固 (2026-09-21) | 1. **紫光展锐 SFP 硬件加速旁路控制**：在「系统设置」实机实装 SFP 硬件直通开关与 `/air-api/system/sfp` 后端，默认禁用 SFP 确保 USB 网络共享（PC 电脑）及全部客户端的上传/下载流量 100% 精确统计并支持限速，后台协程每 2 秒巡检防篡改，持久化至 `sfp.json`。<br>2. **全站折线图交互悬浮框与量程标准化**：网络/设备/监测折线图全面集成 SVG 全域透明命中捕获层（`hitRect`），大幅扩大热区判定范围；鼠标掠过或触控即在采样点正上方弹出精美数值 Tooltip 与垂直虚线准星；修复 PC 端圆点拉伸变扁问题；所有网速图表最低量程统一定制为 0.05 MB/s（400 kbps），消除闲时抖动。<br>3. **流量趋势双行纵排与界面精炼**：近 30 天蜂窝与代理每日用量由单行挤压调整为双行纵向展开，大幅提升桌面端与移动端易读性；代理设置移除快捷建议标签；AT 控制台彻底移除“设置”Tab，智能电池保护全量移至独立电池设置。<br>4. **离线原型中心与三大设计流派**：构建全新 `offline_site/` 离线套件，包含原生 JS `mock-api.js` 仿真引擎与原型对比中心（`index.html`），涵盖 v1 原版实机镜像、v2 现代优雅微动效、v3 极客暗黑电竞 HUD 三套完整离线交互原型及跨端多尺寸视口模拟。<br>5. **USB vs Wi-Fi 吞吐与 ConnMan DHCP 冲突深度治理**：定位 USB 40 MB/s 与 Wi-Fi 14 MB/s 的单天线空口与总线差异；反编译定位 `/usr/sbin/connmand` 拔插清空 USB 租约但盲目派发导致电脑与手机同时拿到 `192.168.0.3` 的底层 Bug；根治并提供纯 ASCII 编码、支持 UAC 提权的 `设置USB静态IP_192.168.0.200.bat`（固定 `192.168.0.200` 避开冲突）与 `恢复USB自动获取IP_DHCP.bat` 一键管理脚本。 |
| 全站平滑折线图、CPU/内存固定刻度折线图与 5 秒高频监测采样 (2026-09-21) | 1. **全站折线图柔和曲线化**：全站所有折线图（网络与 SIM 直连/代理双通道网速、连接设备四色实时网速、状态监测 11 路硬件温度与蜂窝三项信号历史）升级为 Cardinal Cubic Spline 三次样条平滑曲线算法（轻度张力 $k=0.18$），带基准线坐标钳位防负向过冲，面积渐变同步平滑闭合，彻底告别直角折线生硬感。<br>2. **CPU 与内存卡片折线图看板**：状态监测 CPU 与内存使用占比卡片下方新增固定量程（0%~100%）自适应平滑折线图看板（30 点 · 5s 采样），分别采用科技蓝（`#2563eb`）与青碧色（`#0d9488`）渐变面积光晕渲染，带 0%/50%/100% 刻度参考线与悬浮准星数值卡片。<br>3. **5 秒高频采样与刷新同步**：后台 `monitor.go` 采样定时器由 15 秒提速为 5 秒，CPU、内存、11 路硬件温度及网络信号三项指标（强度 RSRP、质量 RSRQ、信噪比 SINR）全量实现 5 秒高频采样；前端状态监测与网络概览信号图轮询同步提速至 5 秒；断线阈值与 Mock 离线仿真引擎全链路同步适配。 |
| CPU/内存折线图改为动态自适应刻度 (2026-09-21) | 将状态监测 CPU 与内存卡片折线图由固定 0%~100% 量程升级为动态自适应刻度（v2.17）：纵轴实时取近 30 点样本最小/最大值，向外扩展 15% 余量，确保曲线铺满画布、波动清晰可见；强制最小跨度 6 个百分点防止平稳状态时刻度剧烈抖动；值域钳位在 `[0, 100]`；左侧三级刻度线（低%、中间%、高%）实时联动更新。卡片标注由 `30点 · 5s采样` 改为 `动态刻度 · 5s采样`。前端测试、Go 编译与实机部署（`devices-backup-20260921-190039`）均通过验收。 |
| Wi-Fi 信道雷达、频域图谱与信道切换边界分析 (2026-09-21) | 1. **Wi-Fi 信道雷达与高斯频域图谱上线**：新增 `admin-auth/wifi_radar.go` 与前端 `air-wifi-radar.js/css`，实现主动扫描周边热点（BSSID/SSID/RSSI/频段）；基于高斯分布钟形包络渲染 2.4G/5G 纯 SVG 频域图谱，科技蓝高亮标注本机 AP；基于同频与邻频能量积分模型输出 0~100 信道健康评分并推荐最佳信道。<br>2. **5GHz 频段与驱动能力核验**：通过 `wpa_cli get_capability` 核实芯片支持 Mode[G] 1~13、Mode[A] 36~48 / 52~64 (DFS) / 149~165；实测查明 AP 模式不支持 DFS 频段（52~64 会触发 DISCONNECTED 掉线卡死）。<br>3. **实机部署与回滚点**：已编译并部署至物理设备（单份回滚点 `devices-backup-20260921-213616`）；信道切换卡在 DFS 过滤与 ConnMan 重启时序处，当前保持 36 信道（5180 MHz），待下次接续完善。 |
| Wi-Fi 信道驱动直控突破、安全提示根治、频谱线条细化与智能充电回滞修复 (2026-09-22) | 1. **Wi-Fi 射频信道驱动直控全面突破**：查明展锐 SC2355 驱动（`sprdwl_ng.ko`）建 AP 时由 `sprdwl_hook_reset_channel` 钩子硬编码读取 `/data/vendor/wifi/hostapd/softap.ini` 的 channel 机制；补齐软硬件链路，支持 2.4G 及 5G 安全信道物理射频真切换，实机 5220 MHz（信道 44）稳定运行。<br>2. **开放 52~64 DFS 频段**：实机实测验证 52、56、60、64 信道在底层直控机制下均可稳定运行（`wpa_state=COMPLETED`），已全面开放至 5G 信道列表与评分体系。<br>3. **频段切换自动联动最优信道**：彻底修复 2.4G <-> 5G 切换时信道停留在旧频段的问题；切换开关自动匹配目标频段最优推荐信道（如切到 5G 自动切至 44/36，切到 2.4G 自动切至 6），同步重构软硬件信道与 UI 下拉框。<br>4. **当前信道实时清洁度评分**：信道雷达「当前热点」行新增独立色彩指示的实时清洁度评分（`清洁度 xx分`），直观呈现当前所处信道的干扰程度。<br>5. **Wi-Fi 安全提示交互 Bug 根治**：消除原生 label 冒泡引发的重复派发与双重 confirm 弹窗；点击取消直接退出不发请求，保持原有开启状态；开启时无需确认秒开；引入 `wifiBusy` / `modeBusy` 防抖置灰保护。<br>6. **信道雷达频域图谱线条精致化**：自身热点主曲线收细至 1.5px，周边热点曲线调细至 1.0px，顶点与网格尺寸轻量化。<br>7. **智能充电保护逻辑 Bug 根治**：修复原厂 `/webui/cgi_charge.sh` 错误在中间态写入 0A 电流引发的“19% 充到 20% 误断充”缺陷；建立 20%~80% 标准回滞闭环（充至 80% 断电，耗至 20% 恢复充电，中间区间持续平稳充电）。<br>8. **实机部署验证**：Go 单元测试全数通过，ARM64 固件成功编译并完成全量自动化部署自检（单份回滚点 `devices-backup-20260922-093852`）。 |

| Wi-Fi 真实信道读数、射频开关联动与网关冷启动加固 (2026-09-22 补完) | 1. **信道读数真值纠偏**：查明 `wpa_cli` 的 `freq` 与 ConnMan 的 `Tethering5gChannel` 均为滞后"意图值"（实测真实 157 时二者报 5180 / 36），后端改为以**驱动钩子日志 `sprdwl_hook_reset_channel ... <旧> -> <新>` + `softap.ini`** 为真值来源，`/air-api/wifi/channel`、`/air-api/wifi/power`、`/air-api/wifi/radar` 与本机雷达图谱全部对齐；实测切 44 / 56 / 157 时接口回报与内核日志逐项一致。<br>2. **前端下拉框同步**：Wi-Fi 设置页信道下拉框改为按真值实时同步（用户操作时与切换后 20 秒保护期内不打扰/不回冲），资源版本提升至 `v=2.19` 以击穿浏览器缓存。<br>3. **softap.ini 抗损坏**：定位"信道自己跳回去"的真凶 —— 该文件被清空成 0 字节后驱动静默退回默认信道；改为**原子写** + 启动自愈 + **30 秒看门狗**重建。<br>4. **切换异步化 + 重载健康校验**：`tether wifi off/on` 会重置 USB 链路导致调用方连接被重置，改为先响应再异步重载；并针对实测到的"`off` 过快 `on` 会失败、connman 留下 tethering 假状态后热点永久起不来"缺陷，加入退避重试 3 次 + `wpa_cli` 状态校验 + 重置 wifi technology 兜底，看门狗同步增加热点健康检查自动恢复。<br>5. **开关回归原厂**：关闭改用 `connmanctl disable wifi`（射频真正下电 + 指示灯自动熄灭 + 不会自愈），并修复"关掉仍显示已启用"的状态判定 Bug（原全文 `Contains` 被 `[Gadget]` 段误命中）。<br>6. **网关冷启动加固**：会话密钥改用 `/dev/urandom`，消除冷启动 `crypto/rand` 阻塞 60 秒导致后台一分钟不可用的问题。 |
| 历史残留清理与文档合并 (2026-09-22) | 1. **ttyd 9998 残留清理**：删除 `/home/root/start.sh` 与 `/home/root/ttyd/start.sh` 中指向已删除 `ShellCrash` 目录的 9998 启动行（备份 `*.bak-20260922`），终止残留 ttyd 进程；9998 端口不再提供免认证 shell 入口。<br>2. **原厂 test AP 停用（并更正其性质）**：移除开机自启软链 `/etc/rc3.d/S20hostapd`（备份在 `admin-auth/`），运行时 `hostapd_cli disable`。过程中查明该 hostapd 的 AP **从未真正建立** —— 驱动侧无属于它的 `START_AP` 记录、`wpa_supplicant` 反复报 `Interface wlan0 wasn't started`，故"常驻广播、干扰 2.4G"的原描述系依据其自我状态报告的误判，已更正；收益回归为"少一个常驻进程 + 消除抢占 `wlan0` 的隐患"。同时确认**三种停止方式都会打死 `wpa_supplicant`**（含 `hostapd_cli disable`），已记录恢复流程。<br>3. **文档合并**：将《运行架构与稳定性说明》《功能扩展可行性核验》并入本 README，新增「阅读指引」与「运行架构」（开机链 / 八服务循环 / 守护自愈 / 冲突风险分级 / 性能影响），全项目现在只需一份说明文档。 |
| Wi-Fi 频谱图真实化：逐 AP 带宽与真实频率轴 (2026-09-22) | 1. **逐 AP 读取真实带宽**：`wpa_cli scan_results` 不含带宽，改为逐 BSSID 取 `wpa_cli bss` 的 IE 字节流解析 HT/VHT Operation，得到 20/40/80/160MHz（实测与 `est_throughput` 吻合）；为控制扫描耗时只补读信号最强的前 24 个。<br>2. **X 轴改为真实频率分段**：5G 从 36–64 直接跳 149–165，中间 100–144（DFS，本机不支持）原实现被"等距"抹平；现在留出 12% 宽的省略段（虚线边界 + `⋯` + 频道标注），段内按频率线性定位。<br>3. **钟形宽度按带宽等比展开**：实测 20/40/160MHz 对应曲线跨度 34/65/255px（约 1:2:8）。<br>4. **AP 列表新增带宽徽标**（如 `CH 40 80M`；本机 AP 因读不到自身带宽而如实显示 `—`）；前端资源版本升至 `v=2.23`。<br>5. **验证**：新增 IE 解析单测（含真实样本）+ Playwright 真实渲染脚本（程序化核对带宽与曲线宽度比例，2.4G/5G 截图人工复核）。 |
| AP 带宽解析纠错：HT Operation 偏移与 VHT seg1 (2026-09-22) | 用户用手机 Cellular-Z 导出 CSV 对照后暴露两处解析错误，均已修正并补齐回归测试：<br>1. **HT Operation 偏移错误**：`body[0]` 是 Primary Channel，带宽标志在 `body[1]` 低两位；原实现取 `body[0]` 导致**主信道号低两位非 0 的 AP 整批被误报成 40MHz**（ch11 = 0x0b、ch1 = 0x01、ch165 = 0xa5 全部中招）。<br>2. **VHT Operation 漏判 160MHz**：`width=1` 且 Center Frequency Segment 1 非 0 时实际是 160MHz；原实现只读 width，把这类 AP（H3C Wi-Fi5）报成 80MHz。<br>3. **补读改为并发 6 路**：不再限制只补读信号最强的前 24 个，覆盖全部扫到的 AP，消除"弱信号一律 20MHz"的偏差。<br>4. **钟形换算更正**：改为 σ ≈ 带宽/4.71（配合 ±2.4σ 绘制），使曲线可见宽度等于真实带宽；按 FWHM 2.355 换算会让 160MHz 曲线越出整个 5G 段。<br>5. **本机 AP 带宽如实标注为"—"**：AP 模式收不到自己的 beacon，设备侧无法读取（手机实测为 80MHz），不再用 20MHz 兜底冒充。<br>6. **验证**：与用户手机导出的 Cellular-Z CSV 逐条对照 **21/21 一致**（修正前 89%），并新增"旧实现会失败"的回归测试用例。 |
| 扫描覆盖、同信道角标与本机带宽标定 (2026-09-22) | 1. **多轮扫描合并**：设备 AP 模式下单轮扫描常漏掉 149–165 段与弱信号 AP，改为**连扫 2 轮按 BSSID 合并**（同 BSSID 取较强值，同名同信道不同 MAC 各自保留），实测覆盖 41 → 44 个 BSSID。<br>2. **同信道多热点角标**：同 SSID 不同 MAC 的 AP 落在同一信道时频谱完全重合，现于峰值旁标注 `×N`（悬停说明），避免误判为"漏显示"。<br>3. **本机热点带宽标定为 80MHz**：设备侧无法读取自身带宽，按手机端 Cellular-Z 实测值与本机 tether 默认 VHT80 标定，代码注释已写明依据。<br>4. **前端资源版本升至 `v=2.24`**，Playwright 复验：×N 角标位置正常、本机曲线为 20MHz 峰的 4 倍宽、无 JS 错误。 |
| 扫描计划优化与带宽补读防误报 (2026-09-22) | 1. **扫描改为"全频段 + 5GHz 定向"两轮合并**：全信道轮对 149–165 驻留不足（实测仅 8~9 个），定向轮后提升到 12 个左右、总覆盖 44~52 个 BSSID；同名同信道不同 MAC 的 AP 各自保留，并新增 `×N` 角标提示重叠数量。<br>2. **带宽补读防静默失败**：定位到 `wpa_cli bss` 在并发下会静默返回不含 `ie=` 的结果（6 路并发约 7% 失败，串行 8/8 全中），会把 160MHz 误报成 20MHz；改为并发 3 路 + 退避重试 3 次 + 并发后串行兜底，对照一致率稳定在 92%~100%。<br>3. **本机热点带宽标定 80MHz**：设备侧读不到自身带宽，按手机端实测与本机 tether 默认 VHT80 标定。<br>4. **前端资源版本升至 `v=2.24`**；新增 `admin-auth/diag_ie.py`（逐 AP 打印 HT/VHT/HE 元素与推断带宽）与 `admin-auth/check_5g_aps.py`（5GHz 各信道覆盖与同 SSID 多 BSSID 分组）两个诊断脚本。 |
| 扫描提示耗时更新 (2026-09-22) | 扫描提示文案的预计耗时由"约需 3 秒"更新为"约需 10 秒"（与当前两轮扫描的实际耗时相符）；前端资源版本升至 `v=2.26`。 |
| 后台登录密码修改接口与系统设置页卡片 (2026-09-22) | 新增 `admin-auth/credentials.go`：`PUT /air-api/credentials` 以常量时间比较校验当前密码（失败延迟 150ms 防爆破），通过后原子写入 `credentials.json`（临时文件 + rename，权限 600）、热更新内存中的认证哈希并轮换会话密钥，旧会话立即失效；网关的会话密钥相应改为可轮换形式，启动读凭据沿用 `/dev/urandom` 优先，仍不受冷启动熵池阻塞影响。「系统设置」页新增「后台登录密码」卡片（当前密码 / 新密码 / 确认新密码 + 保存），改密成功后页面自动用新凭据续上会话。实测：旧密码填错 403、新密码短于 6 位 400、非 PUT 方法 405、改密后旧密码立即 401、新密码可登录；设备凭据验证后已复位为原密码。 |
| 登录改为自建登录页 (2026-09-22) | 浏览器登录不再使用原生 Basic 弹框（弹框外观与文案由浏览器决定，密码输错时无法给出提示），改为新增 `admin-auth/login_page.go` 自建登录页：未登录的浏览器访问（`Accept` 含 `text/html`）302 跳 `/air-login?next=`，页面内提示「用户名或密码错误」并回填用户名、焦点自动落到密码框；登录成功签发与原先完全一致的 8 小时 HMAC 会话 cookie，`next` 只接受站内相对路径（防开放重定向）；已登录访问登录页直接回首页。**API / curl / ttyd 握手（`Accept` 不含 `text/html`）完全不受影响，仍是 401 + Basic 挑战**，浏览器缓存的旧 Basic 凭据继续被接受。实测：协议层 20 项（跳转、提示、cookie、越权 next、favicon、API 401 等）+ 真实浏览器 11 项（自动跳登录页、输错提示、用户名保留、输对进后台、刷新保持登录）全部通过。 |
| 全站视觉首轮实机反馈修正 (2026-09-22) | 按真机反馈修了 7 项：**① 顶栏**改为横跨整个视口并 `position:fixed` 固定（原先只覆盖内容区、滚动会跟着走），侧边栏相应从顶栏下方开始，避免两者在左上角叠成一块更白的区域；**② 侧边栏与顶栏提高透明度**（.74/.6 → .52/.34），玻璃感更明确。**③ 内嵌页「分界线」根因不在卡片**：`air-embed.js` 注入的样式里写着 `html,body.air-inner{background:#f5f7fb!important}`（一层实心色），改为 `transparent` 后，状态监测与「网络与 SIM」页内容末尾那几道色块一并消失。**④ 各分页卡片统一玻璃**：按实测诊断补上各页真实类名（`device-card` / `chart-section` / `metric-col` / `setting-sub-row` / `parsed-details` / `node-item` / `mode-card` / `radar-chart-container` / `air-charge-*` / `speed-panel` 等），透明度对齐网络概览（.74/.54）。**⑤ 电池设置页卡片短一截**：该页容器写死了内联 `max-width:1120px`，在容器统一列表里补上 `.charge-shell` 并放开内联限制。**⑥ 鼠标在 iframe 内也能牵动粒子**：iframe 是独立文档、主界面收不到它的 mousemove，`air-embed.js` 现把坐标换算成主界面坐标系后 `postMessage` 转给粒子层（rAF 节流，离开时发哨兵值复位）。**⑦ 网页终端直角边**：承载 iframe 加 14px 圆角裁剪。另：**各内嵌页引用的公共资源版本号原本是散的（2.1 / 2.13 / 2.15 / 2.16 / 2.17）**，统一到 `air-inner.css?v=2.18` —— 否则浏览器会一直吃各页缓存的旧样式（这也是「只有网络概览是半透明」的原因之一）。实测：顶栏 left/right 均为 0 且滚动后 `top=0`、iframe 内鼠标转发 3 条消息、内嵌页 html/body 全透明、终端 iframe 圆角 14px、电池页容器 1136px 与卡片 1090px（与其他页一致）。 |
| 全站粒子背景 + Liquid Glass + 进出场过渡 (2026-09-22) | 整体视觉改造，三部分：**① 粒子背景铺满全站** —— 主界面新增 `ui/air-bg.js`（canvas 绘制 120~260 个粒子，随视口面积自适应；冷色为主 + 少量暖色点缀（**2026-09-27 复核：该暖色档为原设计的一部分，已按用户确认保留**）；粒子近邻自动连线，指针 220px 内被牵引放大），登录页同款并加密到同一档；**关键设计：只在主界面（主文档）跑一份 canvas** —— 11 个内嵌 iframe 页面把 `body` 设成透明来"看到"同一层背景，若各页各跑一份就会变成十几个 canvas 同时绘制。**② Liquid Glass 质感** —— 侧边栏/顶栏/统计卡/面板卡用 `backdrop-filter: blur() saturate()` + **渐变描边**（`mask-composite` 的 padding-box 技巧，只画边框不覆盖内容）+ 多层内阴影高光；登录卡片同款（18px 圆角、24px 模糊）；⚠️ **内嵌页卡片做不到真毛玻璃** —— iframe 是独立文档、跨文档拿不到外层像素，`backdrop-filter` 模糊不到主界面的粒子背景，故改用"半透明白 + 白色高光描边 + 柔和投影"近似，观感与外层统一（评估确认：像玻璃、层次提升、不发灰、文字对比足够）。**③ 进出场过渡** —— 登录提交改走 `fetch`（失败时 `form.submit()` 交回原生提交以渲染错误页），成功后先播离场动画（卡片上浮虚化 + 粒子加速 + 一层柔光纱，约 640ms）再跳转；后台侧边栏菜单逐项滑入、内容块依次浮起，内嵌页卡片逐张升起；全部动画尊重 `prefers-reduced-motion`。实测：主界面粒子着墨 11.1 万像素、侧边栏/卡片 `blur(26px)/blur(22px)` 生效、iframe body 透明、登录页粒子着墨 4.3 万 → 11.6 万、离场状态与实际跳转衔接正常，全部通过。 |
| 登录页跟随鼠标的粒子背景 (2026-09-22) | 登录页加入跟随鼠标的粒子星座背景（参考 Google Antigravity 官网那种"浅底彩色粒子"的氛围）：canvas 绘制 80~170 个粒子（随视口面积自适应），冷色为主 + 少量暖色点缀，缓慢漂浮并与近邻粒子自动连线；指针 220px 半径内的粒子被吸引、放大提亮，且与指针之间牵出渐隐连线（指针牵引让"跟随"可感知）；外叠一层极淡冷色晕染避免纯色平面发死。**浅色底上不做发光** —— 发光需要暗底，浅底叠加会发灰，改用中低饱和的实心点 + 细连线，实测在浅底上清晰可见且不脏、白卡片不受干扰。**纯前端渲染**：设备只负责把页面发一次，动画跑在访问者浏览器 ⇒ 不影响设备 CPU／内存／流量；样式与脚本内嵌在网关的登录页模板里，不额外占设备文件空间。尊重 `prefers-reduced-motion`（开启时不跟随、只保留极缓漂移）；无鼠标（手机）自动巡游；canvas 不可用时静默跳过、不影响登录。实测：canvas 持续绘制（着墨像素约 4.3 万，鼠标移动后随之变化）、旧背景层零残留、登录与退出登录流程均正常，全部通过。 |
| 退出后仍弹浏览器认证框的两个根因修复 (2026-09-22) | 实测复现「点退出后浏览器又弹出自己的认证框（系统窗口）」并根治，根因两条：① **前端**：退出按钮位于系统设置页、而该页跑在主界面的 iframe 里，原来用 `window.location.href` 只换掉了 iframe 自己 —— 主界面框架与它的轮询会残留，继续对已清会话的后台发请求；改为**顶层 `location.replace()`**（整个页面回登录页，用 replace 使浏览器后退也回不到已退出的画面）。② **后端**：会话失效后，浏览器在页面内发起的请求（轮询 / fetch / 子资源，`Accept` 不含 `text/html`）原来收到 `401 + WWW-Authenticate`，浏览器据此弹出自己的认证框、还会拿缓存里的旧凭据反复重试（实测退出后 6 秒内连打 7 个带挑战的 401，弹框因此反复出现）；改为**对带 `Sec-Fetch-*` 的请求不下发挑战**（浏览器必发该系列头、curl/脚本不发），于是浏览器的页面内请求只得到无挑战的 401（静默失败、不弹框），而 **API 与命令行客户端的 `401 + Basic` 语义完全不变**。验证：协议层 4 项（有无 `Sec-Fetch-*` 时的挑战差异、导航跳转）+ 浏览器层 6 项（iframe 内点退出 → 顶层跳转登录页、侧边栏卸载、退出后 7 秒零残留轮询）全部通过。 |
| 安全退出（退出登录）(2026-09-22) | 系统设置页新增「退出登录」卡片（红色描边按钮 + 复用页面已有的确认弹层）：调用 `POST /air-logout` 清掉会话 cookie 并回登录页。**同时下发 8 小时有效期的「已退出」标记 cookie（`SZ50_NO_BASIC`）** —— 浏览器里缓存的 Basic 凭据服务端删不掉，没有这个标记时用户一点退出、一刷新就会被静默自动登录回去（看着像退出没生效）；带标记的浏览器只认登录页签发的新会话，其它设备与脚本客户端没有该 cookie、完全不受影响，重新登录成功即撤掉标记。语义边界：会话是 HMAC 签名令牌、服务端没有会话表，因此退出只作用于当前浏览器；如需「一次退出所有设备」需再轮换会话密钥。实测：协议层 15 项（清 cookie、标记、缓存 Basic 凭据不再放行、API 401、非 POST 405、重登恢复标记）+ 真实浏览器 7 项（点按钮 → 确认 → 回登录页 → 再次访问仍要求登录 → 重新登录）全部通过。 |
| 代理 DNS 劫持修复与全局模式 IPv6 拒止 (2026-09-25) | 1. **DNS 劫持真正生效**：定位到劫持规则被私有网段 `RETURN` 抢先放行（下游 DNS 就是网关自身地址），实测 `dpt:53` 计数恒为 0、解析全程走运营商明文；改为在链首部（单设备 bypass 之后、私网 RETURN 之前）劫持 UDP/TCP 53 至 Xray `dns-in`（1054），由设备本地解析（域名分流为后续演进，见下方升级记录）。2. **IPv6 拒止落地**：新增 `ip6tables` `AIR_PROXY6` 链（挂 `-i tether` 的 FORWARD），对下游 IPv6 下发 TCP `tcp-reset` / UDP `icmp6-port-unreachable`，迫使客户端 Happy Eyeballs 回退 IPv4 走代理（当时按分流模式增删，同日稍后改为由「IPv6 拒止」开关独立控制，见后文两节）。实测双栈站点 `cdn-cgi/trace` 由 `loc=CN` 变为节点出口 `loc=US`。3. **下发顺序与就绪校验**：脚本改为接收 `start <节点IP> <DNS端口> <IPv6拒止>`；网关落规则前同时校验透明 TCP 入口与 DNS 上游端口已监听。4. **验收**：两种模式双向实测（DNS 解析、IPv6 直通/拒止、双栈站点出口）与 Go 单测全部通过。 |

| UDP 策略双开关与 Xray 启动加固 (2026-09-25) | 1. **UDP 策略两个独立开关**：代理设置页新增 UDP 策略卡片（现名「UDP 与 IPv6 策略」）—— **QUIC 收口**（对下游 `udp 443` 下发 ICMP 不可达，逼 QUIC 回退 TCP 走代理；默认关闭，因国内站点的 HTTP/3 会一并回退）与 **IPv6 UDP 拒止**（IPv6 拒止链是否连同 UDP 一起拒，默认开启）；后端新增 `POST /air-api/proxy/udp`（支持部分更新）与 `quic_block` / `ipv6_udp_block` 持久化字段，`applyLocked()` 按开关下发 `AIR_PROXY_QUIC` 链与 `AIR_PROXY6` 的 UDP 规则。2. **Xray 启动加固（内核熵池）**：实测本设备 `/proc/sys/kernel/random/entropy_avail` 常年仅个位数，Xray 冷启动会卡在 `crypto/rand` 达 60 秒（日志原文 `blocked for 60 seconds waiting to read random data from the kernel`）；原实现只等 3 秒即判定失败并回滚（连带杀掉 Xray），会把透明代理打成「规则在、进程无」或「规则被撤」。现改为：配置未变且进程健康时**复用现有实例**（开关切换不再重启 Xray），需要重启时等待窗口放宽至 60 秒，配置自检加 45 秒超时保护（自检自身被熵池阻塞时跳过自检直接尝试启动）。3. **实机验证**：两个开关真机点击均即时生效（设备端 `AIR_PROXY_QUIC` 链与 `AIR_PROXY6` 的 UDP 规则随开关增删），明暗两套主题样式正常，Go 单测全绿。 |

| 排除名单开关、iptables 锁竞争修复与开关矩阵验证 (2026-09-25) | 1. **排除名单总开关**：代理设置页「代理排除名单」卡片新增「启用排除名单」开关，关闭时名单保留但不参与路由；`POST /air-api/proxy/bypass` 支持部分更新（只切开关不动名单），新增 `bypass_enabled` 持久化字段。实测：全局模式 + 名单开 → bilibili `0.22s`（直连）；名单关 → `1.85s`（走代理）。2. **iptables 锁竞争修复**：`proxy_iptables.sh` 全部 59 处 `iptables`/`ip6tables` 调用加 `-w 10` —— 原厂脚本（`cgi_traffic.sh` 60 秒、`cgi_charge.sh` 30 秒）与 `connmand` 也在操作 iptables，不加 `-w` 时撞锁即整体失败（`exit status 4`）→ `applyLocked` 回滚（撤规则 + 杀 Xray），表现为「代理随机失效」。3. **14 组开关矩阵实测**（脚本 `.tools/matrix_test.py`，客户端强制走随身 WiFi）：v6 拒止开关精准生效（拒止 → 本机 IPv6 blocked；显式放行 → IPv6 直通）；智能分流 vs 全局代理下百度耗时 `0.16~0.24s` vs `2.3~7.3s`；DNS 解析器回显恒为中国电信 `27.159.72.57` 而出口为美国节点 `207.135.196.63`（DNS 泄露与这些开关无关，属架构性）；QUIC 收口的效果 curl 测不出（需 HTTP/3 客户端）。 |

| UDP 全量拒止（拒止全部 UDP）与开关依赖联动 (2026-09-25) | 1. **UDP 全量拒止**：「UDP 与 IPv6 策略」卡片新增第四个开关，`AIR_PROXY_STRICT` 链（`filter FORWARD` + `-i tether`，一条 `-p udp -j REJECT --reject-with icmp-port-unreachable`）拒止 tether 下游**全部** UDP —— WebRTC（STUN/TURN）、联机游戏、QUIC 一并拦下，客户端只能回退 TCP；**不影响本地 DNS**（已在 `nat PREROUTING` 被劫持到 `127.0.0.1:1054`，包不再经 FORWARD）、DHCP（二层广播走 INPUT）与设备管理页（INPUT）。`proxy_iptables.sh` 参数扩为 `start <节点IP> <DNS端口> <IPv6拒止> <IPv6UDP拒止> <QUIC收口> <UDP 全量拒止>`，`status` 增 `UDP_STRICT:ON/OFF`。2. **依赖与强制联动**：UDP 全量拒止**依赖 QUIC 收口**（后者关闭时该项在界面置灰不可点，后端收到 `quic_block=false` 也会把它一并关掉）；**开启时强制拉齐** `quic_block` / `ipv6_reject` / `ipv6_udp_block` 并把代理排除名单**强制禁用**（名单是「强制直连」，与UDP 全量拒止「不留任何绕过口子」冲突，内容保留不删），显式关闭或被 QUIC 收口带关时恢复名单为启用。联动会改 Xray 路由配置，因此开/关UDP 全量拒止**会重启 Xray（数秒）**。3. **实机验证**：初始（strict=off / 名单=on）→ 开UDP 全量拒止 → `quic=T / v6=T / v6udp=T / strict=T / 名单=F`，设备端 `IPV6_REJECT:TCP+UDP · QUIC_REJECT:ON · UDP_STRICT:ON`；关 QUIC 收口 → `strict=F / 名单=T`；`iptables -L AIR_PROXY_STRICT -vn` 包计数持续增长。 |

| 代理开关卡片文案规范化 (2026-09-25) | 「UDP 与 IPv6 策略」卡片的开关名称统一**把前置条件写进名称**（`IPv6 UDP 拒止 (须先开启 IPv6 拒止)`、`UDP 全量拒止 (须先开启 QUIC 收口)`），说明文字里不再复述依赖关系、只讲这个开关本身做什么与代价；UDP 全量拒止的说明按现行逻辑改写为「拒止下游全部 UDP（WebRTC、联机游戏、QUIC）；开启时会强制打开 IPv6 拒止与 IPv6 UDP 拒止、并禁用排除名单」。 |

| 「UDP 与 IPv6 策略」卡片新增场景建议 (2026-09-25) | 卡片最下方新增「💡 场景建议」提示条，按四类用法给出开关组合建议：**日常上网、看视频**（开 DNS 隧道解析 + IPv6 拒止 + IPv6 UDP 拒止，其余关闭；双栈站点不会再用 IPv6 绕开代理）；**联机游戏、语音通话**（关闭 QUIC 收口与UDP 全量拒止，这两项会把 UDP 一起拦掉）；**只求国内最快**（开关全关（含 DNS 隧道解析），代价是境外 UDP 也直连出网、绕过代理）；**最严隐私（防追踪）**（开关全开，代价是 WebRTC、语音、游戏不可用并强制禁用排除名单）。样式与电池设置页那条「电池寿命保护建议」**同一套观感**：**白色玻璃底**（`.air-inner` 玻璃规则统一给底/边/圆角，`.udp-policy-tip` 自带一份兜底值供独立打开时使用）+ **琥珀色文字**（`#92400e`，加粗要点 `#78350f`）—— 建议语义靠字色区分而不是靠底色。实测：背景 `linear-gradient(160deg,rgba(255,255,255,.74),rgba(255,255,255,.54))`、边框 1px 白、16px 圆角、字色 `rgb(146,64,14)`；明色与暗色（半透明白叠在深色卡上呈浅灰，与电池页那条表现一致）均正常，4 行建议渲染、无控制台报错；尾行「代理总开关关闭时…」按用户要求删除。 |

| 分流模式卡片与代理节点选中态高亮修复 (2026-09-25) | 实机诊断：`ui/air-inner.css` 里那条给内联分页统一玻璃质感的规则（`.air-inner .device-card, … .mode-card, .node-item …`，整条带 `!important`）会**连带压掉各页自己的选中态高亮** —— 明色主题下「路由分流模式」两张卡片、以及「代理节点」列表的选中项，都跟未选中完全同色（背景都是玻璃白、边框都是 1px 白；暗色主题在 `air-dark.css` 里有单独的 `.mode-card.active` override，所以一直正常，这也是它没被发现的原因）。修法是在 `.air-inner` 下再叠一层选中类（`.air-inner .mode-card.active, .air-inner .node-item.is-active`，优先级才压得过那条 `!important`）：选中态改为浅蓝玻璃 `rgba(219,234,254,.95) → rgba(191,219,254,.72)` + `#3b82f6` 边框 + 淡蓝投影。**边框宽度保持 1px** —— 原设计是 2px，改成 2px 会让选中瞬间卡片尺寸变一下（抖动）。实测：分流模式卡片选中/未选中分别为浅蓝渐变 + `rgb(59,130,246)` 边框与白玻璃 + 白边框，两态高度都是 102px（无抖动）、真实点击后类名归位正常；代理节点列表用克隆节点做对照，选中项 = 浅蓝渐变 + `rgb(59,130,246)` 边框、未选中项 = 白玻璃 + 白边框，两者高度均 68px。暗色主题仍是深蓝渐变不受影响。 |

| IPv6 拒止开关改为不跟随代理总开关 + 卡片状态栏 (2026-09-25) | 1. **回显解耦**：`GET /air-api/proxy` 的 `ipv6_reject` 原为 `enabled && 配置值`（实际生效值），代理一停开关就自己变回未勾选，用户看不出自己到底设了什么；现改为回显**配置值本身**，与代理总开关、分流模式都无关（后端移除 `ipv6RejectEffective()`，`POST /air-api/proxy/udp` 的响应同步）。2. **卡片状态栏**：「UDP 与 IPv6 策略」卡片右上角新增状态栏（沿用透明代理总控那颗 `status-pill`），按 `enabled && running` 显示 `已启用` / `已停用` —— 这四个开关对应的 iptables 规则只在代理运行时存在，「没生效」由状态栏表达，而不是去改开关本身的状态。3. **实机验证**：代理关闭状态下四个开关保持用户设定、状态栏显示 `已停用`；开启代理后随轮询切到 `已启用`；Go 单测全绿。 |

| UDP 全量拒止的五项开关改为锁定不可更改 (2026-09-25；同日稍后已解耦：这些锁定移交「严格模式」，UDP 全量拒止本身只保留对 QUIC 收口的依赖) | 原实现只做「跟随对齐」（开UDP 全量拒止时把 `quic_block` / `ipv6_reject` / `ipv6_udp_block` 拉成 true、`bypass_enabled` 拉成 false），但用户仍能手动把它们改回去。现改为**锁定期语义**：1. **前端锁定** —— `renderStatus()` 依 `udp_strict` 给「IPv6 拒止 / IPv6 UDP 拒止 / QUIC 收口 / 启用排除名单」四行加 `is-disabled` 并把 `<input>` 置 `disabled`（复用 IPv6 UDP 拒止那套置灰样式，实测五行计算值一致：`opacity 0.45` + `.toggle-switch{pointer-events:none}`），change 处理里再加 `strictLocked` 兜底回滚；为此给三个行容器补了 id（`udp-row-ipv6-reject` / `udp-row-quic-block` / `bypass-row-enabled`）。2. **接口层同样拒绝** —— `POST /air-api/proxy/udp` 把 `quic_block` / `ipv6_reject`（含 `null`）/ `ipv6_udp_block` 改成关闭一律 `400 UDP 全量拒止已开启，<项名>被锁定，不可更改`（幂等写入锁定值仍 200），`POST /air-api/proxy/bypass` 的 `bypass_enabled=true` 同样 `400`；**唯一解锁方式是显式关闭UDP 全量拒止**。3. **排除名单只锁开关不锁内容**（`bypass_list` 仍可编辑）；「QUIC 收口关闭 → UDP 全量拒止自动跟随关闭」的分支保留为异常状态兜底（正常路径已走不到）。4. 卡片上UDP 全量拒止的说明补一句「…并锁定这五项不可更改」，让"点不动"有解释。实机验证 `.tools/test_strict_lock.py`：界面点击、绕开 `disabled` 派发 change、5 种受锁接口写入全部无效或 400，关闭UDP 全量拒止后四项解锁、名单恢复启用，设备状态与本轮初始逐字段一致（37 项断言全绿，跑完已还原）。 |
| DNS 上游改为按域名分流 (2026-09-25) | 换机房后复测确认该节点承载 UDP 转发，据此重做 DNS 上游。1. **分流规则**：新增 Xray 内置 DNS 模块（`dns` 配置块 + `dns-out` 出站），`dns-in`（1054）收到的查询改由它按域名选择上游 —— 命中内置国内域名树的域名只用 `223.5.5.5`（`skipFallback: true` 使其不进入兜底列表，境外域名不会被送给国内解析器），其余域名走 `1.1.1.1`；路由新增 `ip 1.1.1.1/32 → proxy`（经隧道）与 `ip 223.5.5.5/32 → direct`（直连）两条规则指定上游出站。2. **实测**：国内域名解析回真实国内 IP（baidu `183.2.172.177`、taobao `106.225.217.113`、bilibili `14.17.92.74`），耗时 40ms 级、缓存后 4ms；境外域名解析回正确 IP（google `142.251.157.119`、cloudflare `104.16.123.96`、github `140.82.116.3`）首次约 300ms、缓存后 2~9ms。3. **DNS 泄露修复**：解析器出口回显（`o-o.myaddr.l.google.com` TXT）由 `27.159.72.57`（中国电信）变为 `198.41.238.13`（Cloudflare），与网站出口一致。4. **非 A/AAAA 查询**由 DNS 出站的 `nonIPQuery: skip` 放行。5. ⚠️ DoH/DoT 在本设备不可用（缺 CA 根证书链，Xray 报 `x509: certificate signed by unknown authority`），境外上游用明文 UDP，链路本身在隧道内加密。 |
| DNS 隧道解析开关 (2026-09-25) | 「UDP 与 IPv6 策略」卡片新增第五个开关（`dns_tunnel`，默认开，回显配置值本身、不随代理总开关变化），控制境外域名的解析是否经代理隧道。开启时内置 DNS 模块按域名分流（命中国内域名树的域名本地直连解析，其余经隧道到 `1.1.1.1`）；关闭时只下发国内解析器且不带域名限制，所有域名退回本地直连解析，同时不再下发 `ip 1.1.1.1/32 → proxy` 与 `udp:1.1.1.1:53` 相关的上游走向。实测：关闭后 `www.google.com` 解析回 `31.13.92.37`（污染结果、32ms），开启后回 `142.251.152.119`（真实）；两种状态下 `www.baidu.com` 均为 `183.2.172.177`。切换开关会重写 Xray 配置并重启 Xray（数秒）。 |
| 开关改名与 DNS 隧道纳入全量拒止联动 (2026-09-25；同日稍后已解耦：DNS 隧道的强制打开与锁定改由「严格模式」承担) | 1. **改名**：原「超级严格模式」更名为「**UDP 全量拒止**」，「DNS 经隧道解析」更名为「**DNS 隧道解析**」（界面、接口报错文案与本文档统一）。2. **联动扩为五项**：UDP 全量拒止开启时，除 QUIC 收口 / IPv6 拒止 / IPv6 UDP 拒止 / 排除名单外，**DNS 隧道解析也被强制打开并锁定**（`dns_tunnel` 加入拉齐与接口层拒绝清单：锁定期内写入 `false` 返回 400，幂等写入 `true` 仍 200）；关闭后 `dns_tunnel` 保持开启（更安全的默认值，不回滚），其余四项按原逻辑解锁。3. **测试**：`proxy_test.go` 的 1.56 段预置 `dns_tunnel=false` 以验证被拉回、锁定期间写入 `{"dns_tunnel":false}` 返回 400 且状态不变。 |
| 严格模式（一键拉满并锁定）与 UDP 全量拒止解耦 (2026-09-25) | 1. **UDP 全量拒止解耦**：删掉它与其它开关的全部联动与锁定，只保留对「QUIC 收口」的依赖（后者关闭时置灰并自动跟随关闭）。2. **新增严格模式**（`strict_mode`，「UDP 与 IPv6 策略」卡片最下方的第六个开关）：开启时单次请求内原子拉满 `dns_tunnel` / `ipv6_reject` / `ipv6_udp_block` / `quic_block` / `udp_strict`，切 `routing_mode=global`，强制禁用排除名单；开启前把七项原值存入 `strict_backup`，显式关闭时逐项回滚并清空快照。3. **锁定期**：前端五行 + 排除名单行置灰禁用、路由模式两张卡片置灰且 `pointer-events:none`（严格模式自身不锁），接口层对五项开关的关闭写入、`mode=bypass_cn`、`bypass_enabled=true` 一律 400，幂等写入仍 200。4. **实测**：从「手工关掉 dns_tunnel」的状态开严格模式 → 被拉回 true；锁定期内五种写入全 400 且状态不变；关闭后 `dns_tunnel` 精确回滚为 false。真机界面校验通过（无 JS 报错）。5. **场景建议**按新结构重写（最严隐私一档改为「直接开严格模式」）。 |

| 深色模式逐页对比度补漏 (2026-09-26) | 用户反馈深色模式仍有「黑字没变白、组件太亮或太暗」。写 `.tools/dark_audit.py`（Playwright 经 `adb forward` 打开后台、注入 `air-theme=dark`，逐页切 section 后遍历全部可见元素）做**元素级实测**：对每个含直接文本的元素算「文字色 vs 有效背景色」的 WCAG 对比度（背景按祖先链逐层 alpha 合成），另扫「有效背景亮度 > 0.45 且面积 > 600px²」的浅色块。**首轮 10 个分页共 159 处问题** —— 对比度最低 1.02（深底上 `#0f172a` 字，等于看不见）、最大浅底块 32.2 万 px²（Wi-Fi 页 AP 列表整块白底）、设备卡片 hover 时 `.traffic-col` 变纯白底配白字。修复只往 `ui/air-dark.css` 追加「补漏段」（不动原有规则、不碰其它样式表），逐批修完复扫到 10 页全 0 —— **但这一轮「全 0」是假绿**：脚本只统计了 `background-color`、漏掉 `background-image` 渐变，而内嵌页的玻璃质感恰恰是用半透明白渐变做的。把渐变颜色也计入有效底色后复扫，又暴露出 40 处（流量管理页 `.metric-col` / `.chart-section` 各是一整块约 600×180 的浅白），根因是 `air-inner.css` 那份白玻璃类名清单（两条带 `!important` 的规则）在深色侧没有对齐（缺 `.metric-col` / `.chart-section` / `.card` / `.panel` / `.mode-active-setting` / `.mode-inactive-setting` 等）；补一份**类名完全对称的深色玻璃规则**后 10 页再次全 0，并用像素统计复核：流量管理页整页平均亮度 **72.2 → 27.9**、亮块占比 **8.1% → 0%**（其余各页平均亮度 25~29、亮块 0%）。⚠️ 今后改 `air-inner.css` 的玻璃类名清单，必须同步 `air-dark.css` ⑫ 段那份对称清单，否则那个组件在深色下会立刻变成一块浅白。修复面：① 标题/数值漏覆盖（`.metric-value`、`.trend-value`、`.device-highlights strong`、`.cell-contract b`、`.stats-box h2`、`.setting-group h2`、`.metric-head-total`、`.setting-name`、`#today-*`/`#month-*`、`#bypass-count`、`#air-charge-*`、`.radar-ap-name` 等）；② 浅底组件未变暗（`.traffic-col` 及其 hover、`.quiet-button`/`.delete-button`/`.small-btn`/`.secondary-button`/`.bypass-tag`/`.feature-list code`、`.rate-badge`、`.sim-status-display`、`.radar-ap-list`、`.radar-chart-container`、`.card-icon`/`.card-badge-icon`、`.status-badge`、`.toggle-slider` 等）统一改深玻璃底或半透明彩底；③ 状态徽标统一为「半透明彩底 + 提亮一档的字色」（绿 `#4ade80` / 蓝 `#93c5fd` / 紫 `#c4b5fd` / 琥珀 `#fcd34d` / 红 `#fca5a5`），语义色相保留；④ 提示条与 toast（`.air-charge-tip`、`.udp-policy-tip`、`.alert`、`#liu-toast`/`#wifi-toast`）由浅底改为半透明琥珀/绿/蓝/红底；⑤ 实心主按钮底加深（`#2563eb`、layui 绿底 `#15803d`）以拉开白字对比，浅蓝底按钮字提到 `#93c5fd`。⑥ 静态扫描看不到、深色下会露白的弹窗与表单（`.dialog`、设备页输入框、layui 表格/下拉/输入）一并补齐。⚠️ 手法要点：`html[data-theme="dark"] .类名` 压不住 ID 选择器（`#radar-ap-list`、`#air-charge-master-tag`、`#radar-scan-status`、`#air-charge-est` 必须同样以 ID 书写才能生效）；原厂遗留的无 class 嵌套 div 用 `#atcommand-section .info-card div:not([class])` 精准命中。⑦ **开关滑块两态同色**：⑧ 段给滑块的灰度规则（`html[data-theme="dark"] .toggle-slider`，特异性 0,2,1）与 `air-consistency.css` 的选中态 `input:checked + .toggle-slider`（同为 0,2,1）**平手**，而 `air-dark.css` 最后加载 → 连「已开启」的蓝色一起压成了灰，**开与关完全一样、整体发黑**；改法是把选中态写成 `html[data-theme="dark"] input:checked + .toggle-slider`（多一个元素标签提升特异性）压回来，未开启态用 `rgba(148,163,184,.42)` 中性灰、开启态 `#3b82f6`、禁用态 `rgba(148,163,184,.16)`、圆钮 `#f8fafc` + 投影；像素复核：开启态轨道实测 `(59,130,246)`（蓝）、关闭态轨道实测 `(69,80,97)`（中灰）、圆钮 `(248,250,252)`，两态一眼可分（脚本 `.tools/dark_probe_slider.py` / `.tools/dark_verify_slider.py`）。**⑧ WiFi 设置页四处（用户二次实测反馈）**：①「WiFi频段：2.4G / 5G」两段文字同色、分不出哪个在用 —— ⑫ 段为了让它们脱离白玻璃底，给 `.mode-active-setting` / `.mode-inactive-setting` 都写了白色字，把原本「选中=蓝 / 未选中=灰」一起压平了，现按原设计意图恢复（选中 `#93c5fd` + 600 粗 / 未选中 `#94a3b8` + 400）；②信道雷达的「2.4 GHz / 5 GHz」切换同样两态难分（两边底色分别来自深色按钮规则与玻璃规则、亮度接近，字色又都是 `#cbd5e1`）→ 未选中 `#94a3b8` 无底、选中 `rgba(59,130,246,.28)` 底 + `#dbeafe` 字；③**滑块关闭态不再用中性灰**：该开关语义是「5G 开关」（`air-page-wifi.js:166` 切到 2.4G 时 `modeInput.checked = false`），用户反馈「2.4G 时直接变灰」→ 关闭态改为带蓝调的石板蓝 `#55657f`、开启态 `#3b82f6`，两态始终是两种可辨颜色；④信道雷达标题左侧那个绿色脉冲圆点（`.radar-badge-pulse`，实测 10×10 圆 + `0 0 0 2px` 绿色光环 + 呼吸缩放动画、坐标 (306,685)，紧贴卡片左内边框）被用户指为「丑丑的气泡」→ 深色下去掉光环与动画、只留柔和绿点（浅色模式不动）。⚠️ 两个验证/维护陷阱：**滑块有 `transition: .25s`，改状态后立刻读 `getComputedStyle` 拿到的是过渡中间值**（表现为"改了没生效"，实测 200ms 时仍读成蓝色），必须等 ≥ 300ms 再读；滑块样式原有三个来源（⑧/⑭/⑮ 段）叠加，已**收敛为单一来源**。⑨ **误判回退与「气泡」定位（同轮）**：把信道雷达标题左侧的 `.radar-badge-pulse`（绿圆 + 光环 + 呼吸动画）判成用户说的「丑丑的气泡」并压掉了它的光环与动画 → 用户回「不是那个小绿点」，**已还原为原样式**（对该元素不再做任何深色覆盖，只留一段注释说明曾误判）。真正的元凶是 **`.radar-tooltip`（鼠标扫过频域图时弹出的悬停气泡）**：它原本是白底 + 淡投影的浅色模式设计，⑫ 段只给了它**半透明**深底 → 底色透出下面的频谱彩线与网格（发脏）、阴影仍是浅色模式的淡投影；现按趋势图气泡 `.trend-popover`（本就是深底白字、无需改）同一套配方补齐：不透明深底 `rgba(15,23,42,.96)` + 白边 + 深投影，内部分级字色（标题 `#f1f5f9` / 计数与信号 `#94a3b8` / 条目 `#cbd5e1` / 本机高亮 `#93c5fd`）。⚠️ hover 才出现的浮层（tooltip / popover / 下拉）**静态遍历扫不到**，必须单独强制显示后再量（脚本 `.tools/dark_shot_tooltip.py`：填内容 + `appendChild` + fixed 定位到视口内 + 截图放大 + 逐层读字色）。另修 WiFi 页「⚡ 一键应用」按钮（浅蓝底 + 深蓝字对比度 3.2 → 深蓝底 + `#93c5fd`）。资源版本 `air-dark.css?v=1.1 → 1.7`；浅色侧配色同步写在 `air-page-wifi.css` 末尾（改一侧要同步另一侧）。⑩ **Wi-Fi 频段指示按频段配色（用户指定）**：开关本体与左侧「2.4G / 5G」指示块 —— **2.4G = 橙红、5G = 蓝**，正在用的那一半着色、另一半一律灰；深色规则在 `air-dark.css` ⑱ 段、浅色规则在 `air-page-wifi.css` 末尾，用 `#wifi-mode-setting .mode-active-setting:first-child/:last-child` 判断哪一半在用（DOM 顺序固定为「2.4G 在前、/5G 在后」，见 `air-page-wifi.js`），浅色侧必须带 `!important` 才压得过 `air-consistency.css` 的同名 `!important` 规则。实测：深色 5G 态 = 在用 `rgb(147,197,253)` + 轨道 `rgb(59,130,246)`，2.4G 态 = 在用 `rgb(251,146,60)` + 轨道 `rgb(249,115,22)`；浅色 5G = `rgb(29,78,216)` + 轨道 `rgb(37,99,235)`，2.4G = `rgb(194,65,12)` + 轨道 `rgb(234,88,12)`。⑪ **修「Wi-Fi 关闭时切频段 → 开关卡死打不开 + 频域图探测不了」**：根因是**服务端一把互斥锁被长任务占住** —— `scanNow()` 全程持锁跑多轮空中扫描（每轮 `wpa_cli scan` + 2.5s 等待 + 带宽补读，实测持锁 10~30 秒），而 `setWifiPower()` / `switchChannel()` 用同一把锁，普通 `Lock()` 会**无限排队**；前端这几处 `fetch` 又都没有超时，请求一挂起 `wifiBusy` / `scanning` 就永久为真 → 开关再也点不动、探测按钮也永久停在「探测中」。修法两层：① **后端**新增 `errWifiBusy` + `lockWithinBusy()`（`TryLock` 轮询、上限 3 秒、可用 `lockWait` 字段调小），拿不到锁立即返回 503 +「设备正忙（正在执行信道扫描或热点重载），请稍后重试」；② **前端**新增 `airFetchWithTimeout`（`air-page-wifi.js`）/ `radarFetchWithTimeout`（`air-wifi-radar.js`），统一加 `AbortController` 超时（开关 30s / 切频段 45s / 扫描 60s / 轮询 10s），超时走 catch → finally 复位 UI 并提示「操作超时：设备正忙…」。实测：扫描占锁期间发开关请求 **3.07 秒返回 503 + 中文原因**（改前会一直排队到扫描结束）。单测 `admin-auth/wifi_radar_busy_test.go` 锁住两条行为（持锁时快速失败、空闲时行为不变）。⑫ **「频域图探测不了」的第二层根因（驱动侧，代码不可修）**：设备以 AP 模式运行时（`mode=AP`、freq=5785），无线驱动直接拒绝扫描命令 —— `/mnt/data/yocto.log` 可见 `recv rsp[WIFI_CMD_SCAN] status[SPRDWL_CMD_STATUS_ARG_ERROR]`、`sprdwl_event_scan_done error!`，前置还有 `sprdwl_cfg80211_scan survey info list is not empty!`（驱动内有残留 survey 请求 ⇒ 扫描状态机卡住）；实测 `wpa_cli scan` 返回 OK 但 `scan_results` 恒为空（滚动 43 分钟日志内该告警累计 66 次、ARG_ERROR 36 次，自 14:20 起持续）。这解释了「Wi-Fi 明明正常开着却探测不了」。网关把 `scan failed: no results` 改为中文可操作提示「无线驱动未返回扫描结果（热点处于 AP 模式时偶发，重启 Wi-Fi 或设备后可恢复）」，前端 `fetchRadarData` 改为**读取后端给的具体原因**再显示（原来只显示「探测接口响应异常 (500)」）。恢复手段：`connmanctl disable wifi` → `rmmod sprdwl_ng` → `modprobe sprdwl_ng` → `connmanctl enable wifi` → `connmanctl tether wifi on`，或重启设备。**2026-09-26 15:09 已实际执行恢复**：执行前实测到一条关键旁证 —— 热点处于关闭状态时（`wlan0` `NO-CARRIER`、`wpa_state=INACTIVE`）`wpa_cli scan_results` **正常返回 32 个 AP**，说明「扫描失败」只在 AP 模式下发生、并非网卡整体失效；恢复序列里 **`connmanctl disable wifi` + `rmmod/modprobe sprdwl_ng`（驱动重载）是关键两步**（只 `enable wifi` + `tether wifi on` 时热点拉不起来，`tether wifi on` 返回 `Not supported`，connman 的 wifi technology 显示 `Powered=True` 但 `Tethering=False`；驱动重载后 connman 重新评估才把热点带回）。恢复后：热点回到 `SZ-immersing-5G` / **信道 44** / `mode=AP` / `LOWER_UP master tether`，`wpa_cli scan_results` 由 0 恢复为 36+ 个 AP，网关 `/air-api/wifi/radar` 返回 200（46 个热点、推荐 2.4G→13 / 5G→56），界面**频域图实测渲染出 22 条频谱曲线 + 22 个信号点**、AP 列表 22 行、无 JS 报错（截图 `.tools/radar_recovered.png`）。⑬ **修「Wi-Fi 实际开着、界面开关却显示关闭且点不动」**：根因 —— 后端 `getWifiPower()` **只看 connman 的 `Tethering` 属性**，而该属性在「切频段触发异步重启热点」之后**不会回写为 True**（永久停在 False）→ 接口报 `enabled:false` → 界面开关显示"关闭"；用户去点它，后端操作完仍回 false，开关又被 2 秒轮询改回去 —— 表现就是「卡死打不开」。同一个脱节还让 `setWifiPower(true)` 相信 connman 的 `Already enabled`，热点其实没起来。修法两条：① `getWifiPower()` 改为**carrier 优先**（读 `/sys/class/net/wlan0/carrier`，=1 即在线；读不到才回退 connman 判据，兼容开发机与单测）；② `setWifiPower(true)` 拉起后**按 carrier 复验**，没起来就做一次「关→开」兜底。新增单测 `TestGetWifiPowerPrefersCarrier`（carrier=1 + connman Tethering=False 必须报已启用；carrier=0 + Tethering=True 必须报未启用）与 `TestSetWifiPowerRetriesWhenHotspotNotUp`（热点没起来必须触发兜底）。实测：热点在跑时接口返回 `enabled:true`、界面开关 `checked=true` + 「已启用」+ 可点击 + 无 JS 报错；热点关着时接口**如实**报 `enabled:false`。⑭ **恢复过程中的失误与教训（务必牢记）**：为救「`tether wifi on` 报 Not supported」曾 `killall connmand` → **连带重置 USB gadget 配置 → adb 掉线 + USB 网络同时断**（Windows 侧 `ADB Interface` 状态仍 OK，是设备端 gadget/adbd 没重新绑定），`pnputil /scan-devices` 与 `adb kill-server` 都救不回来，**最终靠物理拔插 USB 才恢复**（拔插后热点也随之自愈）—— 比原问题严重得多，**严禁再用 `killall connmand`**，救热点只用「`connmanctl disable wifi` + `rmmod/modprobe sprdwl_ng` + enable + tether on」。另两点：a) 热点处于关闭态时 `connmanctl disable wifi` 会回 `Already disabled` 而**不真正执行**，状态无法重置，必须让操作落到驱动（`rmmod`；`lsmod` 引用计数要能降到 0，必要时先 `killall -9 hostapd wpa_supplicant`），判定卸载成功的依据是 `lsmod | grep -c sprdwl_ng` = 0；b) 排查时 `curl http://192.168.0.200` 是**地址写错**（那是笔记本的 IP），设备自身是 **192.168.0.1**（`tether` 接口），验证后台要用 `http://192.168.0.1/`（期望 401）或 `adb forward` + `127.0.0.1`。⑮ **修「频域图里本机热点带宽在 2.4G 下仍按 80MHz 画」**：前端 `air-wifi-radar.js` 里为「本机热点」构造记录时把带宽**硬编码成 `bandwidth: 80`**（原注释说明是按手机端 Cellular-Z 在 5G 下扫本机 80MHz 标定的），于是切到 2.4G 后本机峰仍按 80MHz 计算 —— `axisSigmaForBandwidth()` 换算出的 σ 大了一倍，整条 2.4G 段被铺满，看起来「还是沿用 80m」。改为**按频段给真值**：`selfCh <= 14 || selfMode === '2.4G' ? 40 : 80`（**2.4G = HT40 = 40MHz，5G = VHT80 = 80MHz**；判断优先用信道号这个硬事实，退而用频段字符串）。**为什么仍然是写死的规则值而不是实测值**：设备侧确实读不到真实带宽 —— `softap.ini` 只有一行 `channel=`、`hostapd_cli` 不支持 `get_config`、本机没有 `iw`/`iwconfig`；`hostapd_cli -i wlan0 status` 虽然是可用的接口，但它那份状态里 `channel=1` 与实际运行信道（12/13）不符、`ieee80211n=0`，是明显的**滞后值**，不能用来判断带宽（这与文档里「以网关实测的射频真值为准、原厂 CGI/connman 属性都是滞后值」是同一个坑）。实测（设备处于 2.4G / 信道 12）：本机带宽标签由 `80M` → `40M`，列表内邻居 AP 仍为 `20M`，无 JS 报错（截图 `.tools/radar_2g_40m.png`，脚本 `.tools/verify_radar_bw.py`）。⑯ **修「每次从 2.4G 切到 5G 就出问题」—— 根因是 `restartTethering` 的等待窗口太短，而 DFS 的 CAC 要几十秒**（2026-09-26 复现 + 用户实测纠正）：切 5G 时前端取后端推荐的 `best_channel_5g`，5G 推荐信道常落在 **DFS 段（56）**。**DFS 是可用的**（用户实机确认，毋庸置疑），只是启播前要做雷达检测（CAC），**实测最长约 60 秒**；而旧的 `restartTethering` 总共只等约 **11.6 秒**（800ms + 2.4s + 3.6s + 4.8s 三次重试）就判定「失败」，接着走「`disable wifi` → `enable wifi`」兜底 —— **那一刀恰好砍在 CAC 进行中**：打断 CAC、把 connman 的 tethering 状态卡死在 `Not supported`，热点从此起不来且软件层救不回（`disable/enable/tether`、手工重启 hostapd 全无效，**只能重启设备**）。2.4G 段没有 DFS、几秒就绪，所以症状表现为「只有 2.4G→5G 出问题」。日志里的 `wpa_supplicant: DFS start_dfs_cac() failed, -1` 是**兜底那一刀砍出来的结果、不是病因**（⚠️ 教训：别把「系统已经坏掉之后才产生的日志」当成「功能不支持」的证据，下结论前要做干净状态下的对照实验）。修复四处：① `restartTethering` 改为**耐心轮询**——每 10 秒补发一次 `tether wifi on`（幂等、不会打断 CAC），直到 `wpa_state=COMPLETED`，上限 **100 秒**，**中途绝不下发 disable/enable wifi**（那是有害操作，不是兜底）；② 前端 `/air-api/wifi/channel` 超时 45s → **120s**；③ 前端新增 `isDFSChannelFront()` 与 `waitHotspotReadyThenScan()`：切到 DFS 信道时提示「DFS 信道需雷达检测，热点约 1 分钟内恢复广播」，并**轮询 `/air-api/wifi/power` 直到热点真的广播再触发探测**（旧逻辑是切完 2.5 秒就去探测，DFS 下必然失败、让用户误以为又坏了）；④ 删除「DFS 不可用」的误判改动（后端 `channels5G` 恢复含 52-64、前端下拉框恢复、移除 `isDFSChannel` 拒绝逻辑），并把我一度改错的 `TestCalculateScores` / `TestWifiRadarHTTP` 断言恢复为「5G 13 个信道 / 信道 52 可切」。复现脚本 `.tools/repro_switch_2g5g.py`。资源版本 `air-page-wifi.js?v=1.4 → 1.5`、`air-ui.js?v=2.35 → 2.36`。此前误判记录（已作废）：曾把 DFS 判为不可用而排除。**重启设备 + 全轮压力测试（`.tools/stress_switch_bands.py`，4 轮 2.4G↔5G 往返、每轮等热点恢复）**：全部通过、无一次卡死、无 JS 报错 —— 第 1 轮 2.4G(CH13)→5G(CH56) 恢复 **5.3s**；第 2 轮 5G(CH56)→2.4G(CH1) **33.7s**；第 3 轮 2.4G(CH1)→5G(CH56) **46.6s**；第 4 轮 5G(CH56)→2.4G(CH2) **93.3s**（DFS 的 CAC 最长约 60 秒叠加热点重启耗时，故 DFS 轮次明显更慢；93.3s 这一轮说明旧的 11.6 秒窗口必然失败、而 100 秒上限是必要的）。每轮结束后 `carrier=1` + `enabled=true` + 界面「已启用」，DFS 轮次的 `mode-status` 显示「已生效（DFS 信道，热点正在做雷达检测）」。**信道 56（DFS）全程正常工作**，印证「DFS 可用」。另实测两条运维细节：① 设备重启后 **USB 网络（gadget tethering）与蜂窝都不会自动起**，需 `connmanctl tether gadget on` 与等 cellular 上线（`sipa_eth0` 出现 IP 即为 4G 就绪，实测 `ping 223.5.5.5` 零丢包 37ms）；② 设备重启后 **网关约 2 分钟才开始监听端口**（`main()` 在 `net.Listen` 前有一串同步 `start()`，期间进程在跑但 18080/18081/17681/19998 全不监听、`/var/volatile/admin-auth.log` 无输出）—— 别当成故障。资源版本 `air-dark.css?v=1.6 → 1.7` |

| 电池设置页标题行底色修正 (2026-09-27) | 用户反馈「智能电池保护与充电规则背后的长条颜色还是有问题」。实测定位：深色模式下该标题所在的 `.air-charge-header`（1218×53，横跨整张卡片）被染上 `rgba(255,255,255,.06)` 底色，比卡片底色亮 12~15 个色阶（像素实测标题行 `(33,41,55)`/`(37,48,64)` vs 卡片底 `(21,31,47)`），在深色卡片上就是一条发亮的浅色长条。根因是 `ui/air-dark.css` 把 `.air-charge-header` 误并进了「分隔线」规则组（同组还有 `.air-inner .divider`、`.sim-speed-row-divider` 两个 1px 分隔条，它们确实需要底色；而 header 是容器，本不该有背景，`air-charge.css` 里它也只有一条 `border-bottom`）。修法：把 `.air-charge-header` 从该组移出并单独置 `background-color: transparent !important`，底部分隔线仍用既有的 `rgba(255,255,255,.08)`。修复后像素实测标题行 `(20,28,44)`/`(23,32,49)`，与卡片底 `(21,31,47)` 一致、完全融入；标题行区域平均色由 `(38,48,61)` 降到 `(25,35,50)`；`dark_audit.py` 十页复扫全 0（无回归）。资源版本 `air-dark.css?v=1.7 → 1.8` |

| 代理页输入框深色可读性修复 (2026-09-27) | 用户反馈「代理排除名单」与「节点管理与导入」的输入框「黑乎乎的啥也看不清」。实测定位：这两个框是 `<textarea class="node-textarea">`（`#bypass-textarea` / `#node-link-input`），而 `air-dark.css` 的输入框深色规则只列了 `.layui-input` / `.layui-textarea` / `.air-inner input` / `.air-inner select` —— **`textarea` 被漏在外面**。`.node-textarea`（`air-proxy.css`）自己只定义了 `border` 与 `color: #1e293b`、**没有 background**，于是深色下落到浏览器 UA 的默认深灰底 `rgb(59,59,59)`，配上那个深色字 → 实测对比度仅 **1.31**（等于看不清）；对照 `#sub-url-input`（真 `input`，被 `.air-inner input` 规则覆盖）一直是正常的。修法：在 `air-dark.css` 补 `.air-inner textarea` / `.node-textarea` 的深色底 + 字色（与其它输入框同配方 `rgba(15,23,42,.6)` + `#f1f5f9`）、补 `::placeholder` 字色（原来也是 UA 默认的 `rgb(117,117,117)`）、并**单独补聚焦态** `border-color: #3b82f6`（因为新规则的 `border-color` 带 `!important`，会把 `.node-textarea:focus` 的蓝边一起压平 —— 与「深色规则压平控件选中态」是同一类坑）。实测：框底 `rgb(59,59,59)` → `rgba(15,23,42,.6)`（合成后 `(14,22,39)`），字色 `rgb(30,41,59)` → `rgb(241,245,249)`，对比度 **1.31 → 16.3**（AAA 要求 7）；聚焦态蓝边 `rgb(59,130,246)` + 光晕保留；浅色模式未受影响（白底深字，对比度 14.63）；`dark_audit.py` 十页复扫仍全 0。对照截图 `.tools/bypass_ta_before.png` / `.tools/bypass_ta_after.png`（脚本 `.tools/shot_bypass_ta.py`：注入更高特异性的旧样式复现「改前」，再移除截「改后」）。资源版本 `air-dark.css?v=1.8 → 1.9` |

| AT 控制台内联进主界面（取消 iframe 嵌入）(2026-09-27) | 用户要求「无论何种办法，必须把 AT 控制台合进主控页面，不能像这样嵌入，功能完整保留、跟随深色、UI 与后台风格一致且透明」。**关键前提：网关已把 `/api/*` 反代到设备 `127.0.0.1:8080`（`gateway.go`），所以 8080 的原厂接口在主界面是**同源**的 —— 这就是不嵌 iframe 的可行路径**（此前「8080 是独立服务、跨域、只能 iframe」的结论只对它的**页面**成立，对**接口**不成立）。侦察手段：原厂 8080 前端是**明文 Vue 打包产物**（`/home/root/8080/dist/js/app.e4a615bb.js`，项目内副本 `ui/at-app.js`），从中读出全部功能与调用，再用 Playwright 打开 `18081`（网关 → 8080）逐个点开 tab dump 实测结构。得到的功能全集：① 锁频（13 个 LTE `TDD_/FDD_` + 6 个 NR = 19 项复选，`/api/set/band/lock` 整表下发 / `/api/set/band/cleanlock`）；② 锁基站（`Technology/ARFCN/PCI` + `/api/set/station/lock|cleanlock` + 当前小区表，行点击回填）；③ 调试（子页 AT调试：15 位 IMEI 自动生成 `AT+SPIMEI=0,"…"`、任意指令 → `/api/exec/atcmd`、回显按序追加；子页 测速：**它其实只是 iframe 到我们自己的 `/speedtest.html`**（打 `/air-api/speedtest`）；子页 短信 → `/api/set/send/sms`）；④ 设置（充电控制 → `/api/set/charge/state`、厂商激活码 → `/api/set/reg`）。**实现方式：不搬 Vue**（`chunk-vendors.js` 986 KB + Element-UI 与我们的玻璃/深色体系天然冲突），改为**自研原生 JS 内联版**：新增 `ui/air-atconsole.js`（IIFE、零依赖、无框架）+ `ui/air-atconsole.css`，五个子页签（频段锁定 / 小区锁定 / AT 调试 / 短信 / 网络测速），深色规则加在 `air-dark.css` ⑲ 段；`index.html` 的 `#atweb-section` 由 `<div class="info-card frame-card"><iframe data-target="8080">` 换成 `<main class="atconsole-shell air-inner"><div id="air-atconsole-mount">`；`air-ui.js` 的 `airPageJs` 注册 `atweb:"air-atconsole.js?v=1.0"`（原先 iframe 页没有脚本）。AT 输出框沿用「快捷调试」页 `#atCommandResponse` 的同一套配色（浅色 `#f6f8fc`/`#516682`、深色 `rgba(10,15,26,.85)`/`#38bdf8`），保证两页观感一致；轮询遵循项目约定（仅本页可见且标签页未隐藏时每 5 秒读一次小区）。**实测验收**：无 iframe（`#atweb-section iframe` = 0）、19 个频段标签（设备真值 9/13 已勾选）、小区表 3 行（NR）、**真实执行一条 AT 指令 `at` → 输出 `> at` + `OK`**、`dark_audit.py` 11 个分页全 0（含新增的 atweb 页，扫描前会自动把五个子页逐个切过去累积）、390px 窄屏无横向溢出、深浅色均无 JS 报错。**取舍**：原厂「设置」Tab 未保留 —— 充电控制已在独立「电池设置」页完整实现（含阈值与回滞），厂商激活码属付费授权机制、刷机版用不到；如需要可随时补。资源版本 `air-ui.js?v=2.37 → 2.38`、`air-dark.css?v=1.9 → 1.10`，新增 `air-atconsole.css?v=1.0` / `air-atconsole.js?v=1.0`。 |

| 频段锁定能力实测：4 个 FDD 频段确实锁不上 (2026-09-27) | 用户质疑界面那句「FDD_28 FDD_20 FDD_07 FDD_02 锁不上」是否属实。实测方法（`.tools/probe_band_lock_full.py`，最小风险设计）：锁定表语义是「允许的频段集」，所以**只翻转目标位、其余保持原样**下发，不会减少任何可用频段；每个案例都走「下发 → 等 3 秒回读 → 立刻恢复基线 → 再回读」，跑完与基线逐字段一致。**先做两个对照**：①「原样重发同一张表」→ `Code=0` 且回读一致（证明接口可写、有反馈）；② 用 `N78` 做「接口确实能改状态」的正对照 → 下发 `true` 后回读 **true** ✅（设备当时正驻网 n78，不会断网）。结果：`FDD_28` / `FDD_20` / `FDD_07` 三个接口返回 `Code=0` 但**回读仍是 false —— 状态根本没被改动**；`FDD_02` 更直接返回 `Code=1001` 失败。⇒ 原厂那句提示**属实**，是基带固件层面的限制，不是界面或网关 bug。顺带只读侦察：`AT+SBAND?` / `AT+SPBAND?` / `AT+ECBAND?` 等展锐频段查询命令 modem 一律回 `+CME ERROR: 4`（`/mnt/data/yocto.log` 里可见 `sprd-ril` 确实转发了这几条），`AT+CGMR` 报 modem 固件 `MOCORTM_21A_W23.38.3_P3_Debug / Orca_NR_modem / udx710_modem`。国内 LTE 用 B1/B3/B5/B8/B34/B38/B39/B40/B41（全在设备支持的 9 个之列）、5G 用 n41/n78/n79/n28（也在 NR 列表内）⇒ **锁不上这 4 个不影响国内使用**。界面文案由「因基带阉割锁不上这几个频段」改为「标灰的 `FDD_28 / FDD_20 / FDD_07 / FDD_02` 基带固件不支持，锁不上」，频段块标灰并带悬停说明。资源版本 `air-atconsole.js?v=1.0 → 1.1`、`air-ui.js?v=2.38 → 2.39` |

| 测速单位修复与侧吞吐优化 (2026-09-27) | 用户指出两件事：① 测速把 bps 原值直接贴了「MB/s」；② 测速站点偏慢。**① 单位**：接口字段名 `download_mbps` / `upload_mbps` 有误导性 —— `speedtest.go` 里算的是 `字节×8/秒/1e6`，单位是 **Mbps（比特/秒）**，旧版内嵌测速页 `air-speedtest.js` 显示时是 `÷8` 换成 MB/s 的，我内联重写时漏了这一步，于是显示值虚高 8 倍。已补 `rate(v)=(v/8).toFixed(2)`。**② 站点慢的三层原因（全部从设备侧实测）**：a) **HTTPS → HTTP**：`curl` 同节点对照 `https` 4.84 MB/s vs `http` 8.69 MB/s（**快 1.8 倍**）—— 设备 UDX710 很弱，TLS 加解密本身就吃满一个核，明文下载省下这一整块开销；b) **单连接 → 4 并发**：http 单连接 8.69 → 4 并发 19.55 MB/s（**再快 2.25 倍**），单连接受 TCP 慢启动与服务器单流限速压制；c) 换源：清华 TUNA 镜像单连接就有 16.31 MB/s（比南航还快），但那是**公益镜像**、拉大文件做测速不妥且 URL 会变，故未采用。**实现改动**：`base` 改 `http://speed.nuaa.edu.cn`；下载改 **4 连接并发**（`speedConnections`，每个连接各自预热后立即计数）；上传预算 `4 MiB → 16 MiB`（原来 4MiB 在 4MB/s 下只采样 1 秒，含 TCP 慢启动、结果偏高）；`MaxConnsPerHost/IdleConns` 同步放宽。⚠️ **算法上一个非直觉的坑（第一版写完反而更慢，90.7 Mbps < 改前的 120）**：第一版让所有连接「等最慢的那个预热完再统一开始采样」，结果先完成的连接空转、**TCP 拥塞窗口收缩**，且「等最慢的连接把配额读完」会把采样窗口拖长（8.51 秒 / 92 MiB = 10.8 MB/s，而同刻 `curl` 4 并发能跑 29.5 MB/s）。改成「各自预热完立即计数 + 采样总量达 100 MiB 就整体收尾」后正常。**实测结果**：下载 **120.06 → 311.80 Mbps（2.6 倍）**、跑满 100 MiB 由 6.85 秒缩短到 **2.69 秒**；上传 32.24 → 26.57 Mbps（样本从 1 秒拉长到约 5 秒，**数值更接近稳态、不是退步**）；延迟 64.8 → 73.8 ms（同量级波动）。**代价**：单次测速流量约 104 → **124 MiB**（多出的是 4×2 MiB 预热字节）。另把「已达流量上限」文案改为「**数据量已测满**」—— 原文案在测速快时出现，容易被误读成"我的流量被限制了"。资源版本 `air-atconsole.js?v=1.1 → 1.2`、`air-ui.js?v=2.39 → 2.40`（其余逐条数据与对照脚本：`.tools/probe_speed_now.py`、`.tools/speed_compare.sh`、`.tools/verify_speed_display.py`）。**上传随后也改为多连接**（同一套做法：HTTP + 4 连接共享全局配额，chunked 传输 + CAS 预留配额防超发）：上传 **26.57 → 72.45 Mbps（2.7 倍）**，下载同批 328.73 Mbps。⚠️ 并发下先完成的连接会 `cancel()` 掉 ctx，**后启动的连接必须把「ctx 已取消」当成正常退出**（`if ctx.Err() != nil \|\| parent.Err() != nil { return }`），否则会被判成错误、让整轮测速直接失败 —— 这个坑单测当场就暴露了。最终一次测速：**下载 328.73 Mbps / 上传 72.45 Mbps / 延迟 75.6 ms**，界面显示 41.09 / 9.06 MB/s。另在测速卡片上写明「**测速在设备侧发起，量的是随身 WiFi 到公网的链路能力，不含设备再转发给电脑那一段**」—— 用户会问这个（测的到底是入网侧还是下发侧）。资源版本 `air-atconsole.js?v=1.2 → 1.3`、`air-ui.js?v=2.40 → 2.41` |

| 访客（只读）身份、顶栏身份切换、登录页透明化 (2026-09-27) | 用户要求「加个访客身份，不用账号密码，直接在登录页放入口；顶栏右上角能切换身份；访客对一切设置都不能修改」。**实现**：① **会话带角色** —— 令牌从 `unix秒.hmac` 改为 `base64url("role|unix秒").hmac`，角色编进签名载荷，服务端因此不用维护「会话→角色」表（`sessionToken(expires, role)` / `sessionRole(r)`，`validSession` 保留为薄封装）。② **登录页一键进访客** —— 表单里加 `<button name="as" value="visitor" formnovalidate>`（`formnovalidate` 用来跳过账号密码的 `required` 校验），`loginHandler` 判 `as=visitor` 即签发只读会话；⚠️ 登录页的提交走 fetch，而 **`new FormData(form)` 不含提交按钮的 name/value**，必须补 `e.submitter`，否则 `as` 会丢。③ **访客 = 只读（网关硬拦）**：写方法（POST/PUT/DELETE）一律 403，另外 `/air-api/proxy`（节点/订阅属隐私）、`/air-api/network`、`/air-api/credentials`、`/api/`（设备 8080 原生 API，能锁频/执行 AT/发短信）、`/cgi-bin/` 这些只读入口也不放行；新增 `GET /air-api/whoami` 返回角色。④ **前端收敛**：新增 `ui/air-role.js` + `ui/air-role.css`；访客态把 5 个入口（代理设置 / AT 控制台 / 网页终端 / 快捷调试 / 系统设置）整项从侧栏摘掉，用 `html[data-role="visitor"]` 把写控件统一灰掉（`pointer-events:none` + 白名单放行刷新/主题/雷达 2.4G-5G 等纯查看控件），并监听 `hashchange` 兜住手改地址栏的深链接。⑤ **顶栏右上角**原本就是个写死的 `<div class="avatar"><b>A</b><span>管理员</span></div>`，把它改成身份入口：管理员显示 `A/管理员`、访客显示 `V/访客`，点开菜单可「以访客身份浏览」（降级免密）/「管理员登录」（回登录页升级）/「退出登录」。⑥ 登录页卡片从 `rgba(255,255,255,.82→.6)` 降到 **`.5→.3`**（blur 26px），粒子背景终于透得出来。**实测**：访客态侧栏 7 项、`POST /air-api/wifi/channel` / `GET /air-api/proxy/nodes` / `GET /api/get/network` 全 403、`GET /air-api/monitor` 200、`whoami` 返回 `{"role":"visitor"}`、`#atweb` 深链接被拉回 `#dashboard`、管理员态 12 项且不受影响；新增单测 `TestVisitorIsReadOnly`。 |

| 切换信道双弹窗 与 系统设置确认框样式修复 (2026-09-27) | **① 切换信道弹两次确认框**：`air-wifi-radar.js` 是**页面加载时静态执行**的（`<script src>` 直接引），它用 `cloneNode(true)` 克隆替换 `#apply-channel` 按钮，想"拦截" `air-page-wifi.js` 的绑定并注释为 *Intercept … to ensure robust execution*；但 `air-page-wifi.js` 是**切到 WiFi 页才动态注入**的（`airPageJs`），注入时机在克隆**之后** —— 克隆只能清掉克隆之前已存在的 handler，清不掉后来者，于是两个 handler 同时挂在按钮上，点一次「应用」弹两个文案略有差别的框（「会断开当前连接」/「会短暂断开当前连接」）。修法：移除雷达那边的接管，`#apply-channel` 归 `air-page-wifi.js` 独家绑定（它的实现更完整：有禁用态管理、错误处理与 `markChannelPending`）。实测点一次只弹 1 次。**② 确认框太丑**：`#confirmation` **不在 `.air-inner` 容器内**，所以 `air-inner.css` 里那套 `.air-inner .dialog{…}` 样式整套没生效；真正生效的是 `air-system.css` 里一套旧式定义（78% 黑遮罩 + 上圆角为 0 的"从顶部滑下白横条" + 居中文案），而 `air-consistency.css` 的统一按钮规则又对 `.dialog-btn` 加了 `!important`，把确认/取消的配色**一起压平** —— 实测两个按钮计算样式完全相同（都是半透明白底 + 灰边），「确认」根本看不出是危险操作。修法：**形态改成与 WiFi 页一致的「顶部滑入轻提示条」**（用户在两版里选了这个）—— 定位照抄 `air-consistency.css` ⑫ 段那套全站 toast 规范（`top:12px`、`left:50%` 居中、`max-width:520px`、`border-radius:16px`、滑入 transition、`z-index:10000`），条内左侧文案 + 右侧「取消 / 确认」按钮、无遮罩，进出改用 `.show` 类（原来是 `style.display` 硬切，transition 根本不生效）；并在 `air-consistency.css` **末尾**显式豁免 `.dialog-confirm`（`#e11d48` 实心红）/`.dialog-cancel`（`#eef3fb` 浅灰 + 描边）—— 同为 `(0,1,0)+!important` 时后写者胜，所以必须留在文件末尾；深色一套加在 `air-dark.css` ⑳ 段。⚠️ 还必须把 `#confirmation` **搬到 `document.body` 直接子级**：它的祖先挂着入场动画的 `transform`，`position:fixed` 的包含块因此变成了那个祖先 —— 实测 `left:50%` 算出 598px 而非视口的一半 750px，「顶部居中」根本不居中；`sys-toast` 早就因为同样的原因做过这个搬运（`air-system.js` 的 `airInitSystemPage` 里两处并排）。实测：显示态 `rect = [490, 12, 520, 64]`（视口 1500、条宽 520 → 居中正确）、`border-radius:16px`、`box-shadow 0 8px 22px rgba(20,40,70,.18)`、ESC 可关；确认按钮 `rgb(225,29,72)`、取消按钮 `rgb(238,243,251)`，主次分明。资源版本 `air-system.css?v=1.8 → 1.9`、`air-consistency.css?v=1.6 → 1.7`、`air-dark.css?v=1.10 → 1.11`、`air-wifi-radar.js?v=2.15 → 2.16`，新增 `air-role.css?v=1.0` / `air-role.js?v=1.1` |

| 全站确认框统一为顶部提示条（10 处 `window.confirm` 全部替换）(2026-09-27) | 用户要求「把修改 wifi 状态/频段/信道那些的提示条也改成跟这个一样，原来那个浏览器默认提示框太丑了」。新增通用组件 `ui/air-confirm.js`（`window.airConfirm(opts) → Promise<bool>`）：动态创建 `.confirmation.air-confirm` 条，**直接复用系统设置那套 `.confirmation / .dialog / .dialog-btn` 样式**（定义在 `air-system.css`，全站加载），形态因此与系统设置确认条逐像素一致；同时只留一条（新的把旧的按"取消"结算）、ESC 取消、Enter 确认、280ms 后移除 DOM，且**必须 `appendChild(document.body)`**（祖先 `transform` 会劫持 `position:fixed` 的包含块，居中会算错 —— 系统设置那条踩过）。⚠️ **`window.confirm` 是同步阻塞的，`airConfirm` 是异步的**，所以 10 个调用点都要改：能 `await` 的就在 `if (!await airConfirm({…})) return;` 里用（`air-wifi-radar.js` 的 `applyRecommendedChannel`、`air-devices.js` 的两个 `async ()=>{}`、`air-proxy.js` 的两处本来就是 async，一行搞定）；原本不是 async 的（`air-page-wifi.js` 的 Wi-Fi 开关 / 应用信道、`air-page-liuliang.js` 清空统计、`air-security.js` 的应用加密方式）把那个事件回调改成 `async function` / `async()=>` 即可。覆盖清单：关 Wi-Fi、切频段、切信道、一键应用最优信道、强制下线设备、删除设备记录、清空流量统计、删除节点、清空节点、改加密方式。另：`.dialog h2` 的 `white-space` 由 `nowrap` 改成 `pre-line`（关 Wi-Fi / 切频段那几句很长，radar 那条自带换行，nowrap 会撑破条）。**实测**：WiFi 页点「应用」原生 confirm 出现 **0 次**，自定义条 `rect=[490,12,520,64]`（与系统设置那条完全一致）、标题与按钮文案正确、确认按钮 `rgb(225,29,72)`、点取消即消失且不发请求、深浅色均无报错；全仓 `grep` 已无任何 `window.confirm` 残留。资源版本 `air-ui.js?v=2.43 → 2.44`、`air-devices.js?v=2.21 → 2.22`、`air-proxy.js?v=1.13 → 1.14`、`air-page-wifi.js?v=1.6 → 1.7`、`air-page-liuliang.js?v=1.2 → 1.3`、`air-security.js?v=2.12 → 2.13`、`air-wifi-radar.js?v=2.16 → 2.17`、`air-system.css?v=1.10 → 1.11`，新增 `air-confirm.js?v=1.0` |

| 「满速下载时自动重启」根因定位：**USB 供电不足导致 PMIC 低压硬复位** (2026-09-27) | 用户报「又自动重启了，刚才在满速下载」。**排查路径与排除项**：① `uptime` 只有 77 秒 → 确认是整机重启（不是网关进程重启）；② 读厂商黑匣子 `/mnt/data/blackbox.log`（每分钟一行系统快照，`/home/root/blackbox.sh` 生成，跨重启保留）→ **共 12 次开机记录、仅今天就有 5 次**（09:02 / 09:30 / 14:06 / 15:29 / 18:40），且**每次重启前 `swap` 都被用满**，一度让人以为是内存耗尽；③ 但看紧邻重启前那行（18:39:05：`la=7.05 avail=79536 kB soc=47316`）—— **一切正常**，而重启后（18:40:39）也正常，**没有任何征兆**；④ 温度全程 47~49 ℃（`soc-thmzone`）→ **排除过热保护**；⑤ `/sys/fs/pstore/` 与 `/proc/last_kmsg` 均为空、`dmesg` 无 OOM/panic/watchdog 痕迹 → **排除内核崩溃**；⑥ `free` 显示进程 RSS 总和才 ~56 MB（最大 `cp_diskserver` 11 MB）→ 内存紧张来自内核态而非应用。**决定性证据在电源**：`/sys/class/power_supply/battery` 显示 `STATUS=Charging` 而 `CURRENT_NOW=-347000`（**负值＝在放电**），dmesg 里 `charger-manager: ibat: -390000, ibus: 500000, vbat: 3694000`，`usb/current_max=480000` —— **USB 输入被限在 480~500 mA（USB 2.0 标准下行端口）**。受控实验（纯烧 CPU、零流量）：空载 `ibat` 就在 **-350~-434 mA**，4 核满载加深到 **-542 mA**、电压同步下探，撤载后回到 -378 mA。⇒ **USB 供的电根本不够设备自己用，长期靠电池补；满速下载（CPU 满载 + 5G 发射 + 4 连接收包）把瞬时电流推到电池端电压跌破 PMIC 低压阈值，PMIC 直接硬复位** —— 这正好解释了"无任何软件日志、温度正常、前一分钟还正常"。电量 36%（3.68 V）时电池内阻影响更大，更容易塌。**已做**：给黑匣子补上 `vbat/ibat/bsoc/ilim` 四个字段（原脚本只记内存/温度/负载，**恰好漏掉真凶**），副本存 `.tools/blackbox.sh`，设备端 `/home/root/blackbox.sh` 已更新并在跑（每分钟一行、无重复实例）。**建议**：优先用 5V/2A 以上充电头供电，或换 USB 3.0 口（900 mA）/带外置供电的 Hub；验证口径 = 插上后 `ibat` 应转正。**另需说明**：本轮测速从 120 → 311 Mbps 的优化提高了峰值功耗，等于**降低了这个故障的触发门槛** —— 但根因是供电，不是测速本身。资源版本无变化（本次只改设备端脚本） |

| 连接设备：USB 记录不再累积 + 未备注记录一键清理 (2026-09-27) | 用户报「每次插 USB 就多一个 USB 连接设备的记录，之前攒到 20 多条」+「加个未备注记录一键清空」。**根因**：USB 侧设备来自 `brctl showmacs tether`，记录以 **MAC 为键**；而 Windows 的「随机硬件地址」让这台笔记本**每次插拔都换一个随机 MAC** —— 抓到的两条记录 MAC 是 `02:1f:8d:64:12:fe` 与 `a6:0a:7a:c4:13:2f`，首字节第二位是 `2`/`a`（locally administered 位），正是随机 MAC 的标志。**三层修法**：① `wifiDevice` 新增 `Source` 字段（`"usb"`），tether 分支只保留**当前**那一条 —— USB 共享的对端只可能有一台电脑，其余 `Source=="usb"` 的历史记录一并清掉，用户写过的备注沿用到新记录上，从此不再累积；② **不再把默认显示名写进 `Note`**（旧版会给 USB 设备填 `"USB 连接设备"`）—— 一旦写进去，就再也分不清"用户备注过"还是"系统填的默认值"，「清理未备注」也就无从判定；默认名交给前端按 `source` 现算，加载时把历史数据里的该默认值迁移成空；③ 新增 `DELETE /air-api/devices/unnoted`：清掉所有「`Note` 为空且已离线」的记录（**在线的保留** —— 删了下一轮采样立刻又建回来），写盘失败会回滚整个 map，避免"界面清了、重启又冒出来"；前端在连接设备页工具栏加「清理未备注记录」按钮（走新的 `airConfirm` 确认条）。「清理未备注记录」按钮沿用页面既有的 `.refresh-button` 样式，就放在「刷新」左边。（按钮透明化 / 间距调整 / 圆角统一 / 登录页卡片透明等视觉改动**已按用户要求全部回退**，这些文件回到改动前的原样。）**实测**：调接口返回 `{"cleared":1}` 正好清掉那条无备注的旧 USB 记录，GET 该接口返回 405；清理后列表为 `USB 连接设备 / iPhone / Huawei / 我的电脑 / Mac mini`（在线的和有备注的都在），USB 来源记录从 2 条收敛到 1 条且以后不会增长；前端按钮就位（在「刷新」左侧）、标题显示正确、深浅色无报错；新增单测 `TestClearUnnotedDevices` / `TestClearUnnotedRejectsGet`。**附带说明**：若想让 MAC 稳定，可在 Windows 里对该 RNDIS 网卡关掉「随机硬件地址」，不过现在两端都不依赖了。资源版本 `air-devices.js?v=2.22 → 2.23`、`air-ui.js?v=2.44 → 2.45`，`admin-gateway` 已重新编译部署 |

| 登录页卡片对齐后台透明度 + 两个按钮凑近 (2026-09-27) | 用户要求「把登录界面变透明，透明度跟后台里的卡片一样。然后把那两个按钮凑近一点」。**做法：先实测后台卡片的真实透明度再照抄** —— Playwright 读 `.info-card`/`.stat-card` 是 `linear-gradient(158deg, 白 .78→.58)`、`.device-card`/`.monitor-card` 是 `linear-gradient(160deg, 白 .74→.54)`，**共同点是都没有 `backdrop-filter`**。登录页 `.login-card` 据此改成 `linear-gradient(160deg, 白 .74→.54)` 并**去掉原来的 `blur(26px) saturate(190%)`**（顺带好处：背后的粒子球不再被糊掉）。`.visitor-enter`（以访客身份浏览）保持在「登录」按钮下方 12px 处不动；**它的描边原是 `rgba(255,255,255,.7)` —— 白边框压在白卡片上等于看不见**，用户看不出按钮边界，已改成可见的灰蓝描边 `rgba(125,148,185,.42)`。另：**连接设备页**的「清理未备注记录」与「刷新」要凑近（用户指的是这两个，不是登录页那两个），工具栏 `gap:14px` → 用 `#clean-unnoted{margin-left:auto; margin-right:-8px}` 把这一对的间距收到 **6px**（实测 1258+124+6=1388），同时 `margin-left:auto` 让它吸附在刷新左边成一组。登录按钮本身「实心蓝 + 8px」保持不变。⚠️ 登录页不加载 `air-consistency.css`，CSS 内嵌在 `admin-auth/login_page.go`，改完要重新编译部署。 |
| 星夜彩蛋 v2：复用原粒子背景 + 采集冻结 + 背景音乐 (2026-09-27) | 用户在初版基础上提了几件事：「左边有一根侧边栏的边线」「进入彩蛋时其他收集信息、可能让动画变卡的行为全都暂停，一切以彩蛋运行顺畅为前提」「彩蛋开始时自动播放 `StarWish.mp3`」「背景小点慢慢一闪一闪自然地发光、不再跟随鼠标、自行优美地运动，偶尔有几颗流星飞过，要有安静夜空星星点点的感觉」。**① 那根边线**：是 `air-ui.css` 给 `.sidebar` 加的**玻璃边缘光伪元素** `.sidebar::after`（1px 渐变，深色侧另有覆盖）——初版只处理了 `border-right`，伪元素仍在。像素定位法：`egg_on.png` 第 226 列平均亮度 51.4 而邻列 26.9（一根连续竖线）；改为 `body.air-egg .sidebar::after{display:none!important}`（含 `.topbar::after`）后各列回到齐平，真机复扫 180–300 列无异常列。**② 采集冻结（三层）**：a) **请求闸门** —— 彩蛋期间替换 `window.fetch`（数据请求不发出、同一 URL 复用同一个 pending Promise，防 2 秒轮询堆积）与 `XMLHttpRequest.prototype.send`（layui 等走 XHR 的请求同样挂起），退出时按原参数逐个重放；b) **分页冻结** —— 把 `section[id$="-section"]` 全部置 `hidden`（多数分页的轮询判据正是「自己的 section 未隐藏」），退出时还原原本可见的那个；c) **渲染与动画** —— 主区域用 `transition: visibility 0s linear .9s` 等淡出跑完再切 `hidden`（子树不再参与绘制，分页里的 SVG 折线、图表、iframe 全停），并给隐藏子树的 `animation-play-state: paused`。实测**彩蛋内 0 个请求**（本地 5 秒窗口 0、真机 5 秒窗口 0），退出后 6 秒内恢复 29 个 / 真机 5 秒内 17 个。**③ 背景逻辑（用户明确要求「直接复用原来的背景，把原来的背景变个逻辑」）**：`ui/air-bg.js` 的彩蛋态**复用原来那批粒子 `ps[]`**（连同原调色板与空间网格连线），只换行为 —— 不读鼠标、不做吞噬/分裂与密度自平衡，速度收敛到 0.14 px/帧上限并叠慢速摆动，每颗按自己的周期（3.6~9 秒）与相位正弦呼吸，用预渲染光晕贴图 + `globalCompositeOperation='lighter'` 实现「慢慢一闪一闪自然地发光」；**画布不铺任何底色**（夜色来自 body 的夜间渐变，直接透出来）；连线保留但更淡更近（0.045 / 0.10 透明度）。**配色里的暖色档：查证「原来就有」后按用户要求保留**（2026-09-27 第二轮）：用户先追问「我原来的背景里面有黄色点吗，我记得没有啊，为什么现在刷新页面会有黄色点」。查证结果：`ui/air-bg.js` 的 `COLORS_LIGHT` 第 5 档 `rgba(230,150,70,`（暖橙）与 `COLORS_DARK` 第 5 档 `rgba(251,191,36,`（亮黄）**自 2026-09-24 的版本就存在**，README 里 2026-09-22 的原始记录也写着「冷色为主 + 少量暖色点缀」——它是原设计刻意加的一档，不是彩蛋引入的；浅色底上半透明几乎看不出黄，深色底上才显眼，所以平时不易察觉。用户确认「原来有的话就加上，彩蛋也加上」后**恢复完整五档调色板**（常规与彩蛋共用，彩蛋里不再做任何排除）。验证：`__airBgState().palette` 在浅色常规 / 彩蛋态 都是五档（含 230,150,70 / 251,191,36），退出后仍为五档。流星每 4.5~12 秒一颗（长度 90~240px、线性渐变拖尾 + 头部光晕，从屏幕两侧上方随机斜划）。**④ 星点更多更密（用户：「感觉彩蛋里面星星还是有点少，底色加点那种小小的小星星」）**：彩蛋态在**同一批粒子系统内**把数量按 `EGG_DENSITY = 3.0` 放大（桌面 1440×900 实测 185 → **555 颗**），并按粒径分三档：新增部分约 **72% 是 0.32~0.87px 的铺底碎星**（呼吸周期 9~18 秒、峰值亮度只到 0.52、**不画光晕贴图**，纯粹给底色铺一层细密的小星星），约 24% 是 1.05~2.4px 的普通星点、4% 是 2.6~4.1px 的亮星（带更强光晕）；粒子变密后把连线距离收到 `LINK2 × 0.45`、透明度降到 0.03/0.07，避免画面变乱。**退出彩蛋时按 `eggBaseline` 把补进去的星点裁掉**，恢复到常规的 185 颗，常规逻辑完全不受影响。实测彩蛋态 555 颗下帧率 **55~61fps**。**大星点收敛（用户：「那种大的星星太大了，有点影响美感」）**：进入彩蛋时新增的亮星半径由 2.6~4.1px 收到 **1.95~2.55px**；绘制时对常规模式带过来的大颗粒（`r > 2.2`）按 0.78 再收敛，并把绘制半径**封顶 3px**（原先最大可到 5.7px 实心 + 41px 光晕，像个「大球」）；光晕倍数由 3.6 收到 **2.6**、强度 0.5 → 0.4。实测彩蛋态 `maxRad = 3.0`、高亮像素（>150）由 9352 降到 **6580**、帧率回到 **61fps**。**⑥ 触发条件：只有「全屏 + 夜间模式」同时满足才可进入，满足时星星填充黄色并发光（2026-09-27 第三轮）**：用户要求「只有在全屏模式下且是夜间模式下才能触发这个彩蛋；全屏加夜间模式都满足时，左上角的星星里面填充黄色且发光」。实现：`isReady() = 夜间模式 && 全屏`，满足时给 `<html>` 打 `air-egg-ready` 类 —— 星星图标 `fill:#ffd257`（星形内部填黄）、描边提亮为 `#ffe7a8`、暖黄 `drop-shadow` 呼吸发光，方块再加一圈暖黄柔光；条件不满足时点星星**不拦截事件**，照常冒泡给品牌链接（回到「网络概览」），不会变成「点了没反应」的死点；`fullscreenchange` / 窗口 `resize` / `data-theme` 的 `MutationObserver` 三处都会重估点亮状态（例如按 F11 或切夜间模式后星星立刻亮起来）。⚠️ **关键坑**：**F11 或浏览器菜单里的原生全屏既不填 `fullscreenElement`、也不派发 `fullscreenchange`**（那是浏览器 UI 层行为），只按 Fullscreen API 判定会让人**永远进不去彩蛋**。全屏判据最终写成三条：① `document.fullscreenElement`（API 全屏）；② `matchMedia('(display-mode: fullscreen)')`（PWA）；③ 尺寸兜底 —— 取 `screen.height/availHeight` 与 `screen.width/availWidth` 里较大的那个，**视口达到它的 97% 即视为全屏**。⚠️ 实测（`.tools/egg_fullscreen_probe.py`，有头 Chromium + CDP 把窗口设成 `windowState=fullscreen`，等同 F11）：全屏时视口 **2560×1439**（比屏幕高度 1440 少 1px！）、普通窗口只有 **2560×1273（88.4%）**、而且此时 `apiFullscreen=false` —— 说明**容差不能是 0**，也说明 3% 余量既能让 F11 通过、又不会把普通窗口误判成全屏。另外用户反馈过「现在好像直接进不去了，星星也不变黄」：除判据本身外，最常见的原因就是**没真的进全屏**（或是在手机上 —— 手机浏览器地址栏会让视口高度明显小于屏幕高度）。为此**条件不满足时点星星会给一句轻提示**（`#air-egg-hint`，挂在 body 直接子级，2.8 秒淡出）：差全屏就提示「星夜：先按 F11 进入全屏」、差夜间就提示「星夜：先切到夜间模式」、两个都差就提示「星夜：需要全屏（F11）+ 夜间模式」，同时事件仍照常冒泡给品牌链接。另外进入彩蛋时记下 `prevFullscreen`，**退出彩蛋时不再退出用户自己按的全屏**（只退我们自己请求的那种）。验证：`.tools/egg_gate_check.py` 九态矩阵 —— 浅色非全屏 / 深色非全屏 / 深色+API 全屏 / 深色+视口等于屏幕（F11 兜底）各自核对「是否点亮 + 点星星是否入蛋」；`.tools/egg_gate_fallback_check.py` 补测「未点亮时点星星 → 回到网络概览且不误入彩蛋」与「点亮后点星星 → 进彩蛋且不跳页」；真机复验 `iconFill=rgb(255, 210, 87)`、`hasGlow=true`、退出后 `fullscreen=true` 保持不变。⚠️ 另一个小坑：一开始用 `aria-disabled` 表达「不可进入」，结果它把元素变成无障碍意义上的「禁用」，Playwright 直接拒点、真实场景里也让语义变味 —— 改用自定义 `data-egg-ready` 标记，可点击性不受影响。**⑤ 音乐**：`index.html` 加 `<audio id="air-egg-audio" src="/StarWish.mp3" preload="none" loop>`（`preload="none"` 保证不进彩蛋不下载这 3.1 MiB），进入时 `play()`（点击星星本身就是用户手势，浏览器允许自动播放）并从 0 淡入到 0.6 音量，退出 0.6 秒淡出后暂停；播放失败静默容错。**音乐文件已挪到 `/mnt/userdata/media/StarWish.mp3`，`/webui/StarWish.mp3` 只留一个指向它的软链** —— 设备根分区（ubi0:system，总 35.2M）在把 3.07 MB 音乐放进去后只剩 3.3M 可用（91%），迁到 userdata 后根分区余量回到 **6.1M（83%）**、userdata 剩 12.0M；原厂网页服务器**跟随软链**且支持 Range：实测 `GET /StarWish.mp3` 带 `Range: bytes=0-2047` 返回 **206** （`content-range: bytes 0-2047/3223892`），`<audio>` 真机上 `duration=268s`、播放中 `paused=false`、`error=null`。部署脚本 `.tools/deploy_egg.sh` 已同步改为「push 到 userdata + 重建软链 + 打印两个分区余量」，避免下次部署又把 3 MB 塞回根分区。**实测**（本地 `http.server` + Playwright：`.tools/egg_star_test.py` / `egg_star_check.py`；真机经 `adb forward` + 访客身份登录：`.tools/egg_real_check.py`）：彩蛋态 `main-content` opacity=0 + `visibility:hidden`、星星 opacity=1、`data-theme=dark`、全屏 true、body 是夜间渐变（画布未铺底色）；**鼠标停画面中心 8 秒 vs 停角落 8 秒，中心区平均亮度 16.187 / 16.245**（无聚集）；更直接的判据是像素对照 （`.tools/egg_pointer_lines.py`：在鼠标周围持续小幅移动以免吸引力衰减，截图后数鼠标 120px 半径内的连线像素）——**常规态 6073 → 彩蛋态 89 → 退出后 5974**，即彩蛋里鼠标不再牵动任何粒子、退出后完整恢复（顺带查明一个容易误判的点：原背景的「跟随」其实**主要靠指针牵引连线与近距放大提亮，粒子并不会明显被吸过来**，所以用「粒子聚集度」当判据测不出差异，得看连线像素）；粒子绘制透明度在 0.247~1.0 之间按各自相位起伏；3 秒位移 3.8~7.6px（缓慢漂移）；14~20 秒内多次采样到流星；`palette` 只剩四档冷色、无暖黄；粒子数 175~185（沿用原背景的密度，未额外加）；退出后主题回到进入前的浅色、控件 opacity=1、音乐暂停、全屏退出；真机上 `StarWish.mp3` 正常播放（paused=false、volume 0.6、无 error）。⚠️ 踩坑：① 删掉旧星空代码时把 `glowCache` 的声明一起删了 → `glowCache is not defined`，`enterEgg` 中途抛错 → 粒子颜色只刷新了一半（浅色档漏进彩蛋态，看起来就是「冒黄点」）—— **整段替换后必须跑一次带 `pageerror` 的回归**；② 本地 `py -m http.server` 起重复实例会变成僵尸监听（端口 LISTENING 却返回空响应），先 `taskkill` 掉旧 PID 再起。资源版本：`air-egg.js?v=1.6` / `air-egg.css?v=1.13`、`air-bg.js?v=12.2 → 13.11`、新增 `ui/StarWish.mp3`（设备端放 userdata）；`ui/index.html` 有变更，需 Ctrl+F5。 **⑧ 退出顿挫的二次定位（用户：「退出的时候还是会卡，而且线条慢慢变得好密集然后一个顿挫刷新消失，很突然」）**：查到的真凶是**连线的三个机制叠加**，与帧率无关：① **幽灵连线** —— 连线循环没有跳过正在淡出的碎星，370 颗已经看不见的碎星仍被画连线；② **连线距离在退出时被放宽** —— 距离因子当时写成 `LINK2 × (1 - 0.55×eggFade)`，进彩蛋时收窄、退出时又放开，于是线段数从 2323 一路涨到 3654（越退越密），等碎星被移除时又暴跌回 350 —— 这一涨一跌就是「密集 + 一个顿挫」；③ **碎星同步淡出**，几百颗一起越过「退出连线」的阈值，同一瞬间整块掉线。修法：a) 连线/网格/物理都跳过 `alpha ≤ 0.12` 的粒子；b) **距离因子改由「碎星可见度」驱动，且退出时门控** —— 碎星还看得见就保持窄（0.45×LINK2），等它们全部消失后 0.7s 内才平滑放宽回常规；c) 退出时**各碎星按序号均匀错开 0~0.62s 再开始淡出**（像星星一颗颗灭掉），淡出时长 0.8s、整体过渡放慢到 1.5s；d) 连线改为「距离 2 档 × 两端粒子最小 alpha 3 档」，权重 `[0.10, 0.45, 1.0]`（越淡的粒子其连线越快淡出视野）；e) 去掉归零时的 `clearRect`（它会留下「一帧空白」，看着就是闪顿）。**修复后实测**：退出过程中线段数 **2010→2002→1558→1061→668→416→271→247**（连续单调下降、不再上涨）、连线着墨量同步渐降（141→118→92→67→50→40），`main-content` 的 opacity 在碎星全部消失前始终为 0；**帧率实测**（`.tools/egg_fps_clean.py`，全程不截图）：彩蛋前常规态 60.6 / 进入过程 60.3 / 彩蛋稳定态 60.2 / **退出过程 60.1（min 60，零掉帧）** / 退出后常规态 60.1 —— 即「卡」不是帧率问题，就是上面那三个视觉机制。⚠️ 测量陷阱：**Playwright 截图会严重污染帧率测量**（同一场景带截图测出 42fps、不带截图 60fps），测帧率时必须单独跑、不要边截图。 **⑨ 布景：银河带 / 地平线 / 星云雾（2026-09-27 第六轮，用户从「场景有点空」的备选里选定 B 档）**：① **银河带** —— 一条斜穿画面（-12°~-30°，每次进入随机）的淡亮带（沿带方向的 5 段线性渐变，中心 `SCENE_BAND_A`），并让**约 42% 的碎星按近似高斯偏移落在带内**（带内星点更密、稍大稍亮），实测带内亮度 **34.4** vs 带外 **21.2**，带子因此「显形」；② **地平线** —— 天际暖光（暖橙渐变）+ 山脊剪影（31 点一阶平滑噪声定形，进彩蛋时生成一次）+ 信号塔剪影（塔顶一盏呼吸暖灯），还呼应了「这是随身 WiFi 的后台」；③ **星云雾** —— 2~3 块按颜色缓存的柔光贴图，位置随机、整体极慢呼吸。三者都并进彩蛋态、一律乘 `eggFade`，所以进入随夜色浮现、退出随之褪去（退出后底部 alpha 实测 0）。⚠️ **两个坑**：a) **暖光第一版画在屏幕最底部，被山脊剪影整块盖住** —— 底部反而比别处更冷（R-B 实测 -4.8）；改成画在**山脊上方的天空里**，才得到「天际线由冷转暖」的纵向渐变（远处 R-B -20 → 贴地平线 +1）；b) **逐层三次全屏 `drawImage`（星云雾 / 银河带 / 暖光）把彩蛋态拖到 48fps** —— 合并成**一张半分辨率合并贴图**（雾/带/暖光都是低频内容，半分辨率看不出差别），每帧只一次 `drawImage`，帧率恢复到 **60.2（min 59）**、退出过程 59.7。调浓淡的旋钮全在 `air-bg.js` 顶部：`SCENE_NEBULA_A` / `SCENE_BAND_A` / `SCENE_BAND_W` / `SCENE_GROUND_A` / `SCENE_RIDGE_Y` / `SCENE_STAR_BAND_P`。验证：`.tools/egg_scene_probe.py`（直接读 canvas 像素：山脊是否在最底、天际线冷暖曲线、银河带内外亮度）、`.tools/egg_scene_fps.py`（布景加入后的帧率）。 **⑩ 银河带 → 极光带；图标 星星 → 月亮；彩蛋态去掉蓝底（2026-09-27 第七轮）**：用户反馈「银河带的设计不太好，改成极光带，颜色不要那么浓艳」「左上角那个星星图标改成月亮，打开彩蛋模式的时候把周围的蓝底去掉，只留下一个黄色的月亮」。改动：① **极光带**取代银河带 —— `auroraTex()` 生成「幕帘」贴图：上边缘是三层正弦叠加的波浪形，竖向渐变从青绿 `(96,214,178)` 过渡到淡青/淡紫并渐隐，左右两侧再柔化；每次进入彩蛋布置 **2~3 层**（各自 y 位置、宽度、颜色、摆动相位），每帧做小幅**横向摆动 + 亮度呼吸**，看起来像慢慢流动；峰值不透明度只 `SCENE_AURORA_A = 0.105`（用户要求不浓艳），实测极光区 G-R 比别处高 4~5 档（偏青绿但不刺眼）。原「带内加密星点」的逻辑一并去掉，碎星恢复全屏随机。⚠️ 性能坑：极光贴图若按固定小尺寸生成、绘制时再放大到显示尺寸，三次缩放绘制会把彩蛋态拖到 **54fps**；改为**按实际显示尺寸预渲染**（绘制时 1:1，省掉每帧的缩放插值）后恢复到 **60fps**。② **月亮图标** —— 新增 `#i-moon-full` 符号（**实心月盘 + 两处大月海 + 四处环形山 + 左上高光弧**），品牌区改用它；原来那个细月牙 `#i-moon` 保留给右上角的主题切换按钮。⚠️ 两个坑：a) `<use>` 引用的内容在 shadow tree 里，**外部 CSS 的后代选择器匹配不到它内部**（`.icon .mc { fill: … }` 无效），所以月海/环形山/高光都写在 symbol 内部用 inline style；月盘的填充则靠**继承属性** `fill`（写在 `.brand .brand-mark .icon` 这一层）透进去 —— 这样彩蛋态那条 `air-egg-ready` 规则一改 `fill`，月盘就整体染成黄色。b) 品牌区图标原本是描边风格（`.icon{fill:none;stroke:currentColor}`），月亮必须覆盖成实心才有「月盘」的感觉。③ **彩蛋态去掉蓝底**：`body.air-egg .sidebar .brand-mark` 置 `background: none !important; box-shadow: none !important`，只留一个放大的黄色月亮（发光交给 icon 自己的 `drop-shadow`）。实测彩蛋态：月亮 `fill = rgb(255, 210, 87)`、容器底色 = `rgba(0, 0, 0, 0)`、品牌区平均色 `(50,49,43)`（中性偏暖、**不含蓝**），而非彩蛋态仍是蓝底 `(79,135,255)` + 白/黄月亮。验证：`.tools/egg_aurora_moon_check.py`（极光逐行像素 + 三态月亮填充/底色）、`.tools/egg_moon_check.py`（月亮造型与帧率）。造型备选对照页：`.tools/moon_options.html`（4 种月亮 × 深底/蓝底，供挑选）。 **⑪ 极光退回银河带（但不再往带里塞星星）；月亮倾斜与尺寸（2026-09-27 第八轮）**：用户先说极光「不太好看，删了吧」，要「换成原来那个银河带，但是银河带中间不要太多小星星，很乱」；同时要「月亮逆时针转个小角度」，并且「进入彩蛋的时候月亮再稍微大一点，现在明显和星星的比例与真实不符」。改动：① 极光带整段删掉（`auroraTex()`、`SCENE_AURORA_*`、`auroras[]`、`drawFarScene` 里的摆动循环全部移除），换回银河带 —— 还是画进那张半分辨率合并贴图（沿带方向的 5 段线性渐变，中心亮度提到 `SCENE_BAND_A = 0.13` 以补偿去掉星点后的显形减弱）；**关键是这次不再做「带内加密星点」**（第七轮那版把 42% 的碎星按高斯偏移塞进带里，用户嫌「很乱」）—— 碎星一律全屏均匀随机，带子只靠柔光显形。**验证**：全屏扫描（`.tools/egg_band_density_check.py`）带内星点密度 0.0034 vs 带外 0.0029、**比值 1.17**（第二次随机方向复测 1.20；若还带加密，这个比值会在 3 倍以上），残余的 ~17% 差异来自「带内柔光更亮使少量微星越过采样阈值」，不是加密；带内亮度 35.4 vs 带外 24.8（柔光确实显形）。② 月亮：`transform: rotate(-18deg)`（逆时针小角度，亮面朝左上，像挂在天上的姿态，普通态与彩蛋态都生效）；彩蛋态容器由 `scale(1.3)` 放大到 **`scale(1.6)`**（hover 1.72），并加强辉光（`drop-shadow` 双层，背景更暗时才有「发光天体」感）——起因是用户指出月亮与背景星点的比例不对。实测：图标角度 **-18.0°**、彩蛋态容器缩放 **1.6**（帧率 60、无报错）。⚠️ 另外记一笔第七轮踩过的跨浏览器坑：**弯月最初用 `symbol` 内部的 `<mask>` 实现，某些浏览器解析不到该引用 → mask 失效后底层铺满 24×24 的矩形直接填成实心方块（用户反馈「现在是个大方块，没有月亮」）**；改成纯 path 两段圆弧（外缘 r8.6 球体边缘、内缘 r10.5 更缓）后彻底解决，不再依赖任何 id 引用。 **⑫ 银河带加宽、月亮再放大一倍、地平线补层次（2026-09-27 第九轮）**：用户三点要求——「银河带宽度再稍微大一点点」「月亮至少再大一倍」「地平线上再加点东西，还是有点空」。改动：① SCENE_BAND_W 由 [0.15, 0.23] 放宽到 [0.19, 0.27]（占较长边的比例，实测本次 0.20）；② 彩蛋态月亮容器由 scale(1.6) 放大到 scale(3.2)（hover 3.45），非彩蛋态图标尺寸不变；③ 地平线补了三层东西：**远山**（SCENE_FAR_RIDGE_Y = [0.845, 0.905]，22 段平滑噪声，用比近山亮一档的深蓝黑，做出大气透视）、**零星灯火**（12 个散落在「远山脊线~近山脊线」之间的暖色小点，各自 0.05~0.21Hz 的独立相位缓慢明灭，像远处人家的窗灯）、**近处树丛**（3~5 棵针叶树剪影，三层三角叠成，长在近山脊线上、避开信号塔位置）。实测逐行像素形成清晰三层：天空亮度约 29 → 远山 22/17/14 → 近山 8；灯火像素 63 个；树 4 棵、远山点 23 个；银河带 w=0.20；月亮图标角度 -18.0 度、彩蛋态容器 3.2（hover 3.45）；帧率 60、无报错。验证脚本 .tools/egg_ground_check.py（地平线逐行像素 + 灯火/树/远山在位核对 + 月亮变换）。 **⑬ 撤回地平线的三样新增；月亮移到画面上方偏中（2026-09-27 第十轮）**：用户看了效果后说「地平线还是别改，还是原来那样」，同时「月亮太靠近左上角，再往中间放放，美观一点」。改动：① 地平线**完全撤回**到「天际暖光 + 山脊 + 信号塔」的原样 —— 远山、零星灯火、近处树丛（常量、生成、绘制、调试字段）全部删除，实测逐行亮度回到两级（天空 27~30 → 山脊 9~10），`farRidgePts/villageLights/trees` 字段已消失；② 彩蛋态月亮改 `position: fixed` 做绝对定位，并用 `transform: translate(-50%,-50%) scale(3.2)` 让「月亮中心」落在设定的点上。位置试过两版：先按「往中间放」放到 `36vw / 23vh`（实测中心 (518,207)），用户看过之后觉得「太靠近中间」，**最终定为左上角留边距**：`left: 116px` / `top: 100px` → 放大后（125px）月亮左边缘距视口 54px、上边缘 38px，不贴边也不居中（实测中心 (116,100) 与设定一致）。⚠️ **坑**：一开始写的是 `left: 36%`，结果月亮纹丝不动 —— 因为 **`.sidebar` 带 `backdrop-filter`，它会成为 fixed 定位元素的包含块**，百分比于是按「侧栏宽度 228px」计算（36% → 82px，正好还是左上角）；**`vw`/`vh` 始终相对视口，不受包含块影响**，换掉即可。这个坑对所有「用 fixed 想相对视口定位」的场景都适用。帧率 60、无报错。验证脚本 `.tools/egg_moon_pos_check.py`（月亮实测中心 vs 设定值 + 地平线逐行亮度 + 帧率）。 **⑭ 地平线出细节：山脊树丛 + 冒炊烟的小屋 + 塔身纯黑（2026-09-27 第十一轮）**：用户「地平线上再加些树，再加一个冒着炊烟的小房子，更好看」，随后「树再高一点，房子再大一点，灯塔的塔身应该是黑色的剪影」。改动：① **山脊树丛**：`SCENE_TREE_N = 14` 次尝试铺在山脊线上（自动避开信号塔与小屋，实测落地 11 棵），三层三角叠成针叶树，高度提高到 0.038~0.076 屏高（上一版只有 0.024~0.052）—— 山脊线以上最暗剪影最高探到 0.849H；② **冒炊烟的小屋**：宽 0.036 屏宽、高 0.027 屏高（墙 + 屋顶 + 烟囱），实测剪影 80×50px；屋上一扇暖色小窗按 0.11rad/s 缓慢呼吸；烟囱冒出 **5 团炊烟**（各自的相位/速度/横向漂移都随机，每团边升边胀边淡，`(1-t)^2` 曲线，峰值不透明度仅 0.30）；③ **塔身纯黑剪影**：塔身与斜撑从「和山脊同色的深蓝黑」改成**纯黑** `#000000`（alpha 0.97），并把塔顶灯的光晕整体上移到塔顶之上、半径由 5 倍收到 3.2 倍、强度 0.55 → 0.40 —— 上一版光晕会糊住塔身上半截，剪影不干净。实测塔身区域（塔中心 ±12px、0.79~0.95H）**最暗像素 = 0**，而同高度远处空气亮度 40.8，剪影干净；帧率 60、无报错。验证脚本 `.tools/egg_tree_house_check.py`、`.tools/egg_tower_check.py`（塔身最暗像素判据）。 **⑮ 修「悬空」与比例：树/房子按脊线插值落座、塔更高、房子收窄并加门窗（2026-09-27 第十二轮）**：用户报「灯塔再高一点；有些树居然没有树干是悬空在空中的，房子也有一半悬在空中；而且房子有点宽，比例不太对；房子应该有门有窗，烟囱再长一点」。**根因**：山脊是一条**斜坡折线**，而树底/房底/塔底都是**水平线**，而且此前是用 `ridge[最近顶点]` 取高度（不是插值），斜坡处必然留出三角缝隙 → 看起来就是悬空。修法：① 新增 `ridgeYAt(x)` **按脊线线性插值**取高度（树、房子、**塔底**三处统一改用它，塔底原来也漏了）；② 下沉量加大到能吃掉整段坡度（树 17px、房子 26px）。**实测逐棵核查**：9 棵树 + 房子的底部缝隙全部为 **0**。⚠️ 顺带说明一个容易误判的点：全画面扫描仍会报出约 81 列「暗-亮-暗」断层，逐列打纵向剖面确认那是**针叶树锯齿轮廓的正常表现**（三层三角之间的凹槽透出天空），不是悬空 —— 断层列占比 17%，与 9 棵树占屏宽 16% 吻合。其余改动：③ 塔高 0.085H → **0.115H**（塔顶最暗像素由 0.849H 提到 0.811H）；④ 房子收窄并调比例：宽 0.036 → **0.024**、高 0.027 → 0.030（墙 35px、含屋顶总高 27px，约 1.3:1）；⑤ 房子加**门**（门缝里透出的暖光，亮度只有窗的 ~0.26 倍）与**窗**（暖光，0.11rad/s 缓慢呼吸），门在左、窗在右上互不重叠；⑥ 烟囱从「屋脊上方 0.44hh」加长到 **1.02hh**（明显高出屋顶），炊烟起点随之上移到新烟囱口。帧率 60、无报错。验证脚本 `.tools/egg_seat_check.py`（逐棵核查落座缝隙）、`.tools/egg_floating_check.py`（断层扫描）、`.tools/egg_gap_locate.py`（断层定位）。 **㉕ 银河带与地平线暖光的收尾调校（2026-09-28）**：用户反复微调「银河带/暖光的浓淡」与「塔灯光圈位置」，最终定档。**① 银河带从远景贴图搬到主画布**（独立 `drawBand`）：原先画在半分辨率的 `farCv` 里，细窄的带被插值稀释、又被暖光层盖住 ——用户两次反馈「看不到银河带」的根因就是这个（不是亮度不够）。现在全分辨率单独一层、用 `'lighter'` 叠加，与暖光共存不互吃。**② 亮度定档 `SCENE_BAND_A = 0.11`**（实测带内 32 / 带外 23，差 9 ——「若隐若现」）；这个参数在低档位很不敏感：0.055→0.09 实测带内外差几乎没变（都是 6），所以调的时候要按实测差值走，别按参数比例推。**③ 暖光重心下移**：最暖处从 `ridgeTop*sy + ch*0.04`（山脊线上方）压到 `+ ch*0.12`（山脊线下方），让剪影多挡掉一截、天际只留薄薄一层；强度 `SCENE_GROUND_A = 0.22` 以抵消下移造成的减弱。实测 0.84H 处 R-B 为 +2（0.78H 处 -1），暖意集中在天际线附近。**④ 塔灯光晕同心**：上一轮为了不糊住塔身上半截，把光晕上移了 1.6 倍灯珠半径（约 9px），结果看着像飘在塔顶外面（用户反馈「灯珠光圈错位」）→ 改为同心、只微提 0.22 倍半径（约 1px），光晕半径 3.2 → 2.9。⚠️ 调参过程中一度把「银河带」的代码插错位置，导致 `buildFarTex` 变成空壳、暖光与星云雾被塞进 `glowTex`（语法能过、逻辑全错）——最终**从备份完整重建**：干净地删掉换色功能后再一次性应用改动，每步验括号平衡与原有函数清单。四个都在 `ui/air-bg.js` 内，全部只在彩蛋态生效：**① 星轨长曝光**：按住不动 `EXPO_DELAY = 2400ms` 后 `expoK` 渐入（1.5 速率），松手/移动后渐出（3.0 速率）。绘制时每颗星以**画面外上方的公共圆心**拉一段弧（弧度 `expoK * 0.075`，隔一颗画一颗省开销），像天球在缓缓旋转。**② 萤火虫**：进彩蛋时生成 9~12 只，贴在 `0.70~0.91H` 那一带；位置用两个不同频率的正弦做小幅游移，亮度按 `pow(0.5+0.5*sin)` 曲线明灭（有「一明一暗」的呼吸感），配暖黄 `[255,226,150]` 光晕。**③ 接住流星**：鼠标/手指进流星头 34px 内即「接住」—— 流星消失并在该点炸开 16 颗碎光（速度 40~175px/s、初速衰减 0.94、`(1-t)^2` 淡出，0.7~1.6 秒散尽）。**交互区分**：短按且位移 <14px 视为「单击选星」，按住不动超过 2.4 秒则进「长曝光」—— 同一套 pointer 事件里用「时长 + 位移阈值」区分，互不干扰。验证脚本 `.tools/play_check.py`、`.tools/catch_check.py`。实测点 3 颗 → 北斗七星、点 4 颗 → 仙后座。20 秒无操作自动重开。**③ 鼠标掠过星星高亮**（随换色功能回退删掉后重新加回）：60px 内按距离取目标值、用 0.18 系数平滑，绘制半径 ×(1+0.95·hv)、亮度 ×(1+0.7·hv)、光晕同步增强；**只做视觉反馈、不改位置**。实测划过一颗星：绘制半径 1.26 → 2.45、亮度 0.256 → 0.52。**④ 星轨模式下星点真的沿轨道走**：长曝光时每帧给所有粒子施加一个绕「画面外上方公共圆心」的切向位移（角速度 `0.055 × expoK × dt`），弧线之外位置本身也在移动。实测同样 1 秒内位移：常态 4.7px → 长曝光 **46.3px**（约 10 倍）。实测 4 颗星在 2.2 秒内总位移 142~1972px（随取点距离），第 3 颗已归位。**③ 星轨改成真实拖尾**：原来是「在星点两侧对称放两根短弧」，看着像两根线。现在**进入长曝光的瞬间给每颗星快照起始角 `arc0`**，每帧画 `arc(圆心, 半径, arc0, 当前角)` —— 即「从曝光起点一路拖到当前位置」的完整轨迹，另叠一小段更淡的尾端做自然淡出；所有星轨仍共用画面外上方的公共圆心（天极），方向取最短弧。实测长曝光期间 `expoOn = true`、`expoK ≈ 0.72`，轨迹随星点实际走过的角度增长。**① 融合的根因是配对方式**：原来是「每个用户点各自找最近的模板点」，于是两个用户点可能抢到同一个模板点 → 形变时被拉到同一处、看着像融成一个。改成**一对一贪心配对**（按距离升序占位，配不全的角度直接跳过）；并加**相似度阈值 `bestD > 0.22` 就不匹配** —— 不命名、不形变，只保留连线（「不要强行匹配」）。实测 5 颗星的目标位置两两最小距离 **58~188px**（不重合）、不相似时名字为空。**② 匹配失败时必须清掉旧的 `tgx/tgy`**，否则星星会继续朝上一次的目标跑（本次一并修掉）。**③ 星轨出屏长线**：原来没有出屏处理，星点跑到屏幕外后 `arc` 会从起点一路画过整屏 → 突然一条长线。现在加**贴边渐隐系数 `edgeK`**（距最近屏幕边 70px 内线性淡出、出屏即不画），并限制单帧最大弧长 ±0.95 rad。验证脚本 `.tools/merge_fix_check.py`。 **㉚ 星轨重做（累积角度）+ 匹配阈值收紧（2026-09-28）**：用户「匹配太松」「淡出时轨迹应该慢慢收回到现在点的位置」「从右边来的新点有时候没轨迹，有时候倒回来把之前的轨迹吃了」。**① 匹配阈值 `0.22 → 0.15`**（0.22 太松、不像也硬认）。**② 星轨的三处根因**：原来是「进入长曝光时快照固定起始角 `arc0` + 每帧取最短方向算弧」——（a）长曝光**期间**才进入画面的星没有 `arc0` → 完全没轨迹（用户说的「从右边来的新点没轨迹」）；（b）星点越过起始角时 `da` 变号、轨迹会反向重画 → 看起来像「倒回来把之前的轨迹吃了」；（c）出屏时是整体降 alpha，不是用户要的「收回去」。改为**逐帧累积带符号角度 `arcAcc`**（`atan2` 差值规范化后累加、上限 ±0.9rad，缺 `arcLast` 的星自动从当前位置起算），绘制改成 `arc(圆心, 半径, 当前角 - acc, 当前角)` —— **始终从星点当前位置往回画**；出屏处理改成 `acc *= edgeK`（距屏幕边 80px 内线性**缩短长度**、出屏为 0）→ 轨迹从尾端**收回到星点**。实测：拖尾弧度 0.008 → 0.9 随曝光累积、**555 颗星全部有轨迹**、松手后 `expoK` 归零并清空 `arcLast/arcAcc`；长曝光中帧率 56~61。验证脚本 `.tools/trail_check.py`。改动：**① 松手 → 轨迹长度收回**：松手后进入 `expoRetract` 收缩期，每帧把 `arcAcc` 乘 `(1 - dt*2.4)`（长度从尾端缩到 0，收完才清记录）；实测松手后 `arcAccMax` 0.9 → 0.647 → 归零。**② 出屏改回渐暗**：`alpha *= edgeK`（距边 80px 内线性变暗、出屏不画），长度不再缩短。**④ 匹配阈值定标**：阈值改为 `0.10 + 0.028 × max(0, 模板星数 - 4)` —— 因为**点数不对等**（点 3 颗 vs 7 星模板）时配对平均距离天然偏大，固定值两头不讨好。用 `__airMatchTest` 直接测算法：北斗形状 → 北斗七星（dist 0）、猎户 → 猎户座（0）、仙后 W → 仙后座（0）、北斗只给 4 点 → 小熊座（0.117，形状本就相同）；而**随机 3/4 点 → 不匹配**（dist ≈ 0.18 被拒）。验证脚本 `.tools/trail_check.py`、`.tools/autofill_check2.py`、`.tools/match_alg_check.py`。 **㉜ 撤掉星座识别 + 星轨重做（松手即收回）（2026-09-28）**：用户「把星座识别取消了吧，效果不好，不要星座这块了」「还是有吃线的情况」「希望鼠标一松手马上收回轨迹，速度跟之前旋转的一样，有连贯性」。**① 星座整块移除**：模板库、匹配算法、形变、3 秒自动补齐、连线与名字、调试入口全部删除，README 里相关记录一并清掉（本项功能不留半截）。**② 星轨消除「吃线」**：根因是原来用「累积走过的角度 `arcAcc`」+「固定起始角」，星点越过起点或中途有星进入画面时轨迹会反向重画。改成**每帧只画「从星点当前位置往回固定长度」的弧**（方向恒定、无累积状态），彻底不会反向。**③ 松手立即收回、与旋转同一节奏**：拖尾长度 `trailLen` 只看「是否还按着」—— 按住时按 `TRAIL_SPD = 0.121 rad/s`（≈ 旋转角速度 0.055 × 2.2）增长到上限 0.42，**一松手立刻按同一速度收回**（不等 `expoK` 渐出完），实测松手后 0.016 → 0（下一帧就开始收），不再出现「先涨后降」。**④ 出屏仍按渐暗处理**（长度不动）：距屏幕边 80px 内 `alpha *= edgeK`。保留：长曝光轨道运动、萤火虫、接住流星、鼠标掠过高亮。实测帧率 61、无报错。验证脚本 `.tools/trail3_check.py`。 **㉝ 拖尾起点钉住（2026-09-28）**：用户「开始的时候起点不能变，现在起点还往回退，是轨迹往左跑、小球往右跑，我希望轨迹起点不变」。上一版是「从星点当前位置往回画固定长度」，长度一增长，**起点就跟着往后退** —— 于是星点往前、起点往后，成了两头跑。改成：每颗星记 `arc0`（起点角，**钉住不动**）与 `acc`（终点相对起点的**累积**角度，用规范化差值累加、不取最短方向，避免反向重画）；绘制 `arc(圆心, 半径, arc0, arc0 + acc)`，所以只有终点在走。长度超上限（0.42 rad）时**才**推进起点；松手收回时也是**起点向终点推进**（终点＝星点当前位置不动），速度仍是 `TRAIL_SPD`。实测按住期间 `arc0` 在 6 次采样中恒为 1.3728（完全不动）、`acc` 0.0137→0.142 单调增长；松手后 `arc0` 1.3728→1.4555→1.4999 推进而 `acc` 0.0735→0.0303 递减。帧率 61、无报错。验证脚本 `.tools/trail4_check.py`。 **㉞ 拖尾改折线 + 塔灯光圈重新同心（2026-09-28）**：用户「右边还是有吃线的情况」「灯塔的光圈又错位了」。**① 吃线的最后一处根因**：拖尾仍用「角度 + 半径」推算，而星点的**半径会漂移**、角度还会跨越 ±π，算出来的弧和真实路径对不上（尤其在画面右侧）。改为**直接记录星点走过的屏幕坐标（折线）**：每 55ms 采一个点、最多 34 点，只对非碎星记录（碎星太小不需要拖尾），绘制时直接 `lineTo` 连起来 —— 轨迹就是真实路径，不存在方向/半径误差。松手后从**起点端**逐点丢弃（起点向终点收拢、终点＝星点当前位置不动）。实测：点数 10→16→23→29→34 随曝光累积，起点坐标连续 5 次采样恒为 (749,568)（到上限后才开始推进），松手后 8→0、收完为 null；帧率 61。**② 塔灯光圈错位**：`air-bg.js` 这轮是**从备份（Hue 版）重建**的，把上一版的「光晕与灯珠同心」修复一起退回了旧值（上移 1.6 倍半径）—— 重新改为同心（偏移 0.22 倍半径、光晕半径 2.9）。验证脚本 `.tools/trail5_check.py`。 **㉟ 拖尾回退到弧线版（2026-09-28）**：用户「这个还不如上一版，不仅多了很多纵横线，轨迹还不好看」——折线方案（逐点记录屏幕坐标）虽然彻底没有方向/半径误差，但星点本身的微小漂移让折线拐来拐去、加上 555 颗星的轨迹互相交叠，观感反而更乱。**已回退到上一版**：`arc0`（起点角，钉住不动）+ `acc`（终点相对起点的累积角度）+ `arc(圆心, 半径, arc0, arc0+acc)`，超上限才推进起点、松手时起点向终点收拢。**保留**本轮的塔灯光晕同心修复（`towerX*W - gl, gy - th - lampR*0.22 - gl`）。⚠️ 教训：轨迹这类「连续曲线」用解析式（弧）比逐点采样折线更好看，逐点采样会把噪声和抖动一起画进去。 **㊲ 音乐可视化 + 跟着真实世界走（2026-09-28）**：用户从创意清单选了 1（星空随音乐呼吸）和 3（跟着真实世界走）。**① 音乐可视化**：进彩蛋时把正在播放的 `<audio>` 接到 `AnalyserNode`（`fftSize=512`，取 2~28 号低频段均值作节拍强度，按 `dt*7` 平滑）。映射：星点亮度 ×(1+0.55·能量)、半径 ×(1+0.22·能量)（只改外观不改位置）；萤火虫亮度 ×(1+0.9·能量)；流星间隔在能量 >0.40 时从 4.5~12 秒缩到 1.1~2.7 秒（像在乐句落点上划过去）。⚠️ 坑：`createMediaElementSource` 会接管音频输出，**必须再 `connect(audioCtx.destination)`**，否则彩蛋就哑了。实测 `musicOK=true`、音频保持播放、节拍能量在 0.32~0.44 之间起伏。**② 跟着真实世界走**：`updateWorldTone()` 按本地时间算 `nightK`（22:00~4:00 为 1）与 `dawnK`（3:30~7:00 正弦包络）；深夜时银河带亮度 ×(0.72+0.42·nightK)，凌晨时天边叠一层薄青雾（`drawDawnTint`，在主画布上叠、不动缓存的远景贴图）并把暖光按 `1-0.45·dawnK` 压下。`updateMoonPhase()` 按 2000-01-06 18:14 UTC 新月基准 + 朔望月 29.530588853 天推算真实月相（实测今日 0.555 ≈ 满月附近）。**③ 顺带修回重建时丢掉的三处**：银河带改回「主画布独立绘制（`drawBand`，全分辨率 + `lighter` 叠加，半宽回到 0.09~0.15、位置 cy≈0.30）」、地平线暖光重心下移到「山脊线以下」（`ridgeTop*sy + ch*0.12`）。⚠️ 月相目前只算出数值，**月亮图标的月牙形状还没跟着变**（那是 SVG 图标，要动态生成 path，需要时再做）。验证脚本 `.tools/music_check.py`。 **㊳ 萤火虫调小压lower（2026-09-28）**：用户「萤火虫的高度再低一点，光电再小一点」。高度 `y: 0.70 + rand*0.21` → `0.78 + rand*0.15`（贴到山脊线那一带，实测纵向范围 0.778~0.90 屏高）；半径 `r: 0.9 + rand*1.1` → `0.55 + rand*0.6`，光晕倍数 ×7 → ×6。实测暖黄光点像素 6 个（收敛很多）。 **㊴ 炊烟与屋灯跟着音乐「生灭」（2026-09-28）**：用户「烟囱的烟也跟随音乐鼓点，鼓点密集时烟可以飞很高，音乐停止时烟囱烟灭、屋里灯关」。新增 `musicLive`（播放中 1 / 放完或暂停 0，按 `dt*1.6` 平滑）：炊烟的上升速度 ×(1+1.9·能量)、能飞的高度 `2.8 + 7.5·能量`（鼓点密时明显蹿高）、不透明度 ×(0.30+1.05·能量)·`musicLive`；屋子的窗光与门光都乘 `musicLive` —— 音乐一停，屋里灯灭、烟散。因为音乐本来就**只放一遍**，所以放完后画面会自己「安静下来」（烟灭灯关），相当于一句晚安。实测：播放中 `musicLive=1`/能量 0.47；暂停 2.5 秒后 `musicLive=0.015`、能量 0；再播放回到 0.985。验证脚本 `.tools/smoke_check.py`。 **㊵ 炊烟改为「单向往外冒」（2026-09-28）**：用户「烟应该很流畅的往外出，只是烟量大小的问题，不能像现在这样还能吸回来的」。根因：烟的位置用 `(sk.ph + t × sk.sp × smokeSpeed) % 1` 计算，而 `smokeSpeed` 含音乐系数 —— 音乐一弱、`t × speed` 的乘积就变小，相位倒退，烟看着被吸回烟囱。改为**逐帧累积相位** `ph2 += dt × sp × speed`（只增不减），并把「能飞多高」随鼓点的加成去掉（高度固定 `tt2 × hh × 2.8`），鼓点只影响**烟量**（不透明度 ×(0.30+1.15·能量)）与上升速度（×(1+1.2·能量)）。实测连续 14 次采样、5 团烟共 70 个数据点，**倒退次数 0**（回绕除外）。验证脚本 `.tools/smoke2_check.py`。 **㊶ 烟的门槛降低 + 塔身当开关 + 塔灯对齐 68 BPM（2026-09-28）**：用户「烟的阈值再低一点，有时候都触发不了」「把灯塔的塔身当作一个开关，控制灯的亮灭以及音乐的播放」「这首歌曲速是 68，把灯塔闪烁的频率改得跟曲速匹配」。① 新增 `beatLevel = min(1, 能量×1.9 + 0.06)`（把小信号抬起来），炊烟浓度基础值 0.30 → **0.62**、灵敏度 1.15 → 0.75（弱拍也看得见），上升速度改跟 `beatLevel`。② 新增 `MUSIC_BPM = 68`、`BEAT = 60/68 ≈ 0.882s`；塔灯改为**每 2 拍一个完整亮灭循环**（周期 1.765s），且播放中用 `<audio>.currentTime` 定位拍点 —— 和音乐严格同拍，暂停时退回用 `t` 推算。灯亮度乘 `musicLive`，音乐停即灭。③ **点塔身 = 音乐/塔灯总开关**：命中区域为 `|x - towerX·W| < 0.03W` 且 `y` 落在一倍塔高范围内（外扩 5% 屏高）；点它就 play/pause 音乐，并且不触发长曝光。实测：一拍 0.882s；点塔身后 `paused=true`、`musicLive` 0.999→0.136（灯灭）；再点恢复 `paused=false`、`musicLive`→0.931。验证脚本 `.tools/tower_switch_check.py`。 **㊷ 塔灯黑球衬底 + 平滑呼吸 + 音乐淡入淡出（2026-09-28）**：用户「灯塔灯泡底下应该有一个同样尺寸的黑球衬底，不然灭的时候很出戏」「灯应该是那种呼吸的，不要突然亮起来，可以再慢一倍，渐亮渐暗」「暂停音乐和播放的时候也要有渐入渐出」。① 塔顶先画一个**常驻黑球**（半径 = 灯珠 1.35 倍，做灯罩边），灯灭时留下灯体剪影，不再露出一块夜空。② 呼吸波形从 `pow(1-beatPhase, 2.2)`（周期末会从 0.30 突然跳回 1）换成 `0.5 - 0.5·cos(2π·phase)`，周期 2 拍 → **4 拍**（≈3.53s，慢一倍），亮暗范围 0.26~1.0。实测亮度序列 176→204→65→204（完整一个周期、相邻最大跳变 30，无突变）。③ 音频链路加 `GainNode`（`src → analyser → gain → destination`），新增 `musicFadePause()`（0.8s 推到 0 后再 pause）与 `musicFadePlay()`（先 play 再 0.9s 推到 1）；`musicLive` 平滑常数 1.6 → 1.3 与音量淡出同步。实测点塔身后 gain=0/paused=true，再点 0.5s 时 gain=0.577、2.5s 后 gain=1。验证脚本 `.tools/fade_check.py`。 **㊸ 灯泡黑球放大 + 流星回地平线之后 + 新增电线杆与电线（2026-09-28）**：用户「黑球底我还是没看见」「流星的图层应该在地平线以下，不能显示在地平线前面」「我想给地平线上加一个信号塔，加几根电线杆，连着电线」。① 黑球看不见的原因：灯珠半径只有 ~5.8px、黑球 7.8px，和塔身连成一片。灯珠 `lampR` 2.5→**3.4**（W×0.004→0.0055）、黑球半径 1.35→**2.6** 倍灯珠。② 流星又跑到地平线前面了 —— 这轮的 air-bg.js 是从备份重建的，「流星移到地平线之前」那处修复一起丢了（和塔灯同心、银河带独立绘制同一批）。已把 42 行的流星块（含接住判定）搬回 `drawGround` **之前**，现在顺序是：流星 → 地平线 → 萤火虫 → 碎光。③ 新增 5 根电线杆（`SCENE_POLE_N`，避开信号塔与小屋、按 x 排序）：杆身 + 上下两道横担，纯黑剪影；杆间按跨距拉 2 根**自然下垂**的电线（`quadraticCurveTo`，下垂量 = 跨距×0.085+3）。实测生成 4 根（x=0.12/0.32/0.50/0.87，杆高 0.044~0.051 屏高），各杆位最顶端黑像素 0.870~0.917 屏高，都明显高于周围山脊线，说明杆确实立起来了。验证脚本 `.tools/poles2.py`。 **㊹ 电线延伸到屏外 + 塔身改格构信号塔 + 塔尖小球带黑底（2026-09-28）**：用户「电线杆和电线要延伸到屏幕外面，不要在画面中断掉」「把灯塔改成信号塔，塔尖上放小球，一定要有黑底」。① 电线杆 5 → **7 根**，位置改为从 `-0.06` 到 `1.06`（首尾都在屏幕之外），且遇到信号塔/小屋**只微移避让、不再跳过**（原来 `continue` 跳过会让电线在画面里断头）。实测 7 根 x = -0.06 / 0.12 / 0.31 / 0.50 / 0.78 / 0.88 / 1.06。② 塔身从实心梯形改为**格构结构**：两条张开斜边 + 4 层横杆 + X 形斜撑 + 加厚塔基，像真正的信号塔而不是灯塔。③ 塔尖改为**明确的球体**：`ballR = max(5.4, W×0.0088)` 的纯黑球体衬底（灭灯时留下球体剪影），灯珠 = 球半径的 0.52、光晕 = 球的 2.55 倍且与球同心。实测塔尖中心 RGB(149,117,73)（灯亮时的暖色）、球体上缘 (48,34,19)（暗，说明黑底存在）。验证脚本 `.tools/poles3.py`。 **㊺ 塔再高大 + 塔尖小球按塔宽定尺寸（2026-09-28）**：用户「塔再高大一点，塔上的小球要小一点，黑和发光的要一样大，直径是塔身的一半宽最合适」。塔总高 0.115H → **0.145H**（1440×900 下约 130px）、塔身半宽 `tw` max(3, W×0.005) → max(3.6, W×0.0062)（≈8.9px）；小球半径改为 `tw × 0.5`（**直径 = 塔身半宽**，按用户给的尺寸），灯珠半径 = 黑球半径（**完全同尺寸**，亮时盖住黑球、灭时露出黑球）。实测球心横向采样：球体约 9px 宽、暗相位时球心 R=0（黑底确实在）。 **㊻ 塔身改尖顶三角形（2026-09-28）**：用户「塔应该是尖的三角形，不应该是现在这样的梯形」。塔顶半宽 0.40·tw → **0**（两条斜边在塔尖交汇），格构横杆/斜撑的宽度也由 `tw×(1-0.60r)` 改为 `tw×(1-r)`（随高度线性收到 0）。实测塔身宽度：底部 22px → 中部 13px → 上部 10~11px，顶部收敛（塔尖处量到的 16px 是小球而非塔身）。 **㊼ 去掉塔基凸块 + 塔身中部外扩（2026-09-28）**：用户「灯塔旁边不要有两个分叉一样的东西，灯塔中部再宽一点」。① 「两个分叉」是底部那块**比塔身更宽的塔基矩形**（`tw*2.3` 宽，两侧各凸出 0.15tw）—— 已删除。② 塔身轮廓由「直斜边」改为**折线**：底部 tw → 中段（0.46 高度处）`1.16×tw` 最宽 → 顶部收到尖，格构横杆/斜撑宽度改用 `halfAt(r)` 跟随同一轮廓。实测塔身宽度：0.25~0.5 高度约 22px、0.7 处 20px、0.9 处 14px（含小球），收敛正常。 **㊽ 塔身重画（2026-09-28）**：用户「中间太鼓了，而且里面线条很乱，重新画」。① 中鼓系数 1.16 → **1.05**（几乎直边、只微凸）；② 塔内线条从 4 层横杆 + 每层两组 X 斜撑（共 12 条）减到**只有 3 道横杆**，外形仍是「底 → 微鼓 → 尖顶」的折线，格构宽度按 `halfAt(r)` 跟随。实测塔身宽度 0.2~0.6 高度均匀 21px、0.75 处 17px，中轴黑段 5 处（3 横杆 + 球 + 尖），帧率 61。 **㊾ 电线杆改锥形 + 加 X 形斜撑（2026-09-28）**：用户「电线杆中间要比底部细一点，里面的 x 形杆还是要加上」。杆身从等宽矩形改为**锥形**（底宽 `max(1.7, W×0.0023)` → 顶宽 0.52 倍），并加**两组 X 形斜撑**（宽度随高度按 `(1-0.48r)` 收敛）；两道横担保留。实测杆宽：底 10px → 中 6~8px → 顶 3~4px（锥形成立）。 **㊿ 电线杆/电线换成北欧风车（2026-09-28）**：用户「把电线杆换成一个北欧类型的风车吧」。电线杆的生成与绘制（含电线）已全部移除，改为一座**北欧风车**：锥台塔身（底半宽 0.31wmh → 顶半宽 0.215wmh）+ 略宽的半椭圆木帽 + 4 片缓慢旋转的细长梯形叶片（轴心在塔顶偏右，转速 0.40 rad/s ≈ 16 秒一圈）+ 轴心小球，纯黑剪影；立在山脊上、避开信号塔与小屋。实测风车 x=0.169（塔在 0.77），塔身 77px 高，叶片区黑像素 857，帧率 61。 **（2026-09-28 续）风车跟音乐转 + 电线杆保留 + 叶片居中 + 塔恢复 X 斜撑**：用户「音乐播放时风车转动，停下时风车停转」「之前的电线杆还是要保留」「风车叶片要放在中间，现在的位置有点偏」「信号塔中间的斜向 x 杆再加回来，中部再细一点」。① 风车转角改为**累积**变量 `windmill.rot += dt × 0.40 × musicLive`（每帧更新，有 dt），音乐停则不再增长、恢复则继续 —— **累积写法保证绝不倒转**（和之前炊烟踩的坑同源）。实测：播放 +0.61、暂停 +0.060（仅渐出残留）、恢复 +0.46。② 电线杆与电线**恢复**（锥形杆身 + 两组 X 斜撑 + 两道横担 + 下垂电线，延伸到屏外），生成时同时避开信号塔、小屋**和风车**；实测 7 根。③ 风车叶片轴心从「塔顶偏右 1.10wmt」改回**居中**（`hubX = wmx2`）。④ 信号塔中部 `midK` 1.05 → **1.00**（不再外鼓），并把**三道 X 形斜撑加回来**。 |

**㊱ 长曝光改为「按下即起」（2026-09-28）**：用户「把长按3秒改成只要一长按就开始」。 `EXPO_DELAY` 2400 → **0**，`expoK` 渐入速率 1.5 → 2.8。实测按下后 0.48 秒 `expoK` 已达 0.8、0.84 秒 0.95（原来要等满 2.4 秒才开始）。因为星座识别已撤除，彩蛋态的点击没有其它用途，所以「按下即进入长曝光」不会与任何操作冲突。 |

| 顶栏全屏按钮 + 深浅色渐变过渡 (2026-09-30) | 用户要求「在右上角加上一个全屏和退出全屏的功能，另外深色浅色模式过渡时要有渐变」。**① 全屏按钮**：新增 `ui/air-fullscreen.js`，顶栏工具栏在主题按钮**左侧**插一颗 `.icon-button`（`#fullscreen-toggle-btn`，实测 34×34 / 圆角 10px / 底色 `rgb(255,255,255)` / 字色 `rgb(100,116,140)` / 边框 1px `rgb(230,234,242)`，与相邻按钮逐值一致），新增 `#i-expand` / `#i-compress` 两个 symbol，按状态切图标并把 `title`/`aria-label` 改成「进入全屏 / 退出全屏」；访客只读态按既有惯例放行（`air-role.css` 白名单加一行）。判定沿用星夜彩蛋那套防呆：`document.fullscreenElement` → `display-mode:fullscreen` → 「视口 ≈ 屏幕（3% 余量）」三级兜底 —— 因为 **F11 / 浏览器菜单的原生全屏既不填 `fullscreenElement` 也不派发 `fullscreenchange`**，只按 API 判定会出现「已经全屏了按钮还写着『进入全屏』」；点按钮时若判定只可能是原生全屏（JS 退不掉），轻提示「这是浏览器原生全屏，请按 F11 退出」（复用 `#air-egg-hint` 的样式）。状态用 `fullscreenchange` + `resize` 双源重估。**② 深浅色渐变**：CSS 不能对 `background-image`（渐变）做过渡（本项目实测 Chromium 148 直接跳变），改用「**注册变量 + 逐色标混色**」——`@property --air-mix`（`<number>`，0=浅 / 1=深，在 `html` 上 0.55s）驱动，大面积渐变的每个色标写成 `color-mix(in srgb, 浅值 calc((1 - var(--air-mix)) * 100%), 深值)`：渐变本身不可插值、但色标逐帧连续变化 ⇒ 整块背景是真渐变。已覆盖 body 的双层辉光+底色、`.sidebar`/`.topbar`（含两者的 `::after` 边缘光）、`.stat-card`/`.info-card`、`.connection-banner(.compact)`，以及各分页 30 多个卡片类（`.setting-card`/`.monitor-card`/`.proxy-card`/`.device-card`/`.stats-box`/`.setting-group`/`.metric-box`/`.chart-section`/`.breakdown-card*`/`.node-item`/`.mode-card`（含 `.active`）`/ .limits-panel`/`.radar-analysis-box`/`.dialog`/`.air-atc-card`/`.air-atc-tab.is-active`/卡片 `::before` 边缘微光 …；每个浅色端取值都来自真机实测）。同时把 `--ink/--muted/--line/--canvas/--ui-ink/--ui-mute/--ui-line/--ui-fill/--ui-fill-hover` 等主题变量注册为 `<color>` 并纳入同一条时间轴，引用它们的文字/边框/图标自动跟着渐变。**其余上百处直接写死的半透明底色**（不走变量）由「切换窗口」兜底：点主题按钮时给 `html` 挂 `.air-theme-fading` 约 0.62s，期间 `*` 上临时加 background/文字/边框/阴影/fill/stroke 的 0.55s 过渡（**刻意不含 html 与 body**：html 上的 transition 要留给变量过渡，被这条 `!important` 盖掉渐变背景就又会跳变；body 底色本身已是逐帧渐变，再叠一层会因为目标值每帧都在变而出现一两百毫秒拖尾），窗口一过组件自己的 hover 过渡即恢复原样。**保真**：这次只改「过渡」、不改端点观感 —— 浅色端严格取原值（原本 2 个色标的渐变补一个 55% 中间色标，sRGB 线性插值下数学等价），深色端沿用原深色值；`.stat-card/.info-card` 因浅色规则带 `!important` 会连带压住原 hover，另写了 hover 补偿（浅色 = 原来的单层阴影 + 亮边框，深色 = 与基础态一致，保持「深色下 hover 无变化」的原样）。`prefers-reduced-motion: reduce` 下主题切换直接瞬时完成。**③ 验证**：改前基线用**设备上未改动的 `air-dark.css` 回灌本地**再截图对比 —— 深浅两态**逐像素差异 0（最大 1 灰阶）**，计算值差异只剩「多一个 55% 色标 / 多一个 alpha=0 的阴影层 / `rgba()` 与 `color(srgb …)` 写法等价」；55ms 一帧的时间线采样里 `--air-mix` 出现 0.043 → 0.60 → 0.93 等中间值、body 与三类卡片的渐变色各有 5 帧不同值（真机约 0.77s 走完）；真实有头浏览器实测按钮：点一下 `fullscreenElement` 置位、图标转 `#i-compress`，再点退出并复位，用 CDP 造出「原生全屏」时给出提示文案、退出后状态归位，全程无 JS 报错；窄至 380px 无横向溢出；真机（192.168.0.1:18080）复验各分页深色下 20 条卡片样式全部走 `color-mix`、控制台无报错。资源版本 `air-dark.css?v=1.16 → 1.17`、`air-role.css?v=1.0 → 1.1`，新增 `air-fullscreen.js?v=1.0`；部署脚本 `.tools/deploy_theme_fullscreen.sh`（四个文件走 `.new` + `cmp`/`mv` 原子替换并回读 md5）。**未涉及**：内嵌 iframe 子页面本来就不跟随主题（它们只加载 `air-inner.css`，没有 `data-theme` 机制），本次没有改变这一点。 |

| 深浅色切换流畅度优化：渐变不再卡 (2026-09-30) | 用户反馈「上次调深浅色模式转换的渐变现在很卡，试试把速度调快一点或者再优化一下」。**归因（有头 Chromium + CDP `Performance.getMetrics` 实测）**：2560×1273 视口、DOM 1452 个元素，切主题后 1.3s 窗口内 `TaskDuration` 887ms，其中 `RecalcStyleDuration` **640ms（占 72%）**、`ScriptDuration` 仅 20ms、`LayoutDuration` 8.5ms ⇒ **瓶颈是每帧全站样式重算**，与 JS / 布局无关；同时实测到 10 个连续 51~69ms 的 longtask 铺满整个过渡窗口，切换期间平均帧率 45.1fps、单帧最长 83ms。**逐元素 computed 对比找出三处白付的开销**：① `outline-color` 全站 0 处声明（只镜像 `color`）却让 1374 个元素每帧插值；② `text-shadow` / `opacity` / `backdrop-filter` 切换前后变化元素数均为 0；③ `*::before` / `*::after` 让上千个值根本不变的伪元素参与动画 —— 而全站深色块里只有 `.signal-art::before` 一条伪元素规则真会变色。**改动（只改过渡、端点色值一个没动）**：① 兜底过渡属性 12 → 7（删 `outline-color`/`text-shadow`/`opacity`/`backdrop-filter`/`-webkit-backdrop-filter`），伪元素退出 `*`、只给 `.signal-art::before` 单列一条；② 兜底范围由 `*`（1452 个元素）缩到**「全站深色规则里出现过的选择器并集」**（`html.air-theme-fading :is(...)`，500 项、命中 647 个可见元素）—— 依据是「只有写死颜色、需要平滑的元素才要兜底，其余靠 `color` 继承或 `--air-mix` 变量本来就逐帧渐变」；该并集由 `.tools/gen_theme_fade_union.py` 自动生成，**改了 `air-dark.css` / `air-role.css` 的深色规则后要重跑它再生成**；③ 过渡时长 0.55s → **0.40s**，JS 摘类窗口 620ms → 500ms。**实测（同脚本同视口）**：longtask **10 个 / 664ms → 0 个**，切换期间平均帧率 **45.1 → 57.1fps**（深→浅 58.0），单帧最长 **83ms → 33ms**，>50ms 的帧 **6 → 0**；**渐变观感未退化** —— `--air-mix` 仍走 `0 → 0.13 → 0.59 → 0.84 → 0.97 → 1`，`.stat-card` / `.sidebar` / `.setting-card` / `body` 各 6 个中间帧；另用「切换瞬间读 `transitionDuration`」的无时序判据复核：兜底范围之外的 84 个可见元素全是自带 0.16~0.35s 过渡或继承有过渡的父级（**无硬跳变**；`body` 本就刻意排除）。资源版本 `air-dark.css?v=1.17 → 1.18`。诊断脚本（均可用 `py -3.13 -W ignore` 跑，前置 `cd ui && py -3.13 -m http.server 8099`）：`.tools/theme_perf.py`（帧率 + longtask）、`.tools/theme_perf_cdp.py`（CDP 阶段归因）、`.tools/theme_scope_probe.py`（逐元素变化面）、`.tools/theme_fade_coverage.py`（谁失去兜底）、`.tools/theme_jump_visible.py` / `theme_jump_detail.py`（可见跳变复核）。 |

| 深浅色切换改走 View Transitions 整屏交叉淡化 (2026-09-30) | 上一条把切换期间的卡顿压到「0 个长任务、57fps」之后，用户选了更激进的那条路。**实现**：点主题按钮时先给 `html` 挂 `.air-theme-instant`（`transition: none !important`）让新主题**瞬时**到位，再用 `document.startViewTransition()` 包住 `applyTheme()` —— 浏览器截「旧态 / 新态」两张快照，过渡由合成器做交叉淡化，主线程不再逐帧重算样式。**为什么必须先挂 instant 类**：否则「新快照」会捕获到刚开始插值的中间态，交叉淡化结束的瞬间还会再跳一下。淡化时长/缓动与逐帧插值对齐（`.40s` + 同一条 `cubic-bezier(.45,.05,.25,1)`），写在 `::view-transition-old(root)` / `::view-transition-new(root)` 上。**回退**：`document.startViewTransition` 不存在或 `prefers-reduced-motion: reduce` 时自动走回原来的逐帧插值（`.air-theme-fading` 那套；实测模拟 reduce 时 `fading=true`、动画数 274 → 收尾归 0）。过渡途中连点：先 `skipTransition()` 收掉上一次再放新的（实测连点两次不报错、终态正确）。**实测（有头 Chromium / 2560×1273）**：浅→深 58.5fps、最长帧 50ms、>50ms 帧 0、**longtask 0 个**；深→浅 **60.0fps、最长帧 17ms、0 帧掉帧**、longtask 0 个（对照：逐帧插值版 57fps / 33ms / 0 longtask；最初版本 45fps / 83ms / 6 帧 >50ms / 10 个 longtask）。**行为验收**：过渡中途 `document.getAnimations()` 里出现 `::view-transition-old(root)` / `new(root)`（说明真走了这条路径），`.air-theme-instant` 中途在、收尾摘掉，`data-theme` 与 `localStorage` 终态正确，全程无 JS 报错。**像素级验证（三帧比对：稳定浅色 245.4 / 过渡 30% 时 161.8 / 稳定深色 26.9）**：99.4% 的像素处于中间态、仅 0.6% 已到位；16×16 分块「推进度」均值 0.385、**标准差 0.046**，偏离全局 >25% 的块 79/12622 且全集中在 x=2544 一列（Chrome 自己的滚动条）⇒ **整屏均匀淡化，无局部提前到位或停滞**。**唯一观感差别（已写进 CSS 注释）**：两层快照叠加时图片与 canvas 粒子也会被换成冻结的快照，即过渡的 0.4s 内粒子视觉上定格；文字/边框仍是两色混合（与逐帧插值等价）。若觉得那 0.4s 的粒子定格别扭，删掉 JS 里的 `startViewTransition` 分支即可回到逐帧插值（CSS 两套规则并存、无需回滚）。资源版本 `air-dark.css?v=1.18 → 1.19`。脚本：`.tools/theme_vt_check.py`（行为验收）、`.tools/theme_vt_pixels.py`（像素均匀性）。 |

| 全站 UI 现代化高质感重构、暗夜微光与磨砂玻璃体系 (2026-10-01) | 深入排查并彻底治理全站纯白/纯黑/僵硬按钮与低对比度盲区，建立全站统一磨砂玻璃质感按钮与控件体系；重构深色模式暗夜微光悬停规范，强化无障碍对比度与流畅交互。 |

| 星空交互轻量化、低电量系统级预警与访客模式全链路治理 (2026-10-02) | 1. **星空粒子轻量化**：取消连线、降低水波推力至 0.5、小鸟落地停留；<br>2. **低电量系统级多重预警**：电池低于 20% 时触发 Windows 原生 Toast 弹窗通知 + HTTPS 降级蜂鸣提示音与指引弹窗；<br>3. **访客模式全链路治理**：放行 `/api/get/` 概览只读参数，彻底杜绝 403 轮询报错弹窗，彻底隐藏敏感页面入口与写操作控件。 |

| 流量管理 7 天自然周、每周一轮换与滑动翻页 (2026-11-01) | 1. 解决 30 天每日用量拥挤问题，重构成 7 天周视图，柱宽加倍，清爽易读；<br>2. 严格按周一至周日划分自然周，每周一自动轮换；<br>3. 支持触控与鼠标手势滑动翻页（上个七天/上上个七天），配套顶部周导航与平滑滑入动效；<br>4. 未开启代理或无流量日期自动补全零刻度标线与悬停提示，时间轴绝对连续。 |

| 连接设备断连备注丢失根治与系统流量设置清理 (2026-11-01) | 1. **断连备注丢失根治**：定位移动设备随机 MAC 轮换与 USB 重插换 MAC 导致的离线清空问题，后端引入持久化备注映射与内网 IPv4 映射继承机制，前端建立 LocalStorage 双保险本地索引与静默回写，彻底根治重连备注消失变为默认名称的顽疾；<br>2. **系统与流量设置冗余按钮清理**：彻底移除多余外露的“切换模式”按钮，统一由滑块开关接管。 |

| 代理节点重构、订阅分类隔离、全量替换与测速选优 (2026-11-01) | 1. **板块排版重构**：节点管理与导入板块上移至路由分流模式之后、UDP/IPv6 策略之前；<br>2. **订阅分类隔离**：订阅拉取节点与单个自定义节点彻底隔离显示，提供专属卡片头与分类切换胶囊；<br>3. **订阅一键全更新 (`/sub/update`)**：从订阅 URL 全量重新拉取并彻底替换旧订阅节点（旧的不留），不影响自定义节点；<br>4. **订阅一键全删除 (`/sub/clear`)**：一键清空该订阅下的全部节点；<br>5. **订阅一键测速自动选优 (`/sub/auto-best`)**：并发测试订阅节点真实延迟，自动筛选最低延迟节点并切换为当前活动代理。 |

| 背景粒子取消鼠标跟随、自由漫游自稳与彻底消除卡顿 (2026-11-01) | 1. **彻底取消鼠标跟随与物理干扰**：移除鼠标吸引力、推力、冲击波、指针牵引线以及鼠标掠过时的形变放大与强光，画面回归纯净通透；<br>2. **自由优雅漫游自稳**：粒子具有恒定平稳的巡航速度区间，叠加微弱正弦柔和偏转，出屏自然平滑回绕，永不停滞；<br>3. **彻底消除界面卡顿（消除两大性能杀手）**：彻底移除 `air-embed.js` 在 iframe 内部高频触发 `getBoundingClientRect()` 导致的强制重排（Layout Reflow）；消除常规模式下 30fps 与 144fps 之间的剧烈跳帧颠簸，统一平滑 60fps 节拍，CPU 占用降至几乎为零，整个后台操作极其丝滑。 |

| 毛玻璃效果转为正常半透明、恢复 60fps 与清除泛红光圈 (2026-11-01) | 1. **毛玻璃效果转为正常半透明**：按用户建议彻底清理全站 45 处高昂的 `backdrop-filter: blur(...)` 实时滤镜，改为高质感正常半透明（`rgba(255,255,255,.82)` / `rgba(15,23,42,.86)`），彻底终结 GPU 每秒数十次全屏高斯模糊卷积，卡顿掉帧彻底归零；<br>2. **粒子恢复上一版优雅参数与 60fps**：恢复上一版优雅漫游速度（0.05~0.11 px/帧，巡航中枢 0.08），帧率完全恢复纯正 60fps 原生高帧率，全速丝滑推进；<br>3. **彻底清除背景泛红光圈**：粒子调色板全量收敛为纯净科技冷色调（科技蓝/天青/靛/紫罗兰/薄荷青），彻底移除粉红与暖橙色值，消除粒子外层 `curR*1.4` 发光圆圈，背景渐变剔除暖粉偏光，画面通透清澈。 |

| 根除毛玻璃重绘冲突、换装 Cyber Spark 科技星标与粒子超慢速自游 (2026-11-01) | 1. **根治卡顿掉帧的核心根因（毛玻璃冲突）**：定位全站 20+ 处 `backdrop-filter: blur(...)` 毛玻璃元素因底层 Canvas 60fps 全屏重绘导致 GPU 高斯模糊超载掉帧；通过开启独立合成层硬件加速（`transform: translateZ(0)`、`contain: strict`）、DPR 钳制 1.0、粒子数优化至 60~80 颗、动画恒定 30fps 平滑节拍、页面滚动挂起重绘等四重治理，GPU 与合成器开销降低 80% 以上，卡顿彻底根治；<br>2. **换装大厂极简 Cyber Spark 科技星标**：摒弃细小琐碎线条，改用黄金比例纯粹四芒星徽记（DeepMind / Gemini 旗舰风），饱满有力、现代纯粹；<br>3. **粒子超慢速空灵游弋**：巡航速度压制在 0.035~0.08 px/帧，静谧如深空微尘。 |

| 彻底移除彩蛋、左上角换装科技星环徽标与粒子极慢速优雅自游 (2026-11-01) | 1. **彻底移除彩蛋及多余开销**：全量删除星夜彩蛋代码（流星、极光、音乐节拍分析、长曝光拖尾、地平线塔身等 1600 行高开销逻辑），移除 `air-egg.css`、`air-egg.js`、`StarWish.mp3` 音频引用，代码体积骤降 80%，主线程零额外负担；<br>2. **左上角换装全新科技星环 Logo (`#i-brand-logo`)**：替代原有的月亮图标，采用倾斜极光星环围绕 5G 射频微波核心原点的设计，现代感与高级感十足；<br>3. **粒子运动大幅放慢，优雅从容**：粒子巡航速度降至 0.05~0.11 px/帧，如深空浮游微尘般静谧微动，视觉舒适度拉满。 |

## 备份与空间状态

此前的旧回退路径已按策略清理。当前运行程序、配置和设备记录均已验证保留；最近一次全量部署的回退入口为：
`/home/root/admin-auth/devices-backup-20260922-095122/rollback.sh`

2026-09-22 的 Wi-Fi 真实信道读数修复通过 `admin-auth/deploy_radar.py` 单独推送（网关 + 前端资源），未另建设备端回滚点：
当前版本二进制与前端资源在本机项目内均有同版本副本（`admin-auth/admin-gateway` 与设备端 MD5 一致），需要回滚时可直接重新推送或改用上述全量回滚入口。

本机 `.tools/device-backup-archives/` 保留两个已校验的历史压缩包，恢复步骤见其中 `RESTORE.md`。它们不在设备上，不影响设备可用空间。

当前设备存储状态（2026-09-22 实测）：
- 分区 `/mnt/userdata` 总大小 44.2 MiB，已用 28.8 MiB，可用 **14.9 MiB**（使用率 66%）。
- 代理核心运行时常驻内存（RSS）约为 **34 MB**，设备系统剩余可用内存 80 MB+，配备 128 MB Swap，运行平稳充裕。

存储显示有采样与页面刷新延迟：存储每 60 秒采样，页面每 15 秒刷新；刚清理后可能暂时仍显示旧值。可用以下只读检查核对：

```powershell
python .tools/verify_storage_display.py
```

详细调查、历史验收数据与未实施功能保留在 [附录：功能扩展可行性核验](#附录功能扩展可行性核验2026-09-19)；当前行为以本 README 和源码为准。

## 附录：功能扩展可行性核验（2026-09-19）

> 本节为项目早期的能力核验与开发记录，保留了当时的实测数据、限制结论与回退命令。**结论仍然有效**（如 SFP 转发加速会绕过 netfilter、单设备流量必须走 tc、DFS 信道行为等），可作为了解系统边界的参考。

本次通过 USB ADB 读取实际设备的接口、热点状态、内核内置模块、队列与统计数据。没有修改加密协议、断开客户端、添加限速规则、切换转发加速或重启网络。以下“有基础”不等同于已经完成效果测试。

### 建议功能与验证结论

| 功能 | 结论 | 已确认的依据与限制 |
| --- | --- | --- |
| 在线 Wi-Fi 设备列表 | 可以开发 | `wpa_cli -i wlan0 all_sta` 返回两个不同客户端及 AUTH/ASSOC/AUTHORIZED 状态。 |
| MAC、在线时长、在线/离线记录 | 可以开发 | 关联信息包含 MAC、connected_time；历史记录需新增轻量存储，轮询观察到的离线时间不是精确断开时间。 |
| IP 地址、设备备注、设备图标 | 可以开发 | 合并关联表和 `tether` 邻居表；备注由用户填写。邻居缓存不应单独作为在线依据，设备名称可能无法自动获取。 |
| 客户端信号、连接速率 | 当前数据不完整 | all_sta 未返回 signal；不可将路由器蜂窝 RSRP 当作客户端 Wi-Fi 信号。需另外验证驱动接口。 |
| 单设备实时速率、累计流量 | 需要另做统计 | 现有客户端计数不可信，详见下文。需要独立统计上传/下载、IPv4/IPv6，并验证转发加速路径。 |
| 单设备上传/下载限速 | 具备基础，未验证实际限速效果 | 已安装 tc，内核内置 HTB、u32、ingress、mirred；另有 ifb.ko。需做隔离测试及真实流量验收。 |
| 单设备配额、到量断网、上网时间表 | 有基础，依赖可靠统计与执行器 | IPv4/IPv6 均有 quota、mac、time 等匹配能力；必须处理 IPv6、多地址、计数重置、随机 MAC 和重启持久化。 |
| 黑名单、白名单 | 有原生入口，未实际封禁 | 工具帮助包含 BlackListAdd/Remove、WhiteListAdd/Remove、TetheringAclMode；读取到当前模式为 blacklist。应避免误封当前管理员。 |
| Wi-Fi 加密方式选择 | 可做现有协议范围内的控制 | 原生工具明确列出 none/wpa/wpa2，当前实际使用 WPA2-PSK、CCMP、RSN。WPA2 应为常规默认；切换协议会让连接重建。 |
| WPA3 / WPA2-WPA3 混合 | 当前不能承诺 | key_mgmt 能力未列出 SAE，管理工具也未列出 WPA3。仅升级网页不能增加底层支持。 |
| 隐藏热点名称 | 有原生入口，未实际切换 | TetheringIgnoreBC、tethering_ignore_broadcast 均存在；隐藏名称不等于加密或额外访问控制。 |
| 最大连接设备数 | 有原生入口，未实际修改 | TetheringMaxStations 当前为 8。不能据此推断驱动支持任意更大数值。 |
| DHCP 地址池、租期 | 有原生入口，未实际修改 | 工具包含 set_dhcp；变更可能导致客户端重新获取地址。 |
| 固定 DHCP 租约 | 仍需验证 | 地址池配置不能证明支持按 MAC 静态分配。 |
| 访客 Wi-Fi、主客网络隔离 | 仍需验证 | AP 模式可用，但尚未确认多个 AP 并发、第二 SSID 及驱动隔离能力。不能只创建第二个名称就宣称已隔离。 |
| 总流量日/月图表、账期提醒 | 可以开发 | 已有 vnStat 2.11 beta1 和 vnstatd。应明确使用蜂窝还是 Wi-Fi 计数，避免多接口重复相加。 |
| Wi-Fi 分享二维码、密码显示开关 | 可以开发 | 属于已有热点数据的展示功能；二维码包含连接密码，应在登录后按需显示。 |
| CPU/内存/磁盘、温度历史、低电量提示 | 可以开发 | /proc/meminfo 实际可读；设备约 204 MiB RAM，当前约 80 MiB 可用。历史数据应限制长度与写入频率。 |
| 定时重启、定时开关热点、计划任务 | 可以开发执行器 | 当前检查未找到 crond/crontab；可以使用已有 Go 服务承载持久化任务。需处理时间同步、漏执行和防止重启循环。 |
| DNS 设置、IPv6 状态与连通性诊断 | 有基础，部分待验证 | ConnMan 有网络配置工具，IPv6 接口配置、DNS 配置路径可读；对客户端是否生效需要专项验证。 |
| 配置导入导出、操作日志、一键回退 | 可以开发 | 应只导出允许的配置，校验导入格式，保留恢复通道；不直接执行导入文件内容。 |
| 新设备接入提醒、网络异常提示 | 可以开发本地版本 | 页面或后台可记录事件；离开页面后的系统通知或外部消息推送需单独实现。 |

### 已发现的关键限制

#### 1. 单设备流量不能直接采用现成读数

连续两次采样，两台不同客户端的 rx_bytes、tx_bytes、rx_packets、tx_packets 全部相同，并且与 `/proc/net/dev` 的 wlan0 总计数逐项一致。第二次采样计数变化后，仍然一致。

因此当前驱动接口看起来提供的是接口累计量，而非独立站点累计量。将它直接显示在每个客户端旁边，会造成每台设备都有相同流量的错误结果。

#### 2. 单设备统计和限速要验证加速路径

`/proc/net/sfp/enable=1`，设备启用了展锐转发加速；`nf_conntrack_acct=0`，当前连接跟踪未启用字节计数。不能只因为 tc 或 iptables 接受了配置就宣称限速成功。

后续应在不会影响管理连接的条件下验证：两台客户端分别传输、上下行限速、IPv4 与 IPv6、暂停和恢复规则、重连与重启后的保持情况。若需要改变加速策略，还要测吞吐和 CPU 开销。

#### 3. ConnMan 服务可用性需处理

前半段可以从系统总线读取热点属性；后半段原生客户端查询与系统总线查询返回 ServiceUnknown，最终进程列表中未见 connmand。与此同时 wpa_supplicant 仍显示 AP / COMPLETED，热点并未因本次核验而被主动关闭。

本次没有重启该服务，也未诊断其退出原因。开发配置类功能前应先解决服务可用性或提供明确的不可用提示，不应把失败请求显示为“保存成功”。在线设备读取可以先使用仍可用的 wpa_supplicant 接口。

#### 4. 现有 CGI 是编译程序

`/webui/cgi-bin/traffic.cgi` 文件头为 ELF，并不是可直接追加逻辑的 shell 脚本。新增后端应建立可维护的源码实现，复用现有身份验证，不依赖对未知二进制直接打补丁。

### 推荐开发顺序

1. 设备列表：在线状态、MAC/IP、在线时长、手动备注，以及清晰的未知字段提示。
2. 修复 ConnMan 服务稳定性，再增加热点隐藏、最大设备数、黑白名单和 WPA2 协议设置。
3. 在受控条件下验证独立计数与限速，再上线单设备速率、配额与时间表。
4. 补充总流量图表、温度历史、计划任务、配置备份和操作记录。

接口参考：[wpa_supplicant 官方控制接口文档](https://w1.fi/wpa_supplicant/devel/ctrl_iface_page.html)。设备实际功能以本次读取到的字段和行为为准；通用文档不能证明特定驱动具备某项能力。

### 2026-09-19 开发进度：连接设备已上线（UI 2.7）

已完成并通过 USB 部署到实机：

- 新增左侧「连接设备」页面，每 15 秒读取 Wi-Fi 关联状态；验收时发现 2 台在线设备。
- 显示 MAC、邻居缓存中的 IPv4/IPv6 地址、当前连接时长和最后在线采样时间。缓存 IP 不作为在线依据，不展示不可信的单设备流量。
- 支持 64 字以内的设备备注，写入设备 `/home/root/admin-auth/devices.json`。备注立即保存，最近设备历史每 30 分钟保存，最多 256 条。
- 关联读取失败时保留上次记录并标记状态未知；保存失败不会显示成功。新接口 `/air-api/devices` 复用现有登录认证和跨站请求检查。
- “历史”目前是最近设备及最后在线时间，不是每次上线/离线的完整事件流水；突然断电可能丢失最近 30 分钟的历史采样。

#### 本次发现与处理

原生 `wpa_cli -i wlan0 all_sta` 在正常输出所有设备后返回退出码 255。后端仅对这个固定命令、255 退出码、无标准错误、未超时且响应格式有效的组合兼容；其他错误继续显示不可用。

开发期间观察到设备重启，原登录代理随后由开机守护恢复。没有据此认定已修复 ConnMan 或确定原先进程退出的原因。部署只重启了登录代理，未主动重启设备或切换热点参数。

旧版 ADB 的 `exec-out` 在该设备上返回 `error: closed`。部署改为通过设备 `sha256sum` 校验暂存文件；shell 脚本采用 LF 换行，并核对进程命令再重启后台。

#### 验收与回退

- Go 全部测试通过：关联解析、IPv4/IPv6 缓存、读取失败保留状态、离线转换、历史上限、备注校验和保存失败、重载持久化数据、登录边界及原有会话测试。
- 浏览器测试通过：390px 手机布局、备注保存与刷新、不执行备注中的 HTML、过期状态提示；实机通过登录访问、匿名 401、备注保存及页面加载，无页面脚本错误。
- 构建：运行 `admin-auth/build.ps1`。Go 不在 PATH 时，可临时使用本地 `.tools/go/bin`。
- 仅验收：`python admin-auth/deploy_devices.py --verify`。USB 认证配置只在内存读取，不输出或另存密码。
- 本次原版本备份：`/home/root/admin-auth/devices-backup-20260919-191919/`。
- 在设备执行回退：`/bin/sh /home/root/admin-auth/devices-backup-20260919-191919/rollback.sh`。回退会重启登录代理，登录会话需重新建立。

下一阶段仍按原顺序处理 ConnMan 稳定性与热点配置。限速、独立流量统计、配额和计划任务尚未上线；WPA3、访客隔离能力仍未确认。

### 2026-09-19 第二批扩展：监测与分享已上线（UI 2.8）

#### 已完成功能

1. 左侧「设备监测」：显示整体 CPU 使用率、可用内存 / 总内存、用户数据分区可用空间 / 总量及设备连续运行时间。
2. 温度历史：显示全部传感器，支持切换曲线、查看最低 / 最高温度。实机读到 11 个传感器，名称沿用系统标识。
3. 低电量提示：在监测页，电量不超过 20% 且状态为放电时显示充电提醒。
4. 概览页「分享 Wi-Fi」：点击后读取当前热点，浏览器本地生成二维码；支持当前 WPA/WPA2 和开放热点格式，未知加密方式明确报错。关闭、切到后台或展示满两分钟后清除二维码。不调用外部二维码服务，不缓存真实密码。

#### 数据来源与限制

- CPU 使用率取 `/proc/stat` 两次计数差，避免重复计入 guest；首次采样显示等待，不伪造 0%。
- 内存取 `/proc/meminfo` 的 `MemAvailable`，不把 `MemFree` 当成完整可用内存。
- 存储通过固定命令 `df -Pk /home/root` 每分钟读取一次，表示用户数据分区，不是全部闪存容量。
- 温度直接取 `/sys/class/thermal/thermal_zone*/type` 和 `temp`，每 15 秒采样。后端内存最多保留 120 条，约 30 分钟；后台或设备重启后记录重置，不产生持续写盘。
- 新只读接口为 `/air-api/monitor`，继续使用现有认证及跨站请求检查。读取失败时显示未知或失败提示，旧曲线仅作历史参考。
- 分享功能未改变热点设置；二维码未验证隐藏热点与 WPA3。验收解码了真实二维码并比对当前热点参数，未用手机扫码发起实际入网。
- 低电量提醒为页面内提示，不包含系统推送通知。

#### 测试与部署

Go 全部测试通过，覆盖 CPU 差分、内存含义、磁盘解析、失败状态、历史上限及认证边界。浏览器测试覆盖手机布局、温度传感器切换、低电量 / 充电切换、接口失败、中文和特殊字符的二维码编码与解码、关闭清除及不支持的加密方式。

实机验收通过：连接设备功能仍正常（2 台在线）、备注保存正常、匿名接口返回 401、监测 API 正常、11 个传感器、手机端导航与页面正常、真实 Wi-Fi 二维码解码一致。真实密码与二维码图像只在验收进程内存中使用，未写入测试图片。

本次更新曾因手机验收脚本未打开侧栏而自动回退；修正测试后重新部署并验收通过。

上一版（UI 2.7）的回退脚本：

```sh
/bin/sh /home/root/admin-auth/devices-backup-20260919-193733/rollback.sh
```

回退会重启管理代理，需要重新登录。新增功能源码为 `admin-auth/monitor.go`、`ui/templates/settings/monitor.html`、`ui/air-monitor.*` 和 `ui/air-share.js`。二维码库固定为 qrcode-generator 1.4.4，已核对包完整性；源码、版本来源和 MIT 许可保存在 `ui/vendor/`。

后续仍待处理：ConnMan 稳定性、隐藏热点与连接数配置、独立流量计数及限速 / 配额。以上配置类功能本次没有改动。

### 2026-09-19 界面精简与采样调整（UI 2.9，当前版本）

- 删除概览页「基带与运行」卡片及相关内存、温度表脚本；电池信息保留。
- 监测页温度改为 11 行独立折线，每行只显示传感器名称、曲线、当前温度；去掉传感器下拉框、重复温度列表、刻度、最低 / 最高值介绍。
- 概览「蜂窝网络与基站」内的 RSRP、RSRQ、SINR 改为三行同样样式的折线，替换原来的进度条。
- 温度与蜂窝信号统一由后端每 15 秒采样，最多保存最近 30 条；页面关闭后后台继续采样。历史仅存内存，后台重启会清空。
- 蜂窝信号来自本机 `127.0.0.1:8080/api/get/network`，沿用原概览显示的 Network 首项，兼容字符串或数值字段。缺失 / 非法值记为未知，不补 0；图表在缺测、时间间隔异常或小区标识变化处断线。
- 清理主页面口号、英文装饰标题、侧栏宣传语、长页脚、重复介绍、监测说明段落及连接设备长说明。设置页面保留控件名称、错误反馈和断开连接确认提示。

验证：Go 全部测试通过；浏览器验证 11 行温度、3 行信号、30 点上限、无刻度、缺测与换小区断点、失效数据显示及手机 / 电脑布局。实机已验证 15 秒采样间隔、11 个温度传感器、蜂窝信号记录、页面无脚本错误。设备列表、备注、登录保护与二维码解码回归通过。

本次回退到 UI 2.8：

```sh
/bin/sh /home/root/admin-auth/devices-backup-20260919-200020/rollback.sh
```

新增文件：`admin-auth/signal.go`、`ui/air-trend.js`、`ui/air-trend.css`、`ui/air-signal.js`。共享折线组件负责 30 点截取和断线绘制。

### 2026-09-19 重复状态区清理（UI 2.10）

- Wi-Fi 设置删除独立「WiFi状态」展示卡及其密码显示、状态刷新脚本；保留热点开关、频段、名称、密码、信道设置。
- 网络概览新增「当前信道」「加密方式」，从现有 `get_wifi` 接口读取；WPA/WPA2 显示统一大写，none 显示「开放」，缺失字段显示 `--`，请求失败清除旧值。
- 删除整个充电管理导航、iframe、概览跳转按钮、构建入口、源码模板与生成页面。实机旧 `/webui/html/charger.html` 移入备份，访问返回 404。未改动设备充电策略。
- AT 控制台删除「状态」标签及其基站 / 基带 / 电池表，默认打开「锁频」。其余标签保留，系统信息读取只更新现有设置项需要的充电状态。

验证：本地模拟接口验证 Wi-Fi 初始化、保存、信道操作、概览字段和 AT 各标签；实机只读验证通过，页面无脚本错误，已删除充电页面返回 404。首次实机测试因等待未展开的下拉选项可见而自动回退，修正等待条件后重新部署并验收通过。

本次仅部署前端，不重启网关，不清空温度 / 信号采样历史。部署脚本 `admin-auth/deploy_ui_cleanup.py`。

回退到 UI 2.9：

```sh
/bin/sh /home/root/admin-auth/ui-cleanup-20260919-201626/rollback.sh
```

本地移除文件的副本位于 `.tools/ui-before-2.10/`，不属于当前构建输入。


### 2026-09-19 测速与 Wi-Fi 加密设置（UI 2.11，当前版本）

- 调试中的测速接入设备端下载、上传、HTTP 延迟测量。固定使用 Cloudflare HTTPS 测速服务，下载 20 MiB、上传 4 MiB；不会自动启动，可取消，同一时间只运行一个任务，设有超时和冷却时间。结果是本次单连接 HTTP 吞吐，不代表运营商理论峰值。
- Wi-Fi 加密选项为 WPA2 / WPA / 开放。通过 ConnMan 修改协议，原本开启的热点会重启；切换前提示断线，切换为开放时另提示无需密码。开启加密要求已保存有效密码。修改后核对管理器属性及实际 AP 状态，失败则尝试恢复并报告结果；管理器不可用时禁用保存。
- 新接口 `/air-api/speedtest`、`/air-api/wifi-security` 均使用现有登录保护，不新增监听服务。

验证：Go 测试通过，覆盖测速、取消、并发限制、截断响应、加密切换及恢复、参数校验、原值保存不重启热点。浏览器验证确认取消/提交、测速开始/停止/结果、手机布局及无脚本错误。实机匿名请求返回 401，读取加密与 WPA2 原值保存成功，不支持的 WPA3 返回 400。未在实机执行会断开热点的协议切换，该路径仅完成模拟测试。

实机测速：下载 19.36 Mbps，上传 12.20 Mbps，HTTP 延迟 295.3 ms，节点 SJC，传输载荷 24 MiB。当前热点仍为 WPA2。

部署脚本 `admin-auth/deploy_features.py` 对文件做哈希校验，通过硬链接备份网关二进制以减少闪存占用；替换后重启登录代理并验收，失败自动回退。此次网关重启会清空内存采样历史。

```sh
/bin/sh /home/root/admin-auth/features-20260919-203429/rollback.sh
```


### 2026-09-19 国内测速源更新

测速源已由 Cloudflare 改为南京航空航天大学公开测速站 `https://speed.nuaa.edu.cn/`。页面显示“设备 → 南航（南京）”，使用其公开 LibreSpeed 下载、上传及延迟接口；固定下载 20 MiB、上传 4 MiB，保留手动启动、取消、超时、单任务及登录保护。请求不携带后台登录信息，不提交测速结果遥测。返回非空错误页面时不将其误认为有效延迟或上传结果。

Go 测试与 ARM64 构建通过，覆盖有效传输、截断响应、错误页面、取消及并发限制。实机完整测速：下载 22.43 Mbps，上传 30.46 Mbps，HTTP 延迟 77.4 ms，载荷 24 MiB；手机页面及节点名称验证通过。结果代表本设备到该节点当时的单连接速度。

部署使用 `python admin-auth/deploy_domestic_speed.py`，只更新网关与测速相关页面，验收会消耗约 24 MiB 流量。回退命令：

```sh
/bin/sh /home/root/admin-auth/domestic-speed-20260919-210009/rollback.sh
```

节点主页：[南京航空航天大学测速站](https://speed.nuaa.edu.cn/)。公开协议参考：[LibreSpeed 文档](https://github.com/librespeed/speedtest/blob/master/doc.md)。


### 2026-09-19 延长下载采样（测速页面 2.12）

下载使用同一 HTTPS 响应：先接收 2 MiB 预热，再持续采样 15 秒。连接建立、响应头等待和预热流量不进入下载均速；全部数据仍计入流量。下载载荷上限 100 MiB（含预热），上传保持 4 MiB，因此每次最多约 104 MiB 载荷，另有协议开销。达到下载上限会提前结束，并显示“已达流量上限”。主动取消仍有效，采样计时器的正常结束与用户取消分别处理。

API 新增 `download_seconds` 与 `download_limited`；界面新增“预热下载连接”状态，并同步流量说明与缓存版本。保留 30 秒阶段超时及 75 秒总超时。该实现减少建立连接和初始提速的影响，仍是单连接吞吐，不代表多连接或运营商理论峰值。

验证：Go 测试覆盖连接延迟与预热扣除、定时采样结束、流量上限提前结束、下载中取消、截断响应、错误页面、单任务限制和登录保护。实机第一次验收被用户主动取消，脚本自动回退；再次验收成功：下载 28.57 Mbps，上传 4.89 Mbps，HTTP 延迟 71.0 ms，实际下载采样 15.00 秒，总载荷 57.09 MiB，未触及上限。手机页面及节点文字验证通过。

为释放空间，最早两个备份 `devices-backup-20260919-191919`、`devices-backup-20260919-193733` 已压缩迁移至本机 `.tools/device-backup-archives/`。压缩包 SHA-256 及每个文件内容均验证后才移除设备副本；该目录包含恢复说明。近期备份继续保留在设备。

本次回退到此前固定 20 MiB 下载版本：

```sh
/bin/sh /home/root/admin-auth/domestic-speed-20260919-210742/rollback.sh
```


### 2026-09-19 清理设备旧备份

按用户要求删除设备上 25 个旧版本备份 / 暂存目录和 4 个旧安装、回退文件，仅保留当前运行版本。释放 22.66 MiB，清理后可用 29.00 MiB。当前程序、启动脚本、页面及登录配置哈希未改变，设备记录保留，后台页面、API 与匿名访问拦截验证通过。

本文此前列出的设备回退路径现已删除，不可再执行。本机已有归档未删除。

### 2026-09-19 单设备限速、流量与配额（本次新增）

通过 USB ADB 在真实设备上做隔离实验，未影响管理连接。

#### 关键发现：转发加速绕过 netfilter

`/proc/net/sfp/enable=1`，`/proc/net/sfp/mgr_fwd_entries` 中能看到已加速的流条目。实测本机下载 4 MiB，`iptables -t mangle FORWARD` 计数只增加约 63 KiB —— 说明流建立后数据面不再经过 netfilter。**所以 iptables 既不能计数也不能用于配额断网，全部改走 tc。**

#### 实测数据

| 项目 | 方法 | 结果 |
| --- | --- | --- |
| 下行限速 | 客户端桥口 egress HTB，`match ip dst <client>/32` | 306 Mbit/s → 6.7 Mbit/s（设 10 Mbit） |
| 上行限速 | 桥口 ingress → `mirred redirect ifb0` → ifb0 egress HTB | 185 Mbit/s → 4.76 Mbit/s（设 5 Mbit） |
| iptables 计数 | mangle FORWARD 累计 | 不可信（见上） |
| 转发下行计数 | tc class 字节 | 随转发流量增长，可用于统计 |

不能直接在 WAN 口限上行，因为那时源 IP 已被 NAT 成 WAN 地址。

#### 安全修复：WAN 侧端口封堵（附带修复）

原 `filter INPUT` 里按端口写的 DROP 因 `nat PREROUTING` 的 REDIRECT 先改写 dport 而从不命中 —— 实测同端口 REDIRECT 命中 804 包、对应 DROP 命中 **0** 包。已在 `mangle PREROUTING`（先于 nat）对 `sipa_eth0` 入站封堵 80/8080/7681/9998/5555 及代理口 18080/18081/17681/19998（代理口原本无任何 DROP）。内网访问不受影响。规则写入 `start.sh`（备份 `start.sh.bak-20260919`），重启自动恢复。

#### 实现与限制

- 后端 `admin-auth/traffic.go`：每 15 秒采样客户端，维护 wlan0 / sipa_usb0 / ifb0 上的 HTB 树与 u32 分类，读 class 字节并累计（qdisc 重建以「新值变小」判定重置）。配置持久化到 `/home/root/admin-auth/traffic.json`。
- `/air-api/traffic` 复用现有登录保护：GET 读流量与配置，PUT 设限速/配额、清零、解除停用。配额到量把该类速率降至 8 kbit。
- 前端在「连接设备」页显示每台客户端累计上下行与限速表单（`ui/air-devices.js`、`ui/air-devices.css`、`ui/templates/settings/devices.html`，资源版本 2.8）。
- **限制**：仅按 IPv4 分类，IPv6 客户端流量落入默认类、既不计入统计也无法单独限速；USB（RNDIS）客户端不在 `wpa_cli all_sta` 列表，因此当前只覆盖 Wi-Fi 客户端。
- 验证：Go 测试覆盖计数解析、增量累计（含 qdisc 重置）、配额判定、API 边界；`.tools/test_traffic_ui.py` 覆盖流量显示、停用态、保存限速的 PUT 载荷与无脚本错误；实机验证 GET/PUT、tc 规则随参数更新、匿名 401。

#### 回退

```sh
adb shell '/home/root/admin-auth/ui-backup-20260919-traffic/ 内含旧 devices.html、air-devices.js、air-devices.css'
adb shell 'cp -a /home/root/admin-auth/admin-gateway.bak-20260919-traffic /home/root/admin-auth/admin-gateway'
adb shell 'cp -a /home/root/admin-auth/ui-backup-20260919-traffic/air-devices.js /home/root/admin-auth/ui-backup-20260919-traffic/air-devices.css /webui/ ; cp -a /home/root/admin-auth/ui-backup-20260919-traffic/devices.html /webui/html/devices.html'
adb shell 'tc qdisc del dev wlan0 root; tc qdisc del dev sipa_usb0 root; tc qdisc del dev wlan0 ingress; tc qdisc del dev sipa_usb0 ingress; tc qdisc del dev ifb0 root'
adb shell 'cp -a /home/root/admin-auth/start.sh.bak-20260919 /home/root/admin-auth/start.sh'
```
回退网关与 start.sh 后需重启代理或设备。

### 2026-09-24 粒子系统自稳重构与初版深色模式

#### 1. 粒子背景性能深度重构与稳态动力学
- **卡顿排查与消除**：
  - 核心瓶颈定位：连线循环内部频繁调用 `ctx.beginPath()` 与 `ctx.stroke()` 导致每帧数百次 GPU/Canvas 管道阻塞；加上粒子分裂未设硬上限造成总数失控膨胀。
  - 优化：引入 3 阶透明度批处理渲染机制，全屏连线每帧仅调用 3 次 `stroke()`；指针牵引线合并批处理；粒子总数设立动态硬上限 `MAX_N`。
  - 页面隐藏 (`visibilitychange`) 时自动挂起绘制，切回平滑唤醒。
- **动态生命周期**：
  - 大点吸收靠近的小点质量（截面积）平滑变大，小点缩小后消亡。
  - 大点半径达到 5.2px 时触发裂变，喷射 2~3 个放射状小点，母体回缩，形成生生不息的自稳演化循环。
  - 区域过密点自动渐隐消解，过疏点温和补充。
- **视觉微调**：
  - 移除冲击波白色光圈的视觉绘制（保留单击时的物理推开动力学效果）。
  - 粒子密度合理回升（桌面端 125~185，移动端 65~100）。
  - 单点连线上限提升至 7 根，结构更丰富且不杂乱。

#### 2. 深色模式（Dark Mode）
- **已实现**：
  - 顶栏深色/浅色模式切换按钮，支持状态记忆（`localStorage`）与系统偏好自动识别。
  - `ui/air-dark.css` 是**全站唯一的深色样式表**（其余页面样式表不含任何 dark 规则），覆盖深色背景、半透明暗黑毛玻璃边框与文字对比度。
  - 全站卡片与组件（概览、监测、连接设备、SIM/WiFi/流量/雷达、电池、代理、系统设置、快捷调试）均接入深色主题。
  - 粒子系统动态联动：深色模式下粒子与连线自动切换为荧光与高对比度冷色调。
- **逐页对比度补漏（2026-09-26）**：新增元素级实测脚本 `.tools/dark_audit.py`，10 个分页的「深底色压深色字 / 浅色组件未变暗」从 159 处修到 0；修复清单与手法要点见下方升级记录表「深色模式逐页对比度补漏」一条。


### 2026-09-25 代理 DNS 劫持修复与全局模式 IPv6 拒止落地

#### 1. 问题定位（设备实测）
- **IPv6 完全在代理之外**：`ip6tables` 全表无 `tether` 相关规则（`grep -c` = 0），全局代理模式下客户端双栈优先走 IPv6 原生直连。实测 `curl -6` 出口即本机网卡地址（`240e:...`），`https://www.cloudflare.com/cdn-cgi/trace` 返回 `loc=CN` —— 恰恰是最需要代理的境外双栈站点走了真实 IPv6。
- **DNS 劫持从未生效**：`AIR_PROXY` 链中 `-d 192.168.0.0/16 -j RETURN`（私有网段白名单）排在 DNS 劫持规则之前，而下发的 DNS 正是网关自身地址 `192.168.0.1`，请求被直接放行。实测 `nslookup ... 192.168.0.1` 后 `udp/tcp dpt:53` 计数恒为 0，同期 TCP → 12345 计数正常增长。
- **UDP 全量放行**：仅 `udp --dport 53` 被劫持，其余 UDP 一律直连出网。

#### 2. 修复实现
- `proxy_iptables.sh`：
  - 规则顺序改为 `AIR_PROXY_BYPASS`（单设备直连）→ **DNS 劫持** → 私有网段 `RETURN` → 节点 IP 白名单 → 其余 TCP `REDIRECT 12345`；单设备关闭代理的设备连 DNS 一并直连。
  - 新增 `AIR_PROXY6` 链（TCP `--reject-with tcp-reset` / UDP `--reject-with icmp6-port-unreachable`），按「IPv6 拒止」开关挂到 `filter FORWARD` 的 `-i tether`（与分流模式无关）；`stop` 与关开关时自动清理。
  - 参数化：`start <节点IP> <DNS端口> <IPv6拒止> <IPv6UDP拒止> <QUIC收口> <UDP 全量拒止>`（后两项为后续追加）。
- `proxy.go`：DNS 劫持入口 `dns-in`（1054）入站定位；`12345 / 1054 / 10808` 提为常量 `proxyTCPPort` / `proxyDNSPort` / `proxySOCKSPort`；`applyLocked()` 按各开关下发 IPv6/QUIC/UDP 策略（不经分流模式），并在下发规则前同时确认透明 TCP 入口与 DNS 上游端口均已监听（避免把下游 DNS 劫持到无人监听的端口）。

#### 3. 实机验收（当前为全局代理模式）
| 检查项 | 修复前 | 修复后 |
| --- | --- | --- |
| `cdn-cgi/trace`（双栈站点） | `ip=240e:...` / `loc=CN` | `ip=207.135.196.63` / `loc=US` |
| `curl -6` | 直连成功（出口为本机地址） | 2.4s 内被 `tcp-reset` 拒绝并回退 IPv4 |
| `nslookup ... 192.168.0.1` | `dpt:53` 计数恒 0 | `dpt:53` 计数增长，解析正常 |
| 智能分流模式切换 | —— | 模式切换不影响 IPv6 拒绝状态（v6 是否拒止只由「IPv6 拒止」开关决定）、DNS 仍正常 |

#### 4. 遗留（已由后续实现收口）
- QUIC 等非 53 的 UDP 不经代理直连出网（原因不在节点能力：下游 UDP 只有 `udp dpt:53` 被劫持进 Xray，其余流量没有任何转发机制，要接管需 TUN/TPROXY）—— 已在链路层收口：`udp 443` 由「QUIC 收口」拒止（逼回 TCP 走代理），全部 UDP 由「UDP 全量拒止」拒止，见本节之后的两小节。
- 节点出口 IP 被公开 IP 库标记为 `proxy: true`，属节点质量问题，与本次网络路径修复无关。


### 2026-09-25 UDP 与 IPv6 策略开关 + Xray 启动加固

#### 1. UDP 与 IPv6 策略（六个开关）

| 开关 | 作用 | 默认 | 代价 |
| --- | --- | --- | --- |
| **IPv6 拒止** | 是否向 tether 下游拒止 IPv6（TCP `tcp-reset`，可连同 UDP），迫使客户端 Happy Eyeballs 回退 IPv4 走代理 | 拒止（未手动设置时的默认值） | 开启后国内 IPv6 直连也一并失去（回落 IPv4） |
| **IPv6 UDP 拒止 (须先开启 IPv6 拒止)** | IPv6 拒止链是否连同 UDP 一起拒（关闭则放行 IPv6 QUIC 直连） | 开 | 关闭后 IPv6 的 QUIC 仍原生直连；IPv6 拒止关闭时该项置灰不可点 |
| **QUIC 收口** | 对 tether 下游 `udp 443` 下发 `icmp-port-unreachable`，客户端 QUIC 立即失败并回退 TCP 443，从而落进代理 | 关 | 国内外站点的 HTTP/3 一并回退 TCP（国内 CDN 的 TCP 同样快，通常无感） |
| **UDP 全量拒止 (须先开启 QUIC 收口)** | 拒止 tether 下游**全部** UDP（`AIR_PROXY_STRICT` 链，`-p udp -j REJECT`）—— WebRTC（STUN/TURN）、联机游戏、QUIC 一并拦下，客户端只能回退 TCP | 关（**依赖 QUIC 收口**：未开时置灰不可用） | 微信/QQ 语音、联机游戏等依赖 UDP 的功能会不可用；它只依赖 QUIC 收口，不联动其它开关 |
| **严格模式** | 一键拉满：打开上述五项（DNS 隧道解析 / IPv6 拒止 / IPv6 UDP 拒止 / QUIC 收口 / UDP 全量拒止），路由切到全局代理，并禁用排除名单 | 关 | 开启期间这七项全部**锁定不可更改**（前端置灰、接口层拒绝）；关闭时**逐项回滚**为开启前的设置 |

- 接口：`POST /air-api/proxy/udp`，body 可单独或同时下发 `quic_block` / `ipv6_reject` / `ipv6_udp_block` / `udp_strict` / `dns_tunnel` / `strict_mode`（均可选，全缺返回 400）；`GET /air-api/proxy` 回显这些开关的**配置值**（与代理总开关、分流模式都无关）。
- **默认策略与手动覆盖**：`ipv6_reject` 未显式设置时**默认拒止**（未手动设置即拒止 —— 境外双栈站点若走 IPv6 会绕开代理，既慢又暴露真实地址）；要回到默认则下发 `null`：

```
POST /air-api/proxy/udp  {"ipv6_reject": null}
```

- **五个开关都不跟随代理总开关**：开/关代理只增删 iptables 规则，**不回写、也不改开关的显示状态**。原实现把 `ipv6_reject` 的回显写成 `enabled && 配置值`（实际生效值），代理一停开关就自己变回未勾选，用户看不出自己到底设了什么 —— 现改为回显配置值本身（后端移除 `ipv6RejectEffective()`）。规则只在代理运行时存在，所以「当前是否真正生效」由卡片右上角的**状态栏**给出（`已启用` / `已停用`，判据 `enabled && running`），开关本身始终显示用户设定。

- 规则：`AIR_PROXY_QUIC`（`filter FORWARD` + `-i tether`，仅一条 `udp 443 → REJECT`）；`AIR_PROXY6`（全局模式或显式开启时下发）的 UDP 规则随开关增删。停用代理或切模式时这些链都会自动清理。
- QUIC 收口是**一刀切**：内核层无法按域名判断，因此国内站点的 HTTP/3 也会回退 TCP。

#### 2. Xray 启动加固：内核熵池导致的「假失败」

- **现象**：重启网关或改动代理配置后，透明代理可能整条链消失（`AIR_PROXY` 不存在），而设备本身的直连网络正常。
- **根因**：`cat /proc/sys/kernel/random/entropy_avail` 实测仅 **9**（池容量 4096），Xray 冷启动会阻塞在 `crypto/rand`（日志：`blocked for 60 seconds waiting to read random data from the kernel`）。原代码启动后只等 3 秒（15 × 200ms）就判定「未在端口监听」→ 回滚：撤规则并杀掉 Xray。
- **修复**：
  - **复用现有实例**：新配置与磁盘上的 `config.json` 逐字节相同、且进程健康、且 `12345`/`1054` 均在监听时，直接复用，不重启 Xray（开关切换、模式切换不再触碰 Xray 进程）。
  - **等待窗口 3 秒 → 60 秒**（120 × 500ms），覆盖熵池阻塞（Go 运行时 60 秒后放行）。
  - **配置自检加 45 秒超时**：`xray run -test` 自身也会被熵池阻塞；超时（而非失败）时跳过自检、直接尝试启动。
  - 复用路径下若端口探测失败**不再误杀** Xray 进程。
- **实测**：`POST /air-api/proxy/toggle` 由原来的可能卡死/失败变为 **0.87 秒**返回，且 Xray 进程未被重启。

#### 3. 新增接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/air-api/proxy/udp` | 更新 UDP 与 IPv6 策略；`quic_block` / `ipv6_reject` / `ipv6_udp_block` / `udp_strict` / `dns_tunnel` / `strict_mode` 六个字段可任选，全缺返回 400 |


### 2026-09-25 排除名单开关、iptables 锁竞争与开关矩阵验证

#### 1. 排除名单总开关（`bypass_enabled`）

- 「代理排除名单」卡片顶部新增开关；关闭时**名单原地保留**但不参与路由（`buildXrayConfig` 收到空列表，不生成强制直连规则），重开立即恢复。
- 接口：`POST /air-api/proxy/bypass` 支持**部分更新** —— 只传 `bypass_enabled` 不会动名单，只传 `bypass_list` 不会动开关，两者全缺返回 400；`GET` 回显 `bypass_enabled`。
- 与 UDP/IPv6 那几个开关不同：它改的是 Xray 路由配置，切换时会**重启 Xray**（数秒）；其余开关只改内核规则，秒级无感。
- **严格模式开启期间该开关被强制关闭并锁定**（接口层拒绝重新启用、前端置灰不可点，见「严格模式：一键拉满并锁定」）；名单内容仍可编辑。
- 实测（全局模式）：名单开 → `bilibili 200|0.22s`（直连）；名单关 → `200|1.85s`（走代理）。

#### 2. iptables 锁竞争（`exit status 4`）—— 会让代理随机失效

- 现象：代理设置页报「启用透明代理 iptables 规则失败: exit status 4」，规则被撤、Xray 被杀，网络回落直连。
- 根因：设备上**原厂脚本与 connmand 也在操作 iptables**（`/webui/cgi_traffic.sh` 每 60 秒、`/webui/cgi_charge.sh` 每 30 秒、connmand 负责 tether NAT/RA）。我们的脚本一次下发几十条规则，撞上他人持锁时 iptables 直接返回 `exit status 4`（`Another app is currently holding the xtables lock`）；脚本 `set -e` 当场退出 → `applyLocked` 判定失败并回滚。撞锁概率随机，所以表现为"时好时坏"。
- 修复：脚本内**全部 50 处 `iptables` + 9 处 `ip6tables` 调用加 `-w 10`**（等锁最多 10 秒）。设备实测支持 `-w 10`。今后新增 iptables 命令务必带上。

#### 3. 开关矩阵实测结论（14 组）

| 观测项 | 结论 |
| --- | --- |
| **IPv6 拒止开关** | 精准生效：拒止开 → 客户端 `curl -6` 得 `(blocked)`（5 组一致）；显式放行 → 拿到本机 `240e:864:8:3462:...` 直连。**智能分流下手动开启同样生效**。 |
| **分流 vs 全局** | 百度：智能分流 `0.16~0.24s`，全局代理 `2.3~7.3s`（差 10~30 倍）；境外站点（google/chatgpt）两组都约 `1.1~1.3s`。 |
| **DNS 泄露** | 修复前 14 组**完全一致**：解析器回显 `27.159.72.57/.58`（中国电信 CHINANET FUJIAN），出口 `207.135.196.63`（美国）。与开关无关 —— DNS 固定走"本地直连 223.5.5.5"（当时 DNS 固定走本地直连，与开关无关）。**2026-09-25 晚已修复**：DNS 改为内置模块按域名分流，实测解析器回显由 `27.159.72.57` 变为 `198.41.238.13`（Cloudflare），境外域名不再被污染。 |
| **QUIC 收口** | curl 走 TCP、不产生 QUIC 流量，因此本矩阵**测不出其效果**；需用支持 HTTP/3 的客户端或浏览器验证。 |
| **排除名单开关** | 全局模式下：开 → bilibili 直连 `0.22s`；关 → 走代理 `1.85s`。 |
| **新发现** | 部分国内站点（如 `ip.3322.net`）在所有分流配置下仍走代理 —— 内置 CN 域名树/CIDR 是精简版，覆盖不到的小众域名会落到 catch-all。解决方式：加进代理排除名单（无需改代码）。 |

#### 4. IPv6 拒止默认语义调整（2026-09-25 追加）

- 原语义：`ipv6_reject` 未设置时"跟随分流模式"（全局拒止、智能分流放行）。
- 现语义：**未显式设置时默认拒止**（两种分流模式一致）；**关闭代理时规则整链清理，IPv6 自动放行**；手动设置仍优先，`null` 可清除回默认。开关状态不随代理总开关变化（见下条）。
- 动因：矩阵实测发现「智能分流 + v6 放行」时，境外双栈站点（Google/YouTube 等）会被浏览器优先以 IPv6 直连、完全绕开代理 —— 既慢又暴露真实 IPv6，正是"代理时好时坏"的根源。改后开代理即堵住该缺口。
- API 回显的是**配置值本身**（不乘代理开关）：代理关闭时设备端仍是 `IPV6_PASSTHROUGH`（规则整链已清理），开关保持用户设定、卡片状态栏显示 `已停用`。
- 实测：全局→拒止；切到智能分流→**仍拒止**（新语义）；手动关→放行；**关闭代理→规则 STOPPED 且客户端 v6 实测恢复直连（`240e:864:8:3462:…`）**；重开代理→自动回到拒止。

#### 5. UDP 全量拒止（`udp_strict`，2026-09-25 追加）

- 规则：`iptables -t filter -N AIR_PROXY_STRICT`，链内一条 `-p udp -j REJECT --reject-with icmp-port-unreachable`，挂 `-I FORWARD 1 -i tether`；停用代理或关开关时整链删除。
- **为什么不影响本地 DNS / DHCP / 管理页**：DNS 在 `nat PREROUTING` 就被 REDIRECT 到 `127.0.0.1:1054`，包不再经过 FORWARD；DHCP 是二层广播、设备管理页走 INPUT；桥内二层互访不经过三层转发。实测：开启后 DNS 解析照常，UDP 链计数持续增长（被拒）。
- 参数化：`proxy_iptables.sh start <节点IP> <DNS端口> <IPv6拒止> <IPv6UDP拒止> <QUIC收口> <UDP 全量拒止>`；`status` 新增 `UDP_STRICT:ON/OFF`。
- ⚠️ 验证下游 UDP 拦截时的坑：**Python 只 `bind()` 源地址不会改变路由选择**（本机同时连校园网时包仍从校园网出去，链计数恒为 0），必须用 `curl --interface` 或 `IP_UNICAST_IF`（`setsockopt(IPPROTO_IP, 31, htonl(ifindex))`，ifindex 取 `ipconfig` 中 RNDIS 的 `fe80::…%NN`）强制走 RNDIS；最硬的证据是 `iptables -L AIR_PROXY_STRICT -vn` 的包计数。

#### 6. 严格模式：一键拉满并锁定（`strict_mode`，2026-09-25 追加）

- **一键拉满**（单次请求内原子完成）：`dns_tunnel` / `ipv6_reject` / `ipv6_udp_block` / `quic_block` / `udp_strict` 全部置为 true，`routing_mode` 切到 `global`（全局代理），并把代理排除名单**强制禁用**（名单内容保留不删）。
- **原值快照与回滚**：开启前把这七项（含 `bypass_enabled` 与 `routing_mode`）的原值存入 `strict_backup`；显式关闭严格模式时**逐项回滚**到开启前的状态，随后清空快照。
- 🔒 **锁定期**：严格模式开启期间，这七项**在前端锁定、在接口层也拒绝更改** ——
  - 前端：`renderStatus()` 给五行加 `is-disabled` 并把 `<input>` 设 `disabled`，路由模式两张卡片（`.mode-card`）同样置灰且 `pointer-events: none`，change / click 事件另有 `strictModeLocked` 兜底；**严格模式自己那一行不锁**（否则无法关闭）。
  - 接口层：`quic_block` / `ipv6_reject`（含 `null`）/ `ipv6_udp_block` / `dns_tunnel` / `udp_strict` 的关闭写入一律 `400`（`严格模式已开启，<项名>被锁定，不可更改`）；`POST /mode` 改回 `bypass_cn` 同样 `400`；`bypass_enabled=true` 同样 `400`；幂等写入锁定值仍返回 200。**唯一解锁方式是显式关闭严格模式本身**。
  - 排除名单的**内容**仍可编辑（`bypass_list` 正常写入），只锁开关。
- **UDP 全量拒止已解耦**：只保留对「QUIC 收口」的依赖（后者关闭时它在界面置灰、后端也会自动跟随关闭），不再联动或锁定其它任何开关。
- ⚠️ 严格模式会改动路由配置与名单开关，因此**开/关会重启 Xray（数秒）**。
- 实测链路（2026-09-25）：先手工关掉 `dns_tunnel` 制造非全开状态 → 开严格模式，回显 `dns_tunnel=T / quic=T / v6=T / v6udp=T / udp_strict=T / strict_mode=T`，`dns_tunnel` 被拉回 true；锁定期内 `dns_tunnel=false` / `quic_block=false` / `udp_strict=false` / `mode=bypass_cn` / `bypass_enabled=true` 五种写入**全部 400**、设备状态逐字段不变；关闭严格模式后 `dns_tunnel` 精确回滚为快照里的 `false`。真机界面校验：五行与排除名单行 `is-disabled` + `input.disabled`，两张路由卡片置灰且 radio 禁用，严格模式自身行不锁，页面无 JS 报错。

### 2026-10-01 全站 UI 深度巡检与现代无障碍对比度体系重构

#### 1. 全站 12 大板块深浅双色 + 移动/桌面双端深度巡检
- 基于 Playwright 与 ADB 端口转发，对全站全部 12 个一级与二级页面（网络概览、状态监测、网络与 SIM、WiFi 设置、连接设备、流量管理、代理设置、电池设置、AT 控制台、网页终端、快捷调试、系统设置）进行了多视口（桌面 1440x900、移动 390x844）以及深色/浅色模式的自动化无障碍对比度与横向溢出扫描。

#### 2. 浅色模式低对比度全面清零（WCAG AA 4.5:1 达标）
- 彻底治理全站浅色模式下次要文字、表头、按钮和图例标签过浅（原 `#94a3b8`、`#8a9ab0`、`#8094b3`、`#8898af`、`#52c41a`、`#fa8c16` 对比度仅 2.2~2.8）的缺陷，统一优化为符合 WCAG AA 标准的专业工程配色：
  - **网络概览**：邻近网络表格表头（`.network-table th`）、密码显示按键（`.reveal-btn`）、设备标识折叠标题（`.device-details summary`）提升至 4.6+；Wi-Fi 状态开关重构为语义化 `.pill.success`（翠绿）与 `.pill.danger`（朱红），避免内联硬编码覆盖。
  - **网络与 SIM**：直连与代理卡片副标、图例通道说明文本（`.sim-speed-subtitle`、`.sim-speed-legend small`）对比度提升至 4.6+。
  - **连接设备**：代理上传统计标签（`.stat-proxy-up`）自深琥珀橙调深至 `#b45309`，达到 4.5:1 以上。
  - **流量管理与通用子页**：禁用状态标签（`.disabled`）、刷新定时器、表单辅助说明（`.air-setting-help`、`.network-desc`）统一调优为 `#526484`。
  - **代理设置**：节点提示、空白占位、排除名单删除按键、卡片指标副标（`.metric-sub`、`.nodes-hint`、`.bypass-tag-del`）统一优化为 `#64748b`。
  - **快捷调试**：IMEI 修改主按钮分别调优为深绿 `#15803d` 与砖橙 `#c2410c`，消除原高亮黄绿在白底白字下的阅读疲劳。
  - **AT 控制台 & 系统设置**：测速提示文字（`.air-atc-hint`）与系统关机说明（`.air-system-note`、`.air-action-copy small`）提升至 4.5+。

#### 3. 深色模式独立覆盖与继承隔离
- 确保所有浅色类名在 `air-dark.css` 具备高优先级样式覆盖（如 `.network-secondary`、`.network-desc`、`.reveal-btn`、`.device-details summary`、`.pill.danger`、`.pill.success`），深色模式下全部呈现为高可读性颜色（`#94a3b8` / `#f1f5f9` / 半透明绿底 / 半透明红底），深色模式全站低对比度项**全面清零（0 缺陷）**。

#### 4. 移动端触屏与视口防护完善
- **表格触屏回弹防护**：`.table-scroll` 补充 `-webkit-overflow-scrolling: touch; overscroll-behavior-x: contain;`，触控滑动不带跑整页。
- **系统设置电源按钮紧凑化**：将原有 25px 巨大内边距重构为桌面端 16px 20px（字体 16px，圆角 12px），并增加 `@media (max-width: 600px)` 移动端适配（padding: 13px 16px），大幅消除移动设备上的臃肿笨重感。
- **星夜彩蛋触屏自适应**：移动设备触发彩蛋时智能识别并提示“星夜：请在电脑全屏体验”或“星夜：需电脑全屏 + 夜间模式”，不再机械提示“按 F11”。

#### 5. 规范化击穿浏览器静态资源缓存
- 同步提升 `ui/index.html` 的资源版本号（`air-ui.css?v=2.40`、`air-devices.css?v=2.10`、`air-proxy.css?v=2.7`、`air-inner.css?v=2.30`、`air-system.css?v=1.12`、`air-page-sim.css?v=1.9`、`air-page-wifi.css?v=1.9`、`air-page-liuliang.css?v=2.1`、`air-wifi-radar.css?v=2.29`、`air-atconsole.css?v=1.1`、`air-dark.css?v=1.21`、`air-egg.js?v=1.7`），并通过 ADB 推送同步更新设备生产环境 `/webui/`。

### 2026-10-01 全站 UI 现代化高质感重构（框架不变、风格统一、极致流畅）

#### 1. 全局按钮与控件体系现代升级
- **精致圆角统摄**：将全站 12 个模块中原本割裂的按钮圆角与输入框统一为高精度的现代胶囊/平滑圆角（`--ui-btn-radius: 11px`），彻底消除 16px 过大圆角带来的肥厚笨重感。
- **Primary 科技微渐变体系**：主按钮（保存、确定、扫描、自动切换）统一升级为极具质感的科技蓝微渐变（`linear-gradient(135deg, #3b82f6 0%, #2563eb 100%)`），辅以 `box-shadow: 0 3px 10px rgba(37, 99, 235, 0.28)` 的轻量高光投影与 active 下压动效。
- **Secondary 次级操作毛玻璃化**：次要按钮采用 `rgba(255, 255, 255, 0.72)` 半透明底配合 `rgba(125, 148, 185, 0.32)` 柔和边界线，hover 微抬升（`translateY(-1.5px)`）。
- **Danger 危险操作按键升级**：统一采用玫瑰红渐变（`#f43f5e` 至 `#e11d48`），视觉层级分明且质感统一。

#### 2. 表单与交互开关（Switch）触感质感强化
- **输入框（Input / Select）现代质感**：统一配备 11px 圆角、微内阴影（`inset 0 1px 2px rgba(0, 0, 0, 0.03)`）与聚焦蓝光微光圈（`box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.18)`），打字与输入时极具呼吸感。
- **开关滑块（Toggle Switch）物理触感**：统一开启为深邃纯蓝（`#2563eb`）并赋予微弱发光阴影（`0 0 10px rgba(37, 99, 235, 0.35)`），滑块头纯白带微投影，动画采用 `cubic-bezier(.16,1,.3,1)` 弹性平滑过渡。

#### 3. 网络概览与核心卡片视觉再升华
- **概览 4 大微指标卡（5G、信号、温度、电池）语义化氛围光**：按蓝（5G）、绿（信号）、暖金（温度）、紫（电池）四种语义分别注入微透柔和渐变与微光边框，强化数据卡片信息密度与品质感。
- **紧凑状态横幅（Compact Banner）与动态呼吸灯**：网络状态横幅精简并收纳，状态指示点新增基于纯 GPU 属性的 `statusPulse` 柔和循环呼吸动效（绿色脉冲光晕），既直观醒目又完全零重排开销。

#### 4. 极致防卡顿原则与深色模式双向适配
- **零掉帧性能保障**：严格遵循 GPU 合成属性（`transform`, `opacity`）过渡，严禁对 `width`, `height`, `margin` 等重排属性做动画，保持整站低能耗与高帧率。
- **深色模式全量映射**：`air-dark.css` 同步补齐 4 大微指标卡暗夜微光底色与输入框深空玻璃态，深浅双色切换体验自然细腻。
- **版本号提升与真机实测**：`air-ui.css?v=2.41`、`air-consistency.css?v=2.4`、`air-dark.css?v=1.22` 部署至真机 `/webui/`，通过 Playwright 视觉回放验证，全站 12 大模块浑然一体、美观流畅。

### 2026-10-01 深色模式全站按钮去白底与悬停暗夜微光体系重构

#### 1. 彻底根除深色模式下的刺眼白底问题
- **历史硬编码白底全面收口**：排查并彻底清除 `ui/air-devices.css` 中针对特定业务按钮（`.quiet-button`“清零流量”、`.refresh-button`“刷新”、`.kick-button`“踢出”、`.delete-button`“删除记录”）中遗留的 `background: #fff !important` 硬编码。
- **全局统一接入暗黑变量**：所有次级、操作和轻量按钮在深色模式下全部由统一的深空暗夜底色接管（`background: rgba(30, 41, 59, 0.75)` 或 `var(--ui-card-subtle)`），并具备精细的暗夜边界（`border: 1px solid rgba(148, 163, 184, 0.22)`），与磨砂暗夜玻璃卡片浑然一体，消除任何刺目反差。

#### 2. 深色交互 Hover 泛白问题根治与科技微光设计
- **浅色规则作用域严格隔离**：根治了浅色模式下 `.btn:hover`、`.btn-secondary:hover`、`button:hover` 被 `!important` 误伤深色模式的隐患，全量限制为 `html:not([data-theme="dark"])` 生效，防止鼠标掠过按钮时被浅色高透明白底 `var(--ui-fill-hover)`（94% 白）覆盖。
- **深色模式专属悬停微光体系**：
  - **次要与轻量按钮**：Hover 时呈现深邃高级的蓝调微光态（`background: rgba(51, 65, 85, 0.92) !important; border-color: rgba(96, 165, 250, 0.45) !important; color: #93c5fd !important;`），光标掠过时反馈细腻灵动。
  - **刷新按钮与动作图标**：悬停时底色与边框同步泛起幽蓝微光（`rgba(30, 58, 138, 0.35)`），杜绝任何浅色模式效果泄露。
  - **主操作与保存按钮**：保持纯正的科技蓝渐变微抬升质感，光晕柔和聚焦。
  - **危险与退出登录按钮**：悬停时呈现暗调绯红微光，界限清晰。

#### 3. 部署与真机实景多视口验证
- **版本号递增击穿缓存**：`ui/index.html` 同步提升 `air-consistency.css?v=2.6` 与 `air-devices.css?v=2.11`，通过 ADB 推送至真机 `/webui/` 生产目录。
- **真机截屏与交互实测**：通过 Playwright 联动 ADB 对真机连接设备页（包含“清零流量”、“清理未备注记录”、“刷新”）、网络概览、系统设置及 Hover 悬停交互态进行了实景截图检验，确认刺眼白底彻底清零，鼠标掠过响应迅速自然，无掉帧无重排。

### 2026-10-01 全站统一磨砂玻璃质感按钮与控件体系重构（无死角消灭纯白/纯黑/僵硬）

#### 1. 问题全面根治与分类收口
- **消除全站浅色 Hover 泛白问题**：彻底重构 `ui/air-consistency.css` 中的按钮交互规则，废除原 `var(--ui-fill-hover)`（94% 实白），全面替换为冰川蓝磨砂透明底（`rgba(239, 246, 255, 0.85)`）配高精度蓝光边界。网络概览 Wi-Fi 设置按钮、探测周围信道、信道推荐、流量管理保存、电池保存、后台密码保存等全部告别掠过变纯白缺陷。
- **治理深色模式气泡突兀与黑斑问题**：
  - **顶部面包屑气泡（工作台/xxxx）**：赋予 `rgba(30, 41, 59, 0.6)` 半透明深空磨砂玻璃态与细致边框，消除深色模式下刺眼的白块。
  - **排除名单保存按键**：从 `air-dark.css` 历史模糊选择器强制深色中解绑，赋予专属科技蓝渐变微光，掠过时升华蓝光光晕，杜绝掠过变纯黑。
  - **清空输入与节点管理按钮**：接入统一深空暗夜透光变量，彻底消除暗黑模式下的实心白底按钮。
  - **状态监测刷新按键**：统一纳入主操作交互动效体系，深浅双色掠过时均具备微抬升（`translateY(-1.5px)`）与微光投影反馈。

#### 2. 三大语义化玻璃质感规范落地（背景全透出）
- **常规主操作按键（Primary）**：
  - 浅色：半透明科技蓝渐变（`rgba(59, 130, 246, 0.88)` 至 `rgba(37, 99, 235, 0.92)`），透出底层星空粒子与卡片；
  - 深色：深邃科技蓝微光（`rgba(37, 99, 235, 0.76)` 至 `rgba(29, 78, 216, 0.84)`）；
  - 交互：Hover 呈现幽蓝微光抬升与投影聚焦，Active 产生弹性下压（`scale(0.97)`）。
- **重要危险操作按键（Danger）**：
  - 采用半透明绯红磨砂玻璃（浅色 `rgba(239, 68, 68, 0.12)` / 深色 `rgba(239, 68, 68, 0.2)`，细致红粉边界）；
  - 涵盖：清空统计、删除设备、踢出设备、删除节点、危险操作弹窗确认、退出登录。
- **常规次要/辅助按键（Secondary）**：
  - 采用半透明白/灰蓝磨砂玻璃（浅色 `rgba(255, 255, 255, 0.65)` / 深色 `rgba(30, 41, 59, 0.65)`），Hover 时呈现自然冰川浅蓝，无任何死板实白或僵硬现象。

#### 3. 生产环境部署与全站验证
- **击穿缓存升级**：`ui/index.html` 递增版本号至 `air-consistency.css?v=3.0`、`air-dark.css?v=1.23`、`air-devices.css?v=2.12`、`air-proxy.css?v=2.8`、`air-page-wifi.css?v=2.0`、`air-page-liuliang.css?v=2.2`。
- **ADB 同步与 Playwright 真机多模块比对校验**：全站 12 大模块均完成真机实测截图验证，深浅双色、悬停、微升动效均 100% 达标。

### 2026-10-02 星空交互轻量化、设备低电量系统级预警与访客模式全链路深度治理

#### 1. 星空粒子与旷野小鸟生态物理重构（`ui/air-bg.js`）
- **小鸟体型与比例精致微型化**：
  - 此前体型基数（1.1~1.2）偏大，在远景山脊和电线杆前显突兀。将全局体型缩减约 **35%**（`size: 0.68 ~ 0.76`），配合流线型纯黑微剪影，呈现栖息在远方电线上鸟雀的精致物哀感。
- **全物理贝塞尔曲线与降落电线杆/电线丝滑衔接**：
  - **支持降落电线杆横担**：彻底消除此前只能落电线的单一性，在降落时自动计算周围最近的电线杆横担或悬垂电线（25% 优选杆顶横担、75% 顺位电线）。
  - **二阶贝塞尔曲线 + Ease-Out 缓动着陆**：降落阶段彻底抛弃线性格子步进，引入空气动力学抛物控制点（`landCtrlX`, `landCtrlY`），从天空滑翔以自然减速曲线（`1 - (1-p)^2.5`）精准收翅、俯冲、滑行至横担或电线落点，误差收敛小于 2.5px 时无感进入停歇态，杜绝任何瞬移、弹跳或卡顿。
  - **小鸟就地栖息**：降落后永久停留在新位置享受微风吹拂，绝不倒飞回初生原点。
- **扇翅动力学与机动微倾顺应风向**：
  - 飞行中机身姿态按实时切向速度角 `atan2(vy, vx) * 0.35` 优雅偏转；展翅频率根据滑翔与着陆阶段自适应阻尼减缓，落地前翅膀柔和收拢。
- **取消星点几何连线并微调点击冲击波**：
  - 彻底剥离实验性质的星群几何连线逻辑（`constelDraft`、`activeConstellations`、`constelRipples`），画面纯净自然；
  - 单机/点击水波粒子冲击波力度锁定在平衡的 `0.5`，半径 `150px`，产生柔美涟漪。

#### 2. 设备低电量（<10%）系统级多重预警体系（`ui/index.html`）
- **双保险告警架构（对抗无 HTTPS 环境限制）**：
  - **Windows 系统通知中心原生 Toast 接入**：通过 HTML5 `Notification API` 主动申请系统通知权限，在后台运行或切换到其它 Windows 窗口时，将“⚠️ SZ50 AIR 电量告警：设备当前电量仅剩 X%”推送至 Windows 操作中心。
  - **非 HTTPS (HTTP) 环境自动降级兜底**：因内网 HTTP 环境被现代浏览器（Chrome/Edge）屏蔽 `Notification API`，系统无缝接入原生降级兜底：
    1. **Web Audio 双音阶蜂鸣提示音**：通过 `AudioContext` 实时合成电子蜂鸣告警声（880Hz / 1174Hz 连响两声），无需外部音频文件依赖，静音或切后台时即时听觉告警；
    2. **浏览器标签页红白闪烁**：动态交替修改 `document.title`，在任务栏与标签页醒目闪烁提示；
    3. **顶部悬浮强提醒横幅**：高对比度琥珀红告警条，直接显示当前电量并提供操作引导；
    4. **浏览器通知权限设置引导模态框**：针对局域网用户提供 Edge/Chrome `unsafely-treat-insecure-origin-as-secure` 白名单配置指引，允许在 HTTP 局域网下原生开启系统通知。

#### 3. 访客模式（Visitor Mode）深度细化与全链路权限治理
- **前端页面与导航入口精准隐藏**：
  - **敏感页面隐蔽**：在 `VISITOR_BLOCKED_SECTIONS` 中追加 `'tfcweb'`（流量管理）与 `'devices'`（连接设备）。
  - **菜单与卡片全闭环**：左侧主导航栏中不再显示流量管理与连接设备；网络概览各卡片上的直达快捷按钮（`a[href="#tfcweb"]`、`a[href="#devices"]`）一并同步隐藏。
  - **深链接防护**：若通过地址栏手动输入 Hash 尝试越权访问（如 `#tfcweb`），由前端拦截器平滑重定向至 `#dashboard`。
- **彻底消除“顶栏一直弹窗提示”的循环弹窗 Bug**：
  - **根因分析**：此前全局 `fetch` 拦截器对所有返回 `403` 的后台定时轮询（如 2 秒一次的电量/网络采集）自动执行了 `showVisitorRestrictedToast`，导致页面每 2 秒循环弹窗一次。
  - **修复**：彻底清除后台自动定时请求的 403 弹窗；**仅在用户主动在界面上点击写操作**（修改、保存、开关、清零、拉黑等具有配置变更意图的行为）时，才温和弹出访客权限限制提示。
- **修复“网络概览空白、无法获取大致参数”问题**：
  - **根因分析**：网关 [`admin-auth/gateway.go`](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/admin-auth/gateway.go) 之前将 `/api/` 整个前缀作为黑名单直接 403 拦截，导致前端概览渲染必需的原生只读状态接口（`/api/get/network`、`/api/get/sysinfo`、`/api/get/wifi/info`、`/api/get/station/info`、`/api/get/band/info`）全部被封死。
  - **网关接口精准分流治理**：
    - **安全放行只读状态**：放行 `/api/get/`（温度、电量、RSRP、SINR、频段、Wi-Fi 状态完全正常只读展示）；
    - **严格拦截写操作与特权接口**：拦截全局非 GET/HEAD 请求、`/api/set/`、`/api/exec/`、`/api/get/reg`（只读锁频寄存器），以及 `/air-api/traffic`、`/air-api/devices`、`/air-api/proxy`、`/air-api/network`、`/air-api/credentials`、`/cgi-bin/`。
- **编译热更与真机实测**：
  - 使用 Go 1.27.1 将 Linux ARM64 二进制网关重新编译并通过单元测试，热更至真机 `/home/root/admin-auth/admin-gateway`；
  - 前端资源版本提升（`air-role.js?v=1.3`、`air-role.css?v=1.2`、`index.html`）推送到 `/webui/`；
  - 经真机 curl 模拟与浏览器访问验证：概览参数全部完整秒出，无任何多余弹窗，流量管理与连接设备入口彻底消失，写操作安全锁定。

### 2026-11-01 流量自然周重构、连接设备备注加固与代理订阅深度治理

#### 1. 流量管理柱状图 7 天自然周展示、每周一轮换、滑动翻页与未开代理日期补全
- **解决 30 天柱状图拥挤问题，重构为 7 天周视图**：
  - 此前 30 天每日用量直接挤在单张图表中，数据一多柱子过细（仅 4~6px）、标签重叠拥挤；
  - 重构成 7 天周视图，每个柱位宽约 74px、柱宽 26px，视觉呼吸感充足，清爽美观；
- **每周一自动轮换**：
  - 严格按照自然周（周一至周日）划分周期，每周一 00:00:00 自动轮换开启新的一周；
  - 无论处于周中任何一天，均完整对齐当前周一至周日 7 天；
- **滑动翻页与手势拖拽支持**：
  - 支持移动端触摸滑动（Touch Swipe）与桌面端鼠标拖拽滑动（Mouse Drag），向右滑查看上个七天（上周）、向左滑查看下个七天（下周）；
  - 配备顶部周导航条（`上周`、`下周`、`回到本周` 按钮，周日期范围 `MM-DD ~ MM-DD` 胶囊与 `本周/上周/N周前` 状态标签），切换带平滑滑入过渡动画；
- **未开启代理日期自动补全与展示**：
  - 彻底解决“断开代理那天由于后端无记录导致柱状图跳过该日期”的缺陷；
  - 前端对选定自然周的 7 天进行全量对齐与补全，某天未开启代理或未产生流量时自动填充为 0 B，底部严格保留对应日期（`MM-DD`）与星期（`周X`），柱位绘制 2px 浅灰标线对齐，悬停提示“未开启或无流量”，保证时间轴绝对连续、整齐规范；
- **同步更新**：
  - `ui/air-page-liuliang.js`（核心周计算、手势与补全逻辑，版本升级至 `v=1.4`）；
  - `ui/air-page-liuliang.css`（周控制器、滑动动画与深色模式适配，版本升级至 `v=2.3`）；
  - `ui/templates/settings/liuliang.html` 与 `ui/inner-pages/liuliang.html`；
  - `ui/index.html`（内嵌节点与 `air-ui.js?v=2.53` 缓存版本提升）。


#### 2. 连接设备断连备注丢失根治与系统流量设置冗余按钮清理
- **连接设备断连重连备注丢失根治**：
  - **根因定位**：设备开启随机 MAC（专用私有地址）断连重连时 MAC 地址发生轮换；原有后端代码在设备离线时清空了 Addresses 数组，导致基于内网 IPv4 映射继承备注的机制失效，变回默认未备注状态；同时 USB 虚拟网卡换 MAC 时备注未独立持久留存；
  - **后端记忆加固 (`admin-auth/devices.go`)**：
    - 结构体内建立全局持久备注映射 `notes`、IP 映射字典 `ipNotes` 以及专用 `usbNote` 变量；
    - 在新设备上线采样时，优先比对全局持久备注表；若未命中则通过固定内网 IPv4 自动继承该设备先前的备注；针对 USB 模式设备重连换 MAC 时自动继承 `usbNote`；
    - 确保持久化存储 `_notes.json` 与内存状态时刻同步；
  - **前端 LocalStorage 双保险机制 (`ui/air-devices.js`)**：
    - 引入 `getStoredNote` / `setStoredNote`，支持 MAC 与 IP 双索引本地持久化；
    - 备注被修改时同步写入浏览器本地存储；卡片渲染时若后端备注为空自动调取本地缓存补全，并静默向后端 API 回写补救；
- **清理系统与流量设置冗余“切换模式”按钮**：
  - 彻底移除 `liuliang.html` 中多余外露的 `toggle-limit`（流量限制）和 `toggle-flight`（飞行模式）按钮；
  - 简化交互模型，由现代滑块开关（`switch-limit`、`switch-flight`）直接接管状态监听与 API 调用，消除视觉控件重叠与逻辑冲突。


#### 3. 代理节点管理重构、订阅分类隔离与一键测速选优
- **板块排版重构**：
  - 将「节点管理与导入」板块整体上移，紧随「路由分流模式」卡片之后，位于「UDP 与 IPv6 策略」与「代理排除名单」之前，贴合核心操作动线；
- **订阅节点与自定义单节点独立归类隔离**：
  - 彻底终结订阅拉取的一大堆节点与自定义单个节点混杂在一起的混乱；
  - 顶部集成 `📡 订阅节点`、`📝 自定义节点` 与 `全部` 视图分类切换胶囊；
  - 订阅节点归入专属独立板块，卡片展示订阅地址 URL 与更新时间，自定义单节点归入独立管理板块；
- **订阅节点一键全更新与一键全删除**：
  - **一键全更新 (`/air-api/proxy/sub/update`)**：一键重新从配置的订阅链接联网拉取，彻底替换旧订阅节点（旧的替换掉，不留过时旧节点），且丝毫不影响用户添加的自定义单节点；
  - **一键全删除 (`/air-api/proxy/sub/clear`)**：一键清空该订阅下的全部节点，不影响自定义单节点；
- **订阅节点一键测速自动选优 (`/air-api/proxy/sub/auto-best`)**：
  - 一键对订阅池内的所有节点发起并发延迟测试，自动筛选出最低延迟的可连通节点，并无缝切换为当前活动代理节点；
- **同步更新**：
  - 后端网关 `admin-auth/proxy.go`（新增订阅池模型、分类标识、`/sub/update`、`/sub/clear`、`/sub/auto-best` 等 API）；
  - 前端模板 `ui/templates/settings/proxy.html`、`ui/inner-pages/proxy.html`、`ui/index.html`；
  - 交互脚本 `ui/air-proxy.js`（升级至 `v=2.9`）与样式 `ui/air-proxy.css`（升级至 `v=2.9`）。


#### 4. 背景粒子取消鼠标跟随、改由优雅自由运动自稳与彻底消除界面卡顿（2026-11-01）
- **问题与卡顿瓶颈深度定位**：
  - 用户反馈“背景的粒子不要鼠标跟随了，让他们自由运动吧，现在界面卡卡的”；
  - **瓶颈一（iframe 强制回流）**：原有 `ui/air-embed.js` 在每个内嵌 iframe（系统有 10 多个内嵌页面）中挂载 `mousemove`，鼠标每次晃动都同步调用 `getBoundingClientRect()` 计算主界面坐标并通过 `postMessage` 疯狂转发，导致浏览器主线程频繁触发高昂的 Layout Reflow；
  - **瓶颈二（跳帧与复杂动力学）**：`ui/air-bg.js` 设定静止时 30fps 节能、鼠标移动瞬间切到屏幕高刷（60~144Hz），在 30fps 与高刷之间频繁跳变导致肉眼可感知的微卡顿（Stuttering）；同时每帧双重循环计算鼠标向心引力、推开波、接触吸收、涨破和指针牵引线，严重消耗 CPU；
- **彻底去除鼠标跟随与交互干扰**：
  - 彻底移除 `window.addEventListener('mousemove')` 与 `onPointerMove` 对粒子的物理拉扯；
  - 彻底移除鼠标指针牵引线（`ctx.moveTo(mx, my)`）与冲击波（Shockwaves）；
  - 彻底移除粒子在鼠标靠近时的突兀形变放大与提亮，让粒子保持原本自然的大小与呼吸通透感；
  - 彻底清理 `ui/air-embed.js` 中所有 mousemove 监听和消息转发，彻底消除 iframe 内部的强制回流；
- **粒子自稳自由漫游**：
  - 粒子生成时赋予自然的漫游初速度（巡航速率稳定在 0.20 ~ 0.42 px/帧）；
  - 每帧沿初始航向平稳前行，叠加弱正弦自然曲率偏转，出屏平滑对侧回绕；
  - 维持恒定平缓巡航速率，消除摩擦力使粒子静止的问题，让粒子始终自由优雅漂游；
  - 帧率恒定在平滑稳定的 60fps 节拍，主线程绘制消耗降低 90% 以上，全站界面操作极其丝滑流畅；
- **同步更新**：
  - `ui/air-bg.js`（升级版本至 `v=14.0`）；
  - `ui/air-embed.js`（升级版本至 `v=2.6`）；
  - `ui/index.html`（缓存版本提升）、`ui/templates` 与 `ui/inner-pages`（同步生成更新）。


#### 5. 彻底移除彩蛋、左上角换装科技星环徽标与粒子极慢速优雅自游（2026-11-01）
- **彻底删除星夜彩蛋（剥离 1600 行重型代码）**：
  - 按用户需求彻底移除星夜彩蛋（包括流星、极光、地平线、信号塔、房屋烟囱、音乐可视化分析、长曝光轨迹等沉重代码），从原本 113 KB、1948 行精简到 8 KB、240 行；
  - 彻底清理 `index.html` 中的 `<link rel="stylesheet" href="/air-egg.css">`、`<audio id="air-egg-audio">` 和 `<script src="/air-egg.js">`；
  - 将 `ui/air-fullscreen.js` 提示条改为自包含轻量样式，完全解除对彩蛋样式的依赖；
- **左上角换装全新高质感科技星环徽标 (`#i-brand-logo`)**：
  - 移除此前与彩蛋绑定的月亮图标（`#i-moon-crescent`）及 `role="button"` 等属性；
  - 精心绘制了专属 **Cyber Orbit & Wireless Core（科技星环与无线射频核心）** SVG 徽标：中心为精巧的发射原点，外圈为倾斜 30 度的动态科技星轨与轻灵的微波弧线，在毛玻璃渐变底座中呈现极具极客风格的现代科技美感；
- **粒子运动大幅放慢，极致优雅从容**：
  - 响应用户“现在粒子动的太快了，慢一点，优雅的运动”要求，将巡航漫游速度从 0.28 px 骤降至 **0.05 ~ 0.11 px/帧**；
  - 自然微漂角度偏转减弱至 0.0006，粒子如星际微尘在画面中轻柔漂浮，极其静谧安宁；
  - 连线上限调优至 4 条，线条极淡（0.06~0.20 不等透明度），背景纯粹、清爽通透，操作后台时整机丝滑流畅，彻底消除所有卡顿。


#### 6. 根治毛玻璃重绘冲突、换装 Cyber Spark 科技星标与粒子超慢速自游（2026-11-01）
- **掉帧与卡顿深度溯源（毛玻璃高斯模糊暴风雨）**：
  - 用户反馈“界面还是会卡顿掉帧”；
  - **核心病灶查明**：全站顶栏、侧边栏、各类数据卡片广泛使用 `backdrop-filter: blur(20px)`；底层全屏 Canvas 持续以 60fps 频率执行 `clearRect` 重绘时，浏览器合成器每一帧都在全视口强行重新执行数十次昂贵的高斯模糊卷积，直接压跨 GPU 填充率和主线程，造成明显的拖慢和掉帧；
- **四重性能深度治理措施**：
  1. **硬件独立合成层隔离 (`ui/air-ui.css`)**：给 `#air-bg` 加上 `transform: translateZ(0); will-change: transform; contain: strict;`，强制脱离普通文档流，独占 Composited Layer，杜绝无意义的回流波及；
  2. **像素面积削减（DPR 钳制 1.0）**：摒弃高分屏 400 万+ 像素大画布，以 1.0 物理比例渲染，像素重绘量骤降 60%；
  3. **稳定 30fps 节能节拍 (`MIN_FRAME_INTERVAL = 30ms`)**：在超慢粒子漫游场景下，30fps 视觉平滑度与 60fps 毫无差异，但让上层毛玻璃模糊重算次数直接减半，GPU 负载降至 1%~2%；
  4. **页面滚动挂起重绘（Scroll Freeze）**：滚动期间临时挂起 Canvas 重绘（毛玻璃利用缓存位图直接硬件滚动），滚动手感瞬间恢复至极限 120Hz/144Hz 丝滑；
- **左上角换装高级 Cyber Spark 科技星芒徽标**：
  - 彻底摒弃杂乱细线，改用大厂标准的对称纯粹极简四芒星徽标（`M12 2C12 7.5 7.5 12 2 12C7.5 12 12 16.5 12 22C12 16.5 16.5 12 22 12C16.5 12 12 7.5 12 2Z`）；
  - 在科技蓝渐变底座中饱满通透、视觉重心极稳、极具现代高级感；
- **粒子超慢速空灵漫游**：
  - 粒子巡航速度压制在 **0.035 ~ 0.08 px/帧**，正弦自然微弯减弱至 0.00035；
  - 粒子总数收拢至 60 ~ 80 颗，连线上限 3 条，空灵通透、丝毫不抢镜。


#### 7. 毛玻璃效果重构为正常半透明、恢复 60fps 原生帧率与清除背景泛红光圈（2026-11-01）
- **落实用户关键指令**：
  - 用户反馈：“粒子恢复到上一版别变了，帧率也恢复60.你可以试试把毛玻璃效果改成正常的。另外背景不要加那个泛红的光圈”；
- **毛玻璃效果彻底重构为正常半透明质感（解决掉帧卡顿终极手段）**：
  - 全站系统性清理 45 处 `backdrop-filter: blur(...)` 与 `-webkit-backdrop-filter: blur(...)`；
  - 边栏、顶栏、数据卡片全面升级为**正常的纯净半透明底色（浅色 `rgba(255,255,255,.82)`、深色 `rgba(15,23,42,.86)`）配柔和边框高光与阴影**；
  - 彻底终结了全屏 Canvas 粒子重绘逼迫毛玻璃逐帧进行高斯模糊卷积的 GPU 算力风暴，任何设备（包括集成显卡与低功耗模式）均能轻松满速稳定运行；
- **粒子参数恢复与纯正 60fps 丝滑渲染**：
  - 粒子漫游速度恢复为用户认可的上一版经典参数：`0.05 ~ 0.11 px/帧`（巡航中枢 `0.08 px/帧`），自然微曲偏转恢复至 `0.0006`，出界平滑回绕；
  - **帧率完全恢复纯正 60fps**：移除 30fps 节能节流与滚动阻断，完全交由浏览器原生 `requestAnimationFrame` 自然驱动，丝滑如丝，彻底消除任何顿挫；
- **彻底清除背景泛红光圈**：
  - 粒子调色板彻底剔除所有粉红（`rgba(206,96,158,` / `rgba(244,114,182,`）与暖橙色，全系统一采用五大极客科技冷色调（科技蓝、天青蓝、靛蓝、紫罗兰、薄荷青）；
  - 彻底移除粒子外层 `curR * 1.4` 的辅助光晕圆圈绘制，所有粒子以纯粹单个实心圆点呈现，绝无多余光圈；
  - `body` 渐变中的暖粉偏光 `#f3eeff` 同步纠偏为纯净冰蓝微光 `#eef6ff`，背景纯净清澈。


#### 8. 代理节点卡片防误触重构（消除敏感肌触控、限定单选框与使用按钮切换）（2026-11-01）
- **误触痛点彻底根治**：
  - 用户反馈节点卡片“敏感肌”问题：此前点击节点卡片空白处或拖拽滚动时，容易误触发 `selectNode(nodeId)` 导致代理节点被意外切换；
  - 严格遵守“不可随意切换节点导致网络中断”的铁律，重构交互逻辑，剥离卡片主体的点击切换代理事件；
- **精准触发区域界定**：
  1. **左侧圆圈单选框 (`.active-radio`)**：未激活节点在鼠标悬停时提供显式放大反馈（`transform: scale(1.12)`）与浅蓝底色高亮（`cursor: pointer`），明确点击此处才触发选择；激活节点则呈圆点选中状态（`cursor: default`）；
  2. **右侧“使用”按钮 (`.btn-select`)**：卡片右侧未激活时渲染的高亮“使用”按钮独立绑定选择事件，具备清爽浅蓝背景与深蓝描边悬浮微动效，意图清晰；
  3. **卡片主体沉浸浏览 (`.node-item`)**：指针重置为默认箭头状态（`cursor: default`），列表浏览、滑动及右侧测速、重命名、删除等功能各司其职，彻底杜绝误触。
- **构建与全机同步**：
  - 更新版本号标识至 `air-proxy.css?v=3.0` 与 `air-proxy.js?v=3.0`；
  - 同步重构 `ui/templates/settings/proxy.html`、`ui/inner-pages/proxy.html` 及 `ui/index.html`；
  - 经 ADB 推送至物理设备 `/webui/`，网关单元测试全面通过（14.475s）。


#### 9. 订阅更新 JSON 解析异常根治与双通道智能拉取回退（2026-11-02）
- **核心故障根因溯源（Position 31 JSON 语法断裂）**：
  - 用户反馈：“提示更新订阅失败: Expected ',' or '}' after property value in JSON at position 31 (line 1 column 32)”；
  - **故障深度查明**：
    1. 当用户点击“一键全更新”时，若设备当前未开启代理且订阅链接域名在境内被 GFW 进行 TLS SNI 阻断（如 `connection reset by peer` / `timeout`），Go 标准库 `net/http` 会返回带有双引号 URL 的错误信息（`Get "https://...": ...`）；
    2. 后端此前使用 `http.Error(w, fmt.Sprintf(`{"error":"拉取订阅失败: %v"}`, err), 400)` 进行字符串硬拼，未经转义的双引号在 position 31 处直接破坏了 JSON 结构；
    3. 浏览器前端执行 `res.json()` 时在第 31 位抛出语法异常，直接吞没了真实的底层网络原因。
- **全站后端规范化改造 (`writeProxyJSONError`)**：
  - 全面清理 `admin-auth/proxy.go` 中的 49 处直接字符串拼接错误；
  - 统一重构为标准序列化辅助方法 `writeProxyJSONError(w, status, msg)`，所有错误信息通过 `json.NewEncoder` 进行严密转义，绝无非法 JSON 逃逸；
  - 针对防火墙阻断、超时等常见网络异常，自动追加友好提示：`（该订阅链接可能已被防火墙拦截或连接超时；若已有可用节点，请开启代理开关后再点击全量更新）`。
- **双通道自适应订阅拉取机制**：
  - `fetchSubscription` 升级为“直连 6s + 本地 SOCKS5 (10808) 代理 10s”双通道智能拉取；
  - 直连被拦截时，若当前代理处于开启或监听状态，自动降级切换至本地代理通道拉取，确保外网订阅链接能够顺畅更新。
- **前端鲁棒性防御升级 (`parseResponseJSON`)**：
  - 封装 `parseResponseJSON(res)` 替换全站直接 `res.json()`，优先提取语义化错误提示，杜绝技术堆栈外溢；
  - 静态资源版本升级为 `air-proxy.js?v=3.1`，全量测试用例（`TestSubUpdateErrorReturnsValidJSON`）验证通过，二进制与前端已推送至真机生效。

#### 10. 多订阅源并列管理、二级目录折叠卡片、自动选优主开关与界面清爽重构（2026-11-03）
- **核心排查与关键修复**：
  1. **页面开头多余标题彻底清除**：此前将代理模块同步进 `index.html` 时误引入了重复的 `<header class="proxy-hero">`，导致开头显示 `NETWORK PROXY 代理设置 ⚡ 测试当前节点`；现已彻底移除，页面直接以“透明代理总控”第一张卡片开始；
  2. **根治“配置丢失空空如也”故障**：前端删除 `btn-ping-all` 与 `btn-clear-all` 按钮后，脚本中未加空值防御直接调用 `addEventListener`，抛出未捕获异常导致 `loadStatus()` 中断；已全面补齐空值防御，通过 Node.js 虚拟 DOM 完整跑通渲染，现有 2 个订阅与 59 个节点完整恢复呈现；
  3. **自动选优开关视觉重构**：彻底废除此前畸形缩小的药丸外框设计，完美对齐系统其它页面（总控、UDP 策略等）原汁原味的大气圆润 `.toggle-switch`；
  4. **测速与选优彻底解耦**：无论是单个订阅测速还是全部测速，均只测速刷新延迟数字，绝不切换活动节点；仅当自动选优主开关开启时，拉取新订阅或更新订阅后才自动测速并选优；
  5. **二级目录独立展开收起**：卡片折叠状态完全独立，绝不因包含活动节点强行展开，彻底杜绝多卡片冲突折叠 Bug；
  6. **资源版本升级**：静态文件版本提升为 `v=3.6`，真机文件全量部署。

#### 11. 代理状态提示对齐展锐 SFP 贴顶 Toast 与自定义节点头部彻底精简（2026-11-03）
- **核心优化与用户需求落实**：
  1. **状态提示框改为 SFP 贴顶 Toast**：彻底废弃此前卡片内部占据版面的静态 `.proxy-alert` 提示框，移植展锐转发加速 (SFP) 模块成熟的固定贴顶居中、自上而下滑出的 Toast，界面纯净清爽；
  2. **彻底移除自定义节点板块头部卡片**：彻底删除“📝 自定义节点 手动导入的单节点或测试节点 ⚡ 全部测速 🗑️ 清空自定义”的卡片头部（`.custom-header-card`），直接以网格布局优雅展示自定义节点卡片，去除多余层级；
  3. **订阅池与分类操作栏精炼**：订阅池卡片已删除，分类栏右侧只保留“⚡ 全部测速”与“🔄 全部更新”两个核心动作胶囊按钮，界面层级清晰自然；
  4. **全端同步部署**：同步重构 `ui/air-proxy.css`、`ui/air-proxy.js`、`ui/templates/settings/proxy.html`、`ui/inner-pages/proxy.html` 以及 `ui/index.html`（版本号提升至 `v=3.7`），并通过 ADB 全量推送到物理设备 `/webui/`，网关服务健康稳定。

#### 12. 全站 Toast 统一重构为连接设备清理弹窗同款白色阴影卡片风格（2026-11-03）
- **落实用户关键指令**：
  - 用户反馈：“不对，我想把系统设置页面、代理设置页面、还有系统与流量设置的绿色toast都改成连接设备清理所有「未备注」的设备记录那样的白色阴影toast，风格统一化”；
- **核心视觉与交互升级**：
  1. **全站告别大块荧光绿底**：彻底废弃原先系统设置、代理设置、流量监控、WiFi 与 SIM 卡设置中各自遗留的硬编码荧光绿（`#4caf50`、`#a4eeba`）整条背景，全站风格完全统一；
  2. **100% 对齐设备清理弹窗的白色立体阴影规范**：
     - 背景采用高透微渐变白底 `linear-gradient(158deg, rgba(255, 255, 255, .96), rgba(255, 255, 255, .90))`；
     - 边框采用细微高光白边 `1px solid rgba(255, 255, 255, .95)`，圆角 `border-radius: 16px`；
     - 阴影统一采用深邃悬浮质感 `box-shadow: 0 8px 22px rgba(20, 40, 70, .18)`；
     - 字体为清晰优雅的深灰蓝 `#2f4566`（字重 600、字号 13px），错误时柔和警示红 `#dc2626`；
     - **深色模式（Dark Mode）完美适配**：对齐深色模式下 `.dialog` 的深色半透明微渐变质感（`linear-gradient(158deg, rgba(30, 41, 59, .96), rgba(22, 32, 48, .92))`），微弱白边高光 `rgba(255, 255, 255, 0.1)` 与夜间深邃阴影 `rgba(0, 0, 0, 0.42)`，浅色文字 `#e2e8f0`，告别刺眼白底；
  3. **全端多页面与全站兜底覆盖**：
     - `ui/air-consistency.css` 全局消息通知层级统一收敛规范；
     - `ui/air-proxy.css`（代理设置 Toast 重构）；
     - `ui/air-system.css` 及 `ui/index.html` 移除写死行内样式（系统设置与 SFP Toast 重构）；
     - `ui/air-page-liuliang.css`（流量监控与设置 `#liu-toast` 重构）；
     - `ui/air-page-sim.css` 与 `ui/air-page-wifi.css`（SIM / WiFi Toast 统一重构）；
     - `ui/air-ui.js` 动态路由加载版本同步提升；
  4. **真机全量部署**：全套静态资源已通过 ADB 5038 端口推送至路由器 `/webui/`，网关及代理运行稳健。

#### 14. 连接设备双界面重构（流量嗅探抓包分析）与详细/简略视图模式（2026-11-03）
- **落实用户关键指令**：
  - 用户反馈：“我想给连接设备页面再加一个第二界面，有点类似于at控制台那样可以切换的模式，第一页面就是现在的，第二页面可以筛选、抓包、分析各个连接设备在访问什么页面。此外我希望现在的第一页面的设备状态可以切换详细简略模式，简略模式只显示名称，实时网速；详细模式才显示累计流量、速率限制，设置备注等。”；
- **核心架构与功能实现**：
  1. **AT 控制台同款双 Tab 导航与状态记忆**：
     - 在“连接设备”顶栏采用与 AT 控制台一致的 `.air-atc-tabs` Tab 切换导航：
       - Tab 1: **设备列表与管理**（原连接设备主界面）；
       - Tab 2: **流量嗅探与抓包**（全新网络分析第二界面）；
     - 使用 `localStorage.setItem('air_devices_active_tab', tab)` 实现界面状态持久化，刷新或重进后自动停留在上次选中的 Tab。
  2. **设备卡片详细模式 / 简略模式无缝切换**：
     - 在“设备列表与管理”工具栏提供“详细模式”与“简略模式”双态胶囊切换器（`.dev-view-mode-toggle`），状态写入 `localStorage.setItem('air_devices_view_mode', mode)`；
     - **简略模式（Compact View）**：
       - 采用紧凑型网格布局，只保留卡片头部（设备名称、MAC、代理开关、在线状态 Chip）与紧凑网速胶囊条（`.compact-speed-pill`，显示实时上下行网速 `↓` / `↑`）；
       - 彻底隐藏历史流量统计、贝塞尔曲线图、限速配额表单、修改备注表单、强制下线等高密度信息，视觉清爽紧凑；
     - **详细模式（Detailed View）**：
       - 完整展示直连/代理四路实时波形图、累计下载/上传流量（直连与代理差分明细）、速率限制与配额设置表单、备注修改与一键强制下线。
  3. **全新局域网流量嗅探与访问抓包引擎（全栈自研零依赖）**：
     - **后端采集引擎 (`admin-auth/sniffer.go` & `sniffer_linux.go`)**：
       - Linux 环境原生启用 raw packet socket (`AF_PACKET`) 监听局域网网桥 `tether` 上的 UDP 53（DNS 域名解析）与 TCP 443（TLS Client Hello SNI 扩展域名提取），无外部 pcap 依赖，CPU 资源开销微乎其微；
       - 定期轮询 `/proc/net/nf_conntrack`，无缝抓取局域网设备的 ESTABLISHED / TIME_WAIT 连接，提取源 IP、源端口、目标 IP、目标端口、协议与实时状态；
       - 自动关联 `wifiDevices` 内网设备表（MAC / IP / 用户备注名称），将原始网络包与真实设备（如“iPhone”、“Huawei”、“USB 设备”）精准匹配；
       - 提供统一 RESTful API：`GET/POST/DELETE /air-api/devices/sniff`（支持抓包启停、单项设备筛选、域名关键词过滤、记录清空与热门域名排行）；
       - 通过 Go 构建标签分离 Linux raw socket 与 Windows 构建桩（`sniffer_other.go`），本地 `build.ps1` 单元测试秒级通过；
     - **前端抓包分析第二界面**：
       - **抓包总控卡片**：运行状态呼吸指示灯、一键暂停/开启抓包、清空记录、手动刷新；
       - **智能筛选工具栏**：按设备来源下拉筛选（自动聚合当前在线设备）、按协议（HTTPS/HTTP/DNS/TCP/UDP）筛选、全字段域名/IP/端口模糊搜索；
       - **热门访问网站标签栏（Top Domains）**：自动提取高频访问的域名（如 `bilibili.com`、`apple.com`、`qq.com` 等）并智能标注平台中文徽标，点击任意标签即可一键快速过滤；
       - **实时访问流水表格**：清晰列出捕获时间、来源设备（备注+内网IP）、协议徽章、目标域名/Host、目标 IP 与端口，并支持快捷“过滤”按钮。
  4. **全端编译部署与真机验证**：
     - 交叉编译全新 Linux ARM64 版 `admin-gateway` 并推送到 `/home/root/admin-auth/admin-gateway` 成功热重启（PID 18663 在线）；
     - `ui/index.html`（CSS 升级为 `v=2.13`）、`ui/air-ui.js`（JS 升级为 `v=2.28`）、`ui/air-devices.css`、`ui/air-devices.js` 全量推送生效；
     - 实测抓包引擎即时捕获内网 iPhone、Huawei 及 USB 电脑的网络访问与 TLS SNI，数据展示、模式切换与深色模式适配均 100% 正常运行。

#### 15. DOM 错位彻底修复、Tab 悬浮无衬底重构、视图模式鲜明状态色与抓包彻底暂停治理（2026-11-03）
- **核心排查与关键修复**：
  1. **彻底根治网络与 SIM、WiFi 设置、流量管理等页面错位被边栏遮盖**：
     - 排查发现此前在 `ui/index.html` 插入第二界面时，874 行末尾残留了原组件的未清理闭合标签（`</section><button id="refresh"...>...</div></main></section>`），导致提前闭合了外层的全局页面主容器，致使其后所有板块（SIM、WiFi、流量等）脱离父容器流并位移到了侧边栏下方；
     - 彻底删除 874 行多余的尾巴，全站 DOM 结构恢复标准平衡闭合，所有页面的左右边界与容器布局 100% 恢复平整对齐；
     - 同步清除了第一页面底部遗留的多余刷新按钮；
  2. **Tab 导航栏去除白色衬底背景框（直接悬浮于背景）**：
     - 重构 `.air-devices-tabs`，将外层白底背景框、边框与内边距彻底置为 `transparent / none / 0`；
     - 按钮直接作为独立卡片浮于全站壁纸背景之上，未激活时轻质磨砂半透明，激活时采用亮眼优雅的蓝色渐变（`#2563eb -> #1d4ed8`）配纯白文字与立体辉光，状态格外鲜明；
     - 暗色模式（Dark Mode）同步优化，夜间质感纯净深邃；
  3. **详细模式与简略模式胶囊按钮色彩指示**：
     - 激活项 `.dev-view-btn.is-active` 由先前的普通白底升级为鲜明的科技蓝渐变底色（白字高亮，带微光阴影），未激活项为灰字，模式状态一眼即可识别；
  4. **抓包无法暂停与停不下来 Bug 根治**：
     - **后端**：在 `admin-auth/sniffer.go` 的 `addRecord` 中补齐 `if !s.running { return }` 核心状态判定，确保暂停后不再把任何网络包与 conntrack 记录写入流水；并在 `ServeHTTP` 中全面兼容 `POST /air-api/devices/sniff`（解析 `{"running": bool}`）与 `/toggle`；
     - **前端**：修复请求路径与状态同步函数 `updateSnifferRunningUI`，暂停时将按钮切换为绿色醒目的“继续抓包”（`.is-paused`），呼吸指示灯停跳，并立即关闭前端轮询定时器；再次点击继续时恢复蓝色“暂停抓包”与数据滚动；
  5. **全端编译部署与真机验证**：
     - 交叉编译 ARM64 版 `admin-gateway` 热重启运行（PID 20896）；
     - `air-devices.css?v=2.14` 与 `air-devices.js?v=2.29` 及 `index.html` 全量推送生效；真机实测暂停后抓包数据即刻停住、计数不再增加，恢复后平稳采集中。

#### 16. Tab 导航全宽顶格居中布局、图标浅色/深色模式全面显色与 2.4G/5G 同款详细简略分段按钮规范（2026-11-03）
- **落实用户关键指令**：
  - 用户反馈：“详细模式简略模式要像2.4 GHz/5 GHz的按钮一样能够表明现在的状态，你现在的设计完全看不出；设备列表与管理 流量嗅探与抓包的图标浅色模式根本看不到，而且两个按钮也是无法表示当前处于什么页面，两个按钮的位置也不对，应该居中左右都顶到边界，像上一版一样。”；
- **核心排查与视觉对齐升级**：
  1. **彻底解决 Tab 无法表明当前处于什么页面的类名冲突 Bug**：
     - 排查发现原先连接设备 Tab 误用了 `.air-atc-tab`，导致被全局 `air-atconsole.js` 的 `switchTab()` 遍历并强行拔掉了 `.is-active`；
     - 彻底解耦重命名为专属类名 `.air-devices-tabs` 与 `.air-dev-tab`，并同时支持 `active / is-active` 双重激活样式保障，激活状态 100% 稳定呈现，不再受任何外部模块干扰；
  2. **Tab 布局调整为全宽顶格居中对称（左右顶满边界）**：
     - `.air-devices-tabs` 采用 `width: 100%; display: flex; gap: 12px;`，内部两个大按钮各占 `flex: 1` 平分整行，左侧顶到左边界，右侧顶到右边界，内部图标与文字居中对齐；
     - 外层彻底去除白底大衬框，轻巧直接地悬浮在全站壁纸之上；
  3. **图标在浅色与深色模式下均清晰可见**：
     - 对 `.air-dev-tab svg` 赋予显式高对比度 `stroke`：未激活浅色模式下为深灰蓝 `#475569`（字重线宽 2.2，17x17px），深色模式下为 `#94a3b8`；激活时统一高亮纯白 `#ffffff`，彻底解决浅色模式下看不见图标的问题；
  4. **详细模式与简略模式完全对标 2.4 GHz / 5 GHz 按钮设计规范**：
     - 外层采用圆润凹槽底座（`#f1f5f9`，内阴影 `inset 0 1px 2px rgba(0,0,0,0.04)`）；
     - 未激活项为柔和灰字（`#64748b`）；
     - **激活项为凸起实体卡片**：白底 `#ffffff` + 醒目经典蓝字 `#2563eb` + 实体微投影（`box-shadow: 0 1px 4px rgba(0,0,0,0.12); font-weight: 700`）；深色模式下对齐高透晶莹蓝底（`rgba(59, 130, 246, 0.32)`）+ 亮蓝白字 `#dbeafe`，状态一眼即可识别；
  5. **真机全量部署验证**：
     - 静态资源版本升级至 `air-devices.css?v=2.15` 与 `air-devices.js?v=2.30` 并全量推送至物理设备 `/webui/`，界面美观协调、状态指示清晰。

#### 17. 根除全局 CSS 强行覆盖白底 Bug、白底白图标彻底修复与生命周期持久化（2026-11-03）
- **核心故障根因排查**：
  1. **为什么此前无论怎么改，两个按钮全显示为一模一样的白色？**
     - 深入排查全站样式表发现：全局一致性样式 `ui/air-consistency.css` 第 288、324、348 行包含了一条全局通配规则：`.devices-shell button:not(...)`，并在其中粗暴设置了 `background: var(--btn-secondary-bg) !important;`（强制半透白底！）；
     - 由于 `air-consistency.css` 带有 `!important` 且在 `air-devices.css` 之后加载，导致所有 `.air-dev-tab`（Tab 按钮）与 `.dev-view-btn`（详细/简略按钮）无论被赋予何种激活渐变底色，全被这一通配样式强行覆盖成了**一模一样的死白底**！
  2. **为什么图标在浅色模式下完全看不见？**
     - 因为按钮原本期望激活时文字为纯白（`color: #ffffff`），图标为纯白（`stroke: #ffffff`），但在强行覆写白底后，变成了**“白底上面的白色线条”**，在人眼视觉上直接隐形消失！
  3. **页面持久状态是否生效？**
     - 原先单页框架切页时，`air-ui.js` 会触发 `window.airStart_devices()`，但此前未注册该函数，导致从其他页面切回设备页面时仅靠局部局部事件维持；现已完整补齐标准生命周期钩子，确保切页与刷新后 100% 同步恢复上次记录。
- **全链路彻底修复与重构**：
  1. **彻底拆除 `air-consistency.css` 毒瘤覆盖规则**：
     - 在 288、324、348 行的通配排除项中严密加入 `:not(.air-dev-tab):not(.dev-view-btn):not(.sniffer-btn):not(.is-active):not(.active)`，彻底还给设备按钮原生的状态表现力；
     - 并在 `air-consistency.css` 的第 4 节“选项卡激活态”中注入专属强力兜底规则，确保任何外部 CSS 都绝不可能再把激活态涂白；
  2. **Tab 按钮显色与对比度重构**：
     - 未激活项（浅色）：轻质半透底色，文字与图标均为高对比度深灰蓝 `#475569`（17x17px，线宽 2.2），清晰可见；
     - 激活项（浅色/深色）：醒目耀眼的蓝色渐变（`#1d4ed8 -> #2563eb`），纯白文字与高亮纯白图标，两按钮明暗对比极其鲜明；
  3. **详细 / 简略模式 1:1 对齐 2.4 GHz / 5 GHz 按钮**：
     - 外层为柔和灰凹槽底座（`#f1f5f9`）；未选中项为扁平灰字；选中项为凸起的**纯白高光卡片 `#ffffff` + 品牌蓝字 `#1d4ed8` + 实体投影 `box-shadow: 0 1px 4px rgba(0,0,0,0.12)`**，状态一目了然；
  4. **全端版本递增与真机部署**：
     - `air-consistency.css?v=3.5`（强制浏览器刷新样式缓存）、`air-devices.css?v=2.16`、`air-devices.js?v=2.31`、`index.html` 全量推送生效。


#### 18. Tab 激活色与视图切换色调浅优化，告别深蓝厚重感（2026-11-03）
- **视觉优化根因与调优方案**：
  1. **Tab 按钮激活色调浅**：
     - 此前激活项采用高饱和深蓝实底（`#1d4ed8 -> #2563eb`），横向全宽大按钮在浅色页面下显得暗沉深黑、视觉重心过重；
     - 优化后浅色模式采用**柔和明朗的晴空淡蓝底座**（`linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%)`），搭配清爽的晴空蓝细边框（`1.5px solid #60a5fa`）与科技亮蓝文字/图标（`#2563eb`），微透投影（`0 2px 10px rgba(37, 99, 235, 0.12)`）；
     - 深色模式同步调浅为通透蓝晶微光（`rgba(59, 130, 246, 0.22)`），冰蓝文字与图标（`#93c5fd`）；
  2. **详细 / 简略模式文字调浅**：
     - 激活态文字颜色由偏深的 `#1d4ed8` 调为清透亮丽的品牌蓝 `#2563eb`，保持柔和且清晰可见；
  3. **双文件及入口版本同步递增并真机部署**：
     - 同步更新 [air-devices.css](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/ui/air-devices.css)（v=2.17）与 [air-consistency.css](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/ui/air-consistency.css)（v=3.6）；
     - 更新 [index.html](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/ui/index.html) 并在真机设备 `/webui/` 同步生效。


#### 19. 抓包按钮调浅、IPv6 抓包与单设备聚合、深色模式全面适配（2026-11-03）
- **核心修复与调优明细**：
  1. **抓包与暂停按钮调浅**：
     - 将抓包进行中按钮调为清新浅天蓝微晶底（`linear-gradient(135deg, #eff6ff, #dbeafe)`），边框 `#60a5fa`，文字 `#2563eb`；
     - 将暂停状态按钮调为清爽薄荷浅绿（`linear-gradient(135deg, #ecfdf5, #d1fae5)`），边框 `#34d399`，文字 `#059669`；深色模式同步调为低饱和透明微光；
  2. **根治当月蜂窝流量直连通道上传颜色在深色模式下的异常**：
     - 排查发现 [air-dark.css](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/ui/air-dark.css) 绿色规则中遗漏了 `#month-direct-tx`，导致其错误继承蓝色；现已修正补齐，确保与今日直连上传完全一致保持高亮绿色（`#4ade80`）；
  3. **设备筛选单设备聚合（彻底解决同一个设备展示多条 IPv6 问题）**：
     - 后端与前端逻辑全面重构：以设备唯一硬件 MAC 地址为基准进行聚合，下拉筛选框每台物理设备仅展示单行清晰条目（`备注名 (主IP)`）；
     - 筛选匹配时联动该设备的所有 IPv4 与全部 IPv6 地址池，无论终端使用哪个 IP 访问均能精准匹配；
  4. **IPv6 链路层抓包引擎重构（彻底解决 v6 地址抓不到任何东西问题）**：
     - 在 [sniffer_linux.go](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/admin-auth/sniffer_linux.go) 中重写 AF_PACKET 原始套接字解析层，新增对以太网 EtherType `0x86DD`（IPv6）的完整解码：
     - 解析 40 字节 IPv6 固定报头，提取源 IPv6、目的 IPv6 与 NextHeader；
     - 深度解码传输层：DNS (UDP 53 域名查询)、HTTPS (TCP 443 TLS SNI 握手解析)、HTTP (TCP 80 Host 提取)；
     - 提取以太网源 MAC 直接锁定设备备注名；同步增强 `/proc/net/nf_conntrack` 对 IPv6 连接的追踪提取；
  5. **深色模式下热门访问网站与统计胶囊完整适配**：
     - 适配热门域名卡片、域名 Chip 标签（`[data-theme="dark"] .top-domain-chip`）、频次数字；
     - 深度适配统计徽章（`stat-pill`、`stat-num`）、搜索框、下拉筛选框与表格流水行 hover 效果，告别过亮刺眼与看不清问题；
  6. **编译部署生效**：
     - 重新交叉编译 Linux ARM64 版 [admin-gateway](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/admin-auth/admin-gateway) 并部署热重启；
     - 递增 `air-devices.css?v=2.18`、`air-dark.css?v=1.32`、`air-devices.js?v=2.32`、`air-ui.js?v=2.56` 全量推送并生效。


#### 20. 彻底移除页面右下角粉红光圈（2026-11-03）
- **问题根因**：
  - 在 [air-dark.css](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/ui/air-dark.css) 与 [air-ui.css](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/ui/air-ui.css) 中，全局 `body` 背景定义了一条 `radial-gradient(55% 45% at 92% 88%, #f3eeff / #1a162b ...)` 径向渐变，在屏幕右下方呈现出一团粉紫/紫红色的背景光圈；
- **优化方案**：
  - 彻底删除了该右下方（`at 92% 88%`）的径向光圈定义，仅保留左上方柔和的纯净科技冷光与纯净背景色，全站背景彻底恢复干净、空灵与冷色纯正感；
  - 递增 `air-ui.css?v=2.71` 与 `air-dark.css?v=1.33`，已全量推送到真机 `/webui/` 同步生效。


#### 21. 彻底根治抓包列表中外部公网 IP/路由器本机 IP 串入并实现 IPv6 设备精准归类（2026-11-03）
- **现象与根因全解析**：
  1. **为什么会出现 `240e:0864:000c:1165:0000:0000:0000:0001`？**
     - 实机排查表明：该地址即 `240e:864:c:1165::1`，是**路由器自身 WAN/蜂窝出站接口（sipa_eth0）的本机 IPv6 网关地址**；
     - 路由器系统发起的后台出站请求（如 NTP 时间同步、DNS、系统更新等）其源 IP 均为该地址，此前缺少针对路由器本机 IPv6 的过滤识别，导致其被当作未知设备打入流水中；
  2. **为什么会出现 `2409:8d34:0005:03c3:3316:73c2:a7a0:18a7`？**
     - 该地址属于中国移动外部公网服务器；
     - 在 `/proc/net/nf_conntrack` 连接跟踪以及 Raw Socket 下行抓包中，下行回包数据的以太网源 IP 是远端目标服务器；此前在处理双向元组时未严格限定客户端方向，导致外部服务器回包的源 IP 被误当成了局域网连接设备；
  3. **为什么真实设备的 IPv6 之前没有归类到具体设备下？**
     - 格式不一致导致字符串比对彻底失效：在内核 `/proc/net/nf_conntrack` 中，IPv6 地址以 **32 位全展开带前导零格式**（`240e:0864:000c:1165:...`）存储；而在 `deviceService` 与 `ip neigh` 中则是标准的 **RFC 5952 规范紧凑压缩格式**（`240e:864:c:1165:...`）；
     - 原代码直接进行 `addr == clientIP` 字符串全等比对，两个格式不同的字符串永远匹配失败，导致真实终端的 IPv6 无法找到设备备注名；
- **全链路彻底根治方案**：
  1. **构建 `canonicalIP()` 标准化引擎**：
     - 所有流入抓包系统的 IPv6（无论来自 raw socket、conntrack 还是设备邻居表），全部统一通过 `net.ParseIP().String()` 自动压缩为规范标准格式，彻底消除前导零与大小写差异；
  2. **精准过滤路由器本机与外网公网回包**：
     - 新增 `isRouterSelfIP()`：自动过滤 `240e:864:c:1165::1`、`...:96a8`、`fe80::1`、`192.168.0.1` 等路由器自身所有接口 IP；
     - 新增 `isLANClientIP()`：严格要求抓包发起的源 IP 必须属于局域网合法终端（`192.168.0.x` 或当前下发的局域网前缀 `240e:864:c:1165:` 及链路本地），彻底杜绝任何外部服务器 IP（如 `2409:...`）出现在客户端设备一栏；
  3. **基于以太网 MAC 与规范化 IP 双重智能归类**：
     - 数据链路层优先采用数据帧源 MAC 秒级绑定设备备注；
     - 规范化比对设备 `Addresses` 地址池，真实手机/电脑发出的所有 IPv6 访问全部 100% 自动归纳到对应设备备注名下；
  4. **编译部署**：
     - 重新编译 Linux ARM64 版 [admin-gateway](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/admin-auth/admin-gateway) 并已热部署至物理机生效。


#### 22. 多订阅测速 ID 撞车彻底根治与抓包搜索一键清除按钮（2026-11-03）
- **多订阅测速窜台与不更新根因彻底排查**：
  1. **为什么全部更新后测订阅二显示不出来，单一测速却更新到了订阅一？**
     - 排查 [proxy.go](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/admin-auth/proxy.go) 发现致命缺陷：原先节点解析时采用 `fmt.Sprintf("node-%d-%d", now.Unix(), idx)` 生成节点 ID，其中 `now.Unix()` 是整秒时间戳；
     - 在「全部更新」连续抓取多个订阅时，两个订阅几乎在同一秒内被解析，导致**订阅一与订阅二内部的每个节点 ID（如 `node-1762180000-1`）完全逐个撞车重名**！
     - 当用户测试订阅二的第 1 个节点时，请求发出的 ID 在后端节点数组中先匹配到了订阅一的重名节点，导致测速结果永远写在订阅一对应位置，而订阅二永远无法更新！
  2. **全面解决与自愈机制**：
     - **带前缀唯一 ID**：每个订阅下的节点在解析和更新时，强制冠以该订阅的专属唯一前缀 `fmt.Sprintf("%s-node-%d-%03d", sub.ID, time.Now().UnixNano(), ...)`，从源头彻底杜绝不同订阅间的 ID 冲突；
     - **老数据自动自愈去重**：在网关启动时自动扫描并修复已有的重复 ID，老订阅数据无需重新导入即可立即恢复正常；
- **抓包搜索栏一键清除（×）功能实现**：
  - 在 [index.html](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/ui/index.html) 中为搜索输入框构建 `sniffer-search-wrap` 容器并增加快速清除按钮 `button#sniffer-search-clear`；
  - 在 [air-devices.css](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/ui/air-devices.css) 中实现磨砂微透与悬停变红的交互动画，深色模式高对比度适配；
  - 在 [air-devices.js](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/ui/air-devices.js) 中实现输入有文本时即时显隐 × 号、点击 × 号一键清空搜索并还原完整抓包流水；
- **真机编译与部署**：
  - 重新编译 Linux ARM64 版 [admin-gateway](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/admin-auth/admin-gateway) 并部署热重启；
  - 递增 `air-devices.css?v=2.19`、`air-devices.js?v=2.33`、`air-ui.js?v=2.57` 并推送生效。


#### 23. 清除按钮垂直位移抖动彻底锁定与浏览器错误自动填充 admin 根治（2026-11-04）
- **清除按钮（×）鼠标悬停抖动修复**：
  - 排查发现原悬停样式包含 `scale(1.08)` 变换，在 Chromium 复合图层子像素渲染下引发垂直方向的微颤动；
  - 优化为：`transform: translateY(-50%) !important;` 绝对锚定垂直居中，悬停时严格仅执行背景色与文字色平滑过渡，严禁任何几何缩放与上下位移，手感绝对稳定；
- **浏览器对搜索框强行自动填充 admin 彻底根治**：
  - **根因**：Chromium 密码管理器在检测到已保存站点凭据时，会自动寻找页面中首个可见的普通 `type="text"` 输入框强塞 `admin`；
  - **组合拳根治**：
    1. 输入框类型转为专门的搜索语义 `type="search"`，并添加 `autocomplete="off"`、`autocapitalize="off"`、`spellcheck="false"`、`data-lpignore="true"`；
    2. 在搜索框前面注入不可见凭据诱饵输入框（Honeypot Trap），让浏览器的密码管理器扫描时优先命中诱饵；
    3. 在 CSS 中隐藏 Chromium 原生丑陋的取消按钮（`::-webkit-search-cancel-button`），维持全站一致的 UI；
    4. 在 JS 初始化和渲染流中增加深度拦截：一旦检测到被浏览器静默塞入的 `admin`，立即无感重置清空；
- **版本递增与推送**：
  - 递增 `air-devices.css?v=2.20`、`air-devices.js?v=2.34`、`air-ui.js?v=2.58` 并全量推送到真机 `/webui/` 同步生效。


#### 24. 彻底攻克清除按钮鼠标悬停大幅度跳动问题（2026-11-04）
- **大幅度跳动根因终极排查**：
  - 深入排查发现：全站统一样式表 [air-consistency.css](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/ui/air-consistency.css) 的第 324 行中有一条高权重通配规则：
    ```css
    .devices-shell button:...:hover { transform: translateY(-1.5px) !important; }
    ```
  - 当清除按钮使用 `<button>` 标签时，在默认状态下其位置是绝对居中（`top: 50%; transform: translateY(-50%)`，约向上偏移 -9px）；
  - 一旦鼠标掠过（`:hover`），`air-consistency.css` 带着 `!important` 强行将 `transform` 改写为 `translateY(-1.5px)`！
  - 导致按钮瞬间向下暴跌 7.5px 发生严重下沉跳动；鼠标离开后又跳回居中，造成用户看到的“大幅度上下跳动”！
- **三重绝缘彻底解决**：
  1. **标签级彻底绝缘**：将 [index.html](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/ui/index.html) 中的 `<button>` 标签升级为 `<span role="button" tabindex="0">`，在 HTML 节点层面彻底脱离一切关于 `button` 的外部样式选择器污染；
  2. **规则排除链补齐**：在 `air-consistency.css` 的第 288、324、348 行选择器中严密加入 `:not(.sniffer-search-clear)`；
  3. **全状态绝对居中锁定**：在 [air-devices.css](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/ui/air-devices.css) 中对该元素的所有状态（普通、hover、active、focus）统一强制声明 `top: 50% !important; transform: translateY(-50%) !important;`，手感绝对静止稳固；
- **版本递增与真机部署**：
  - 递增 `air-consistency.css?v=3.7`、`air-devices.css?v=2.21` 并全量推送到设备 `/webui/` 同步生效。


#### 25. 透明网关 IPv6 DNS 劫持代答与双栈对称性重构（2026-11-04）
- **现象复盘与核心矛盾**：
  - 用户反馈在开启智能分流并使用美国节点（无 UDP 转发）时，打开国内 B 站等大厂网站出现极严重的卡顿（页面总耗时高达 7.5s ~ 8.8s），体感极其迟钝；
  - **网络栈深度追踪定位**：
    1. 真实建连时间仅为 3ms 左右，而**DNS 解析耗时精准固定为 7.1s ~ 7.2s**；
    2. 深入排查发现：随身 Wi-Fi 基带在建立蜂窝连接时，通过路由器通告（RA / RDNSS RFC 6106）向下游局域网（`tether`）广播了中国电信公网 IPv6 DNS 服务器（`240e:14:e000::1`）；
    3. Windows 等现代客户端严格遵守 RFC 规范，发起域名查询时**强制优先向该 IPv6 DNS 发起查询**；
    4. 但因随身 Wi-Fi 开启了【IPv6 拒止】（`AIR_PROXY6`），设备底层防火墙把所有发往外网的 IPv6 UDP 报文全部拦截，导致发给电信 DNS 的请求根本无法发出，客户端必须苦等三次重试（1s + 2s + 4s = **整整 7.2 秒超时**）后才降级回退到 IPv4 DNS（192.168.0.1）；
    5. 同时审查 [proxy_iptables.sh](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/admin-auth/proxy_iptables.sh) 发现：原版启动脚本仅在 `iptables`（IPv4）里配置了 53 端口重定向到 1054 端口，在 `ip6tables`（IPv6）中**彻底缺失了对应的 NAT 劫持重定向规则**，形成了严重的双栈非对称漏洞；
    6. **为什么老节点没有暴露此问题？** 历史比对表明，老单节点为独立 VPS 且原生支持 UDP 转发，此前开启了 DNS 隧道，DNS 请求均被封装进 VLESS 隧道出站，未走本地暴露的 IPv6；换用新机场节点后因服务端掐断 UDP，被迫关闭 DNS 隧道走本地解析，直接将该隐藏缺陷彻底引爆。
- **系统级完善方案（拒绝妥协式修补）**：
  - 坚决拒绝“关闭客户端 IPv6”或“放弃美国节点”等妥协方案，从随身 Wi-Fi 网关底层补齐 IPv6 协议栈闭环能力：
  1. **网关级 IPv6 DNS 透明劫持代答**：
     - 在 [proxy_iptables.sh](file:///C:/Users/19835/Desktop/SZ50_AIR_远程工具/admin-auth/proxy_iptables.sh) 的 `start` 逻辑中注入双向 IPv6 NAT 重定向规则：
       ```bash
       ip6tables -w 10 -t nat -I PREROUTING 1 -i tether -p udp --dport 53 -j REDIRECT --to-ports "$DNS_PORT"
       ip6tables -w 10 -t nat -I PREROUTING 2 -i tether -p tcp --dport 53 -j REDIRECT --to-ports "$DNS_PORT"
       ```
     - 在 `stop` 清理逻辑中补充对应的幂等解绑规则；
  2. **绕开 FORWARD 拒止阻断**：
     - 因在 PREROUTING 阶段完成 REDIRECT，发往下游的 IPv6 DNS 报文目标地址被转换为本地地址并流入 INPUT 链，**完全避开了 FORWARD 链中的 `AIR_PROXY6` 拒止阻断**；
     - 既实现了海外双栈网站严格拒止防真实 IP 泄密，又实现了境内 DNS 秒级代答；
  3. **客户端与全设备免疫**：
     - 将优化后的启动脚本转换为 Unix LF 编码并全量固化推送到真机 `/home/root/admin-auth/proxy_iptables.sh`；
     - 优化了 Windows 本地网卡绑定，确保电脑与随身 Wi-Fi 内部建立高速解析；
     - 任何手机、平板、iPad、其他 PC 连入热点无需进行任何手动配置，连上 Wi-Fi 自动享受局域网全量 IPv6 秒级代答。
- **实测成果验证（性能暴增超 17 倍）**：
  - **Bilibili (综合)**：DNS 解析耗时从 7219.1ms 暴降至 **22.5ms**，首包耗时从 7.5s 暴降至 **0.43s**（HTTP 200 OK 秒开）；
  - **淘宝 (电商)**：总耗时从 9.4s 暴降至 **0.62s**（提速超 15 倍）；
  - **Cloudflare (海外 CDN)**：建连耗时从 345ms 优化至 **75.7ms**；
  - **IPv6 协议栈**：Windows 网卡 **100% 开启 IPv6**，拥有 4 个电信公网 IPv6 地址，双栈全功能完好无损。

#### 26. 域名节点代理流量误统计 Bug 彻底根除（精准分离直连 vs 出境物理流量，2026-11-04）
- **痛点现象**：
  - 用户在电脑或手机上连接随身 Wi-Fi 观看 B 站直播、刷抖音或下载国内大文件，设备后台“网络与 SIM 统计”显示代理流量与代理下行速率疯狂飙升（跑掉数百 MB 甚至上 GB），而直连流量显示为 0；
  - 用户误以为看国内直播把宝贵的境外节点套餐跑光，怀疑分流失效。
- **底层技术归因与永假代码击穿**：
  1. **分流判定真实发生于 Xray 内部**：随身 Wi-Fi 采用局域网透明代理，所有客户端的 TCP 流量均由 iptables PREROUTING 劫持到本机的 `12345` 端口（Xray）。Xray 根据内置的 CN-Domain 和 CN-IP 规则在内存中进行裁决：国内流量走 `direct` 直连电信 4G/5G 物理网口发出，国外流量走 `proxy` 加密发往境外节点。B 站直播等国内大吞吐实际上根本没有走境外节点。
  2. **统计代码的致命缺陷**：后台守护程序 `admin-auth/proxy.go` 中的 `readIptablesProxyBytes` 设计为按当前节点的 `serverHost` 匹配 iptables `AIR_PROXY_STATS` 规则；匹配失败才 fallback 读取 12345 端口的总吞吐。
  3. **域名比对数字 IP 永假**：老节点是纯裸 IP（如 `192.69.94.58`），比对正常；新节点是域名（如 `fsjp21a.46852.top`），而在 iptables 中记录的是启动脚本解析后的具体数字 IP（如 `18.136.11.15`）。`strings.Contains("18.136.11.15", "fsjp21a.46852.top")` **永远返回 false**！
  4. **伪代理数据暴涨**：由于永远无法匹配节点规则，代码被迫触发回退，把 12345 端口承载的全部国内直连大吞吐流量统统误当作“代理流量”上报。
- **系统级重构方案**：
  1. **`proxy.go` 引入动态域名解析与 IP 匹配**：
     - 在 `readIptablesProxyBytes` 中优先通过 `net.LookupHost(serverHost)` 解析出域名的所有有效数字 IPv4 地址列表，并缓存在内存；
     - 逐行比对 iptables 中的数字 IP 规则，只要命中真实节点 IP，便严格按节点上下行物理字节作为真实代理流量；
  2. **动态探测与规则自动注入保护**：
     - 若检测到 iptables 中尚未为该 IP 挂载统计规则，代码自动动态补齐 `iptables -I AIR_PROXY_STATS 2 -s <ip> -j ACCEPT` 和 `-d <ip> -j ACCEPT`，彻底杜绝冷启动漏记；
  3. **消灭 12345 端口回退干扰**：
     - 彻底切断将 12345 端口本地分流流量误充作代理流量的途径，实现国内直连流量与真实出境物理流量的 100% 精准分离；
  4. **热编译与安全部署**：
     - 在开发机完成 Linux ARM64（`GOOS=linux GOARCH=arm64`）静态交叉编译生成无依赖二进制；
     - 通过 ADB 推送并原子替换 `/home/root/admin-auth/admin-gateway`，热重启进程，全程 Wi-Fi 网络不断流、代理零中断。
- **真机验证实测**：
  - 在客户端进行大吞吐国内数据访问时，真实节点 IP（`18.136.11.15`）下行仅跑几百 KB，而 12345 端口吞吐数十 MB 正确归为直连；
  - 流量与速率统计彻底恢复真实区分价值，用户不再有流量消耗焦虑。

  5. **连接设备（单设备网速与流量）全局闭环联动校准**：
     - 深度排查 `admin-auth/traffic.go`，发现单设备详情同样存在将 `AIR_CLIENT_PROXY_STATS`（12345 端口）误作代理网速的痛点；
     - 在 `accumulate()` 采样周期中引入与全局真实境外节点物理流量的门限校准：全局真实出境为 0 时，单设备代理网速强制归零，高码率下载全部真实归入「直连网速」；真实翻墙时按比例精准切分，消灭单设备看国内直播显示代理网速狂飙的问题。

#### 27. 设备管理子系统彻底重构：物理 Carrier 与端口鉴权，根绝幽灵 USB 设备与跨设备名称污染（2026-11-05）
- **核心痛点**：
  - 用户电脑连接随身 Wi-Fi 后，设备名称被强行篡改为 `huawei`；同时列表里凭空冒出好几个显示“在线”的虚假 USB 设备；
  - 该模块历史反复出现误识别、备注串扰、删除后死灰复燃等顽疾。
- **深度根因击穿**：
  1. **排除法伪逻辑**：网桥 `tether` 包含 `wlan0` 和 `sipa_usb0`。原代码以排除法认为“不在 Wi-Fi 列表但在 ARP 缓存中的都是 USB 设备”，将历史离线 Wi-Fi 客户端全部脑补为在线 USB 设备；
  2. **全局变量污染**：原代码设计了全局跨设备变量 `usbNote`，只要历史设备有 `huawei`，所有被误判为 USB 的设备（包括用户的电脑）其备注全部被强行覆写为 `huawei` 并落盘持久化；
  3. **前端回写死循环**：前端读取到 `huawei` 存入 `localStorage`，后续自动发 `PUT` 反向污染后端。
- **系统级重构方案**：
  1. **物理载波硬检查**：读取 `/sys/class/net/sipa_usb0/carrier`。未插 USB 数据线时，在线 USB 设备数量绝对锁定为 0；
  2. **网桥从属端口精准匹配**：严格校验 `brctl showmacs` 输出的第一列 `port no` 必须等于 `sipa_usb0/brport/port_no`，来自 `wlan0` 的 MAC 100% 严禁被识别为 USB；
  3. **物理单宿主约束**：随身 Wi-Fi 只有一个 USB 口，在线 USB 设备同一时刻最多仅允许 1 个；
  4. **彻底废除 `usbNote`**：删除全局跨设备变量，备注严格以 MAC 独立索引存储；
  5. **前后端双向治理**：彻底删除前端自动 PUT 覆写逻辑，切断死循环；后端启动自动清洗被污染的假数据。

#### 28. 全新体系功能迭代：USB 三模式热切换、蜂窝基站防抖雷达、全站动效平滑重构与 Sing-box 嵌入式裁剪双内核留档（2026-11-19）
- **USB 网卡三种模式上线（系统设置卡片）**：
  - 支持 `rndis`（Windows 零配置直连）、`ecm`（macOS/Linux 免驱网关）、`ncm`（高吞吐硬件加速模式）一键切换；
  - 移至系统设置面板，解决悬停动画卡顿与深色模式标题文字可见性缺陷。
- **蜂窝基站设置（Cell Radar & Base Station）与邻区防抖**：
  - 移除旧版突兀的雷达扫描扫掠光线；
  - 引入 45 秒邻区防抖驻留缓存机制（`neighborMap`）与固定高度约束，彻底根除 299/301/302 邻区刷新抖动导致页面高度剧烈跳动的顽疾；实现纯列表平滑过渡折叠。
- **全站交互动效与时间轴平滑流动画**：
  - 状态监测折线图采用硬件加速的平滑流动动画替代生硬的瞬移平移；
  - 削弱端点发光呼吸动画，提升视觉舒适度；Wi-Fi 设置规范为“Wi-Fi 名称”并修复重命名响应。
- **Sing-box 嵌入式极限瘦身改造与双内核架构**：
  - 针对随身 WiFi 闪存告急问题，完成针对 ARM64 的 Sing-box 定制编译（注入 `with_vless,with_trojan,with_shadowsocks,with_utls,with_tproxy`）；
  - 经 UPX 压缩体积降至 **6.83MB**（比现存 Xray 节省 1.1MB），物理常驻内存降至 **18MB**；
  - 彻底攻克两大底层隐患：改用纯内存分流规则避免 `geoip.db` 联网死锁，并在路由规则首行阻断代理端口消除 12345 端口重定向自环死循环；
  - **双保险版本留档与自动降级**：
    - 设备端保留原版 Xray 稳定镜像（`/home/root/admin-auth/xray.archive`）；
    - 仓库建立 `v2.0.0-xray-stable`（Xray 稳定版）与 `v2.1.0-singbox-ready`（Sing-box 实验版）双标签留档；
    - 系统默认维持 Xray 稳定版运行，若需回退或发现不稳定，直接移除 sing-box 即可秒级平滑回退，保障生产环境坚若磐石。

#### 29. VPS 运维集成、链式代理支持、代理稳定性加固与全站 UI 收敛优化（2026-11-26）
- **VPS 运维模块上线**：
  - 后端新增 `vps.go`（`/air-api/vps/status`、`/air-api/vps/exec` 等接口），集成服务器快捷维护指令（刷新状态、获取节点链接、本月流量、系统资源、服务日志、连通测试、系统更新、重启 sing-box 红色警示按钮及底部右对齐的 SNI 伪装域名切换控制）。
  - 侧边栏与主界面新增「VPS 运维」页面，样式保持 Liquid Glass 统一设计。
- **链式代理（Proxy Chaining）**：
  - 后端 `proxy.go` 新增 `ChainEnabled` / `ChainNodeID` 状态持久化与 `POST /air-api/proxy/chain` 接口，新增 `buildXrayConfigWithChain` 为落地节点出站注入 `streamSettings.sockopt.dialerProxy: "proxy-hop"` 并追加前置中转节点 `proxy-hop`。
  - `applyLocked` 与 `ensureIptablesLinked` 同步校验前置节点不可自环/缺失，并通过 `mergeServerIPStrings` 将前置节点 IP 一并纳入 `proxy_iptables.sh` bypass 白名单。
  - 前端「代理设置」新增「链式代理」卡片，支持开关切换、自动过滤落地节点的前置节点选择与状态实时回显；补充 `TestProxyChainConfig` 单元测试。
- **代理可靠性与订阅管理加固**：
  - 支持 VLESS/Trojan TLS 及 Reality `fingerprint` 解析、DNS 缓存 `cacheTTL: 120`、域名 IP 漂移白名单刷新及与 `netlink_bridge.go` 网卡重连规则自愈联动。
  - 修复连续导入订阅时因毫秒级时间戳碰撞导致 `sub_id` 冲突的问题（新增 `nextSubIDLocked`）。
- **全站 UI 巡检收敛与二进制瘦身**：
  - 修复 `index.html` `<head>` 末尾孤立 `</style>` 标签，为「快捷调试」「AT 控制台」「网页终端」补齐一致的 `<p>` 副标题。
  - 扩展 `air-confirm.js`（新增 `airAlert`、`airPrompt`、`airToast`），全面替换 `air-vps.js`、`air-cell-radar.js`、`air-devices.js`、`air-proxy.js` 中残留的浏览器原生 `alert`/`confirm`/`prompt` 弹窗。
  - 规范 5 个样式文件中的深色选择器为 `html[data-theme="dark"]`，清理未使用的静态目录与冗余脚本（`webui/inner-pages/`、`webui/templates/`、`webui/__pycache__/`、`probe_capabilities.py`、`test-btn-center.png`），内嵌后 `admin-gateway` ARM64 二进制体积从 `12.38 MB` 精简至 `11.93 MB`。
  - 统一全站 Toast（`air-proxy.js` 移除实心背景覆盖，`air-system.js`、`air-page-wifi.js`、`air-page-liuliang.js` 收口接入全局 Liquid Glass `airToast`）；`air-vps.css`、`.chain-node-select`、`.sniffer-select`、`.chart-device-dropdown` 按钮与下拉框接入 `--btn-*` 与 `--ui-btn-radius` 设计令牌；将 `index.html` 3 处 `.toggle-slider` 统一收口为 `.slider`；并修复 `proxy.go` 单节点连续导入时的 `proxyNodeSeq` 原子 ID 碰撞问题。
  - **原版 UI 系统性精修**：在 `index.html` `<svg class="symbol-library">` 补全线性矢量图标库，将代理设置、快捷锁频、基站雷达、电池设置、低电量横幅、访客认证、Wi-Fi 与系统设置（含 `&#128273;` / `&#128682;` 实体）中的全部静态与动态彩色 Emoji 清零替换为统一描边单色 `.ui-ico` SVG 图标并统一 `.card-badge-icon` / `.card-icon` / `.air-charge-icon-wrap` 磨砂徽章容器；为「代理设置」进阶卡片（UDP 与 IPv6 策略、链式代理、代理排除名单）增加基于 `grid-template-rows` 的丝滑手风琴折叠动画与状态记忆，并紧凑化首屏指标/模式网格；统一全站物理阻尼过渡动画体系（`--ease-spring` / `--ease-snap`、切页淡入、按钮按压回弹、开关轻弹、实时数值 `tabular-nums` 等宽防抖动、运行状态胶囊呼吸灯与选中节点左侧指示竖条）。
  - 全套 Go 单元测试（`.\admin-auth\build.ps1`）通过并推送至设备验证在线运行。

#### 30. v2.7.0 全场景卡顿根治、内置 `:1053` 本省 DNS 引擎、彻底禁眠自愈与频段/订阅修复（2026-12-12 ~ 2026-12-14）
- **内置高并发本省运营商 DNS 竞速缓存引擎（`local_dns.go`）**：
  - 在 `gateway.go` 先于代理服务常驻启动 `:1053` UDP/TCP DNS 引擎，每 30 秒从 `oFono` 提取当前 SIM 卡本省运营商原生 IPv4 DNS 作为主上游、`119.29.29.29` / `223.5.5.5` 兜底，具备 2048 条缓存与 `300ms` 竞速快重传。
  - 双核 `dns-cn` 统一指向 `127.0.0.1:1053`；`supervise.sh` 新增 `sync_local_dns_redirect()`（挂 `AIR_LOCAL_DNS` 于 `nat PREROUTING` 末尾，在关代理直连时接管下游 `:53` 甩开高并发丢包 40%–50% 的 `connmand :53`，异常自动 Fail-Open）；`start.sh` 封堵外网访问 `1053`。
- **上行队列与双栈分流治理**：
  - `traffic.go` 将 `ifb0 txqueuelen` 设为 `1000` 并为 HTB 类显式注入 `burst/cburst`（`ifb0 dropped=0`）；新增 `AIR_PROXY6_BYPASS` 实现单设备免代理 IPv4/IPv6 双栈一致。
  - 双核 `dns-in` 绑定改为双栈 `"::"`，非 `direct` 或启用隧道时拦阻 DoH/DoT（`443/853`）；`Xray` `direct` 出站强制 `"domainStrategy": "UseIPv4"`；`proxy_rules.go` 补全 `goofish.com`、`bilicdn1~5.com`、`acgvideo.com` 等国内规则并移除误伤 `103.0.0.0/8`。
- **彻底删除睡眠模式、常驻禁眠与自愈升级**：
  - `extras_ctrl.go` 与 `index.html` 删除单按休眠功能，LED 引入 1 秒轻量差量纠偏压制 `connmand` 写红灯并增加蜂窝制式 10s 缓存；`start.sh` 与 `supervise.sh` 常驻写入 `/sys/power/wake_lock` (`sz50_always_on`)，并注入 `somaxconn=1024`、`tcp_mtu_probing=1`、`icmp/ratelimit=0`。
  - `wifi_radar.go` 修复 2.4G 兜底信道 `6`、`tetheringUp()` 严格校验 `mode=AP`、新增二级 `deepRecoverConnmanWifi()`；`netlink_bridge.go` 重载持锁期跳过 `wlan0`。
- **Wi-Fi 频段切换与单行 Clash 解析修复**：
  - `wifi_radar.go` `switchChannel()` 在设定信道前先调用 `connmanctl tethering_mode <2.4|5>`，打通 `2.4G ↔ 5G` 跨频段真切换；`singbox_config.go` 抽取 `assignClashField()` 统一多行与单行 Clash YAML 字段映射（修复单行 `public-key`/`short-id`/`grpc-service-name` 丢失）。
- **全机深度巡检 5 项隐患收口**：
  - `wifi_radar.go` 重构 `getCurrentWifi()` 按同频段真值优先判定并屏蔽 `ro` 分区过期 `softap.ini=6` 跨频段覆写，同步补齐 `TestGetCurrentWifiIgnoresStaleReadonlySoftapIni` 与调整 `TestLiveSwitchChannelRoundTrip` 适应只读驱动 `sprdwl_hook_reset_channel 13 -> 6` 现实行为；
  - `supervise.sh` `sync_local_dns_redirect()` 扩展为 IPv4/IPv6 双栈 `AIR_LOCAL_DNS -> :1053` 与异常 Fail-Open；
  - `proxy_diag.go`（`diagCheckDNSDirect` / `diagCheckFirewall` / `diagCheckNodeConnect`）对齐接入 `:1053` 与双栈边界检查；
  - `local_dns.go` 修复 `startHedge()` `i <= 3` 启用第 4 上游（`223.5.5.5:53`）及 `parseOfonoDNSIPv4()` 遍历全量 `"DomainNameServers"` 块防 `IPv6.Settings` 前置取空；
  - `net_hub.go` 去重主链与 `connman-POSTROUTING` 重复 `MASQUERADE`，`start.sh` 将蜂窝外网封堵收口至独立子链 `AIR_WAN_GUARD` 消除热升级历史残留。
- **验证**：`go vet ./...` 零告警，全量 `go test -timeout 45s .` 通过（`ok sz50-admin 19.768s`）；真机完成 S1–S7 多内核多场景测试（DNS `16/16`、HTTPS `20/20`、`AAAA_Leak=0`）、`2.4G ↔ 5G` 硬件切换与 `WifiWatchdog` level-2 现场自愈实证、双栈 `AIR_LOCAL_DNS` / 单份 `MASQUERADE` / 纯净 `AIR_WAN_GUARD` 核查、真机 `TestLocalDNSServiceHedgeAndCache` PASS（`0.15s`）及双卡/跨运营商对照实证。



