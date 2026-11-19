# SZ50_AIR-new Agent Guide

## 项目定位

这是 SZ50-Air 随身 Wi-Fi 的设备端管理后台，目标运行环境是展锐 SC2355/UD710 类嵌入式 Linux（约 209 MB 内存、ARM64）。项目由三部分组成：

- `admin-auth/`：Go 认证网关和设备服务，最终产物为静态 Linux ARM64 二进制 `admin-gateway`。
- `ui/`：无独立前端构建系统的静态 HTML/CSS/JavaScript 页面，通过 `/air-api/*` 调用网关。
- `*.py`、`*.sh`、`*.ps1`、`.tools/`：ADB 检查、部署、回滚、抓包和设备诊断工具；`原始工具/` 保存刷机/原厂资源，不是日常源码目录。

开始修改前，先阅读 [README.md](README.md) 的“运行架构”和“耦合与冲突风险”，遇到设备故障再查 [TROUBLESHOOTING_KNOWLEDGE_BASE.md](TROUBLESHOOTING_KNOWLEDGE_BASE.md)。

## 目录与数据流

- `admin-auth/gateway.go` 负责认证、访客只读权限、反向代理和 `/air-api/*` 分派。
- `admin-auth/proxy.go` 管理 Xray 透明代理、DNS、节点/订阅、网络速率和代理统计。
- `admin-auth/traffic.go` 使用 `tc` 做客户端限速、配额和直连/代理流量统计；不要用 iptables 计数替代 `tc`，SFP 快速转发会绕过部分 netfilter 计数。
- `admin-auth/wifi_radar.go` 以驱动 hook 日志和 `softap.ini` 为 Wi-Fi 信道真值；`wpa_cli`/ConnMan 意图值只能作为回退。
- `admin-auth/devices.go`、`monitor.go`、`charge.go`、`system.go`、`sniffer*.go` 分别处理设备、监控、充电、系统/SFP、抓包功能。
- `ui/templates/` 是可复用页面模板，`ui/inner-pages/` 是页面资源；修改页面时确认入口 HTML、对应 JS/CSS 和版本查询参数一起更新。

## 本地验证

在 Windows PowerShell 中从项目根目录执行：

```powershell
cd admin-auth
.\build.ps1
```

该脚本会先以 `GO111MODULE=off`、`GOOS=windows` 执行 `go test .`，再以 `GOOS=linux`、`GOARCH=arm64`、`CGO_ENABLED=0` 构建静态设备二进制。若本机没有 Go，脚本会优先使用 `.tools/go/bin/go.exe`。

只改 Go 后端时，至少运行：

```powershell
cd admin-auth
$env:GO111MODULE = "off"
go test .
```

修改 Linux 专属抓包或设备命令相关代码时，必须同时检查 `sniffer_linux.go`/`sniffer_other.go` 的构建标签，并优先通过现有测试和设备诊断脚本验证，不能只依赖 Windows 运行结果。

## 修改与部署规则

1. 先保持 API 响应结构、已有 JSON 字段和前端轮询兼容；新增字段优先使用 `omitempty`，不要随意改旧字段语义。
2. 后端共享状态使用现有互斥锁；避免在持锁期间调用外部命令、网络请求或另一个服务的带锁方法。项目曾出现设备列表与流量服务的 AB-BA 交叉死锁。
3. 透明代理端口、iptables/ip6tables 链、DNS 劫持、IPv6/UDP/QUIC 策略是一个整体。修改 `proxy.go` 的端口或策略时，必须同步检查 `proxy_iptables.sh`、统计链和相关测试。
4. 充电有 Go `chargeManager` 与原厂 `cgi_charge.sh` 两套守护；修改阈值时同步检查 `charge_rule.json`、`traffic.ini` 及部署脚本，避免两个守护互相覆盖。
5. `admin-auth/start.sh` 的设备自启副本是 `/etc/rcS.d/S38admin-auth`。凡涉及启动、iptables 重定向或守护逻辑的改动，部署时必须同步这两个文件。
6. 不要把真实密码、设备私钥、订阅 URL 或运行时 JSON 写入源码。使用 `credentials.example.json` 作为格式示例；生产 `credentials.json` 只存在设备上。
7. 不要直接编辑或提交已编译二进制、`.tools/backups/`、抓包文件、截图和原始刷机资源来“修复”源码问题；除非任务明确要求更新对应资源。
8. 部署前先备份设备端二进制和前端文件，使用现有 `deploy_*.py`/`.tools/*.sh` 的原子替换与回滚流程。不要使用未确认 PID 的 `killall`；重启网关前核对 `/proc/$PID/cmdline`。
9. 设备资源有限：避免无界 goroutine、常驻大缓存和高频 fork/exec；保持 `supervise.sh` 的 `GOGC`、`GOMEMLIMIT`、`GOMAXPROCS` 约束，除非有实测依据。

## 功能变更后的验收

- Go 逻辑：运行 `go test .`，并覆盖受影响的认证、访客权限、代理、流量、Wi-Fi 或设备测试。
- 前端：检查桌面/移动布局、深色模式、访客模式隐藏和接口失败提示；不要只检查静态页面能打开。
- 设备相关：确认 `admin-gateway`、`connmand`、Wi-Fi 热点、iptables/ip6tables、tc、Xray 状态，以及 `/air-api/*` 实际响应；网络策略变更还要验证 IPv4、IPv6 DNS、QUIC 回退和国内直连统计。
- 部署失败或服务异常时，优先执行回滚，不要在设备上反复覆盖文件；保留日志和失败响应供定位。

## Git 提交格式

提交前先检查状态、差异和格式：

```powershell
git status --short --branch
git diff --check
git diff --stat
git diff --cached --check
```

提交标题使用 Conventional Commit 中文格式：`feat: ...`、`fix: ...`、`docs: ...`、`test: ...` 或 `refactor: ...`。标题要概括本次完整链路或主要目标，不使用纯文件名。

提交正文使用下面的固定结构：

```text
<一段说明本次补充了什么，以及为什么这样改>

主要改动：

- <按功能模块、数据流或用户价值概括关键改动>;
- <继续列出架构、接口、配置或兼容性改动>;
- <列出测试、脚本、文档或工作流改动>;

验证：

- <实际执行的构建、测试、格式检查或浏览器验证>;
- <通过的具体数量或关键结果>;
- <未执行的验证应明确说明>;

边界：

- <本次未验证的设备、环境或性能项>;
- <未修改或仍保留兼容的原厂模块>;
- <未提交的构建目录、日志、截图、数据库等临时文件>;

Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>
```

编写提交时遵守以下规则：

- 只写真实完成和实际验证的内容，不把“目标”“计划”或“理论可行性”写成已验证结果。
- PC 测试、模拟环境和真实设备实测必须分别标注。
- “验证”使用具体命令、通过数量或关键输出；不要只写“测试通过”。
- “边界”必须说明板端、硬件、网络、稳定性或依赖环境是否尚未验证。
- 不在提交标题或正文中包含真实密码、订阅 URL、设备密钥、私有 IP 或运行时配置数据。
- 不提交二进制产物、抓包文件、截图、日志、缓存、虚拟环境、构建目录或原始备份，除非用户明确要求。
- 多模块改动按功能拆分提交；文档、重构和行为修复不要混入一个无法单独回滚的提交。
- 提交前确认只暂存本次任务涉及的文件；如使用 `git add -A`，先逐项审查未跟踪文件。
- `git diff --check` 和缓存差异检查通过后再提交。
- 已有项目或用户明确要求其他提交格式时，以用户的具体格式为准；否则使用本节格式。

## 新功能开发说明文档

开发任何新的用户可见功能或新的网络/系统能力时，必须同时新增一篇 Markdown 使用说明：

```text
docs/lwj-docs/AI代码开发说明/<功能名称>详细使用说明.md
```

文档必须至少包含：

- 功能说明；
- 已实现、已验证、待实测三部分；
- 架构和数据流；
- 用户操作步骤；
- API 或页面入口；
- 配置与持久化；
- 权限和安全边界；
- 构建与部署；
- 诊断命令；
- 异常与回滚；
- 验收清单；
- 已知限制；
- 不得把测试通过、配置目标或理论能力描述成真实设备实测结果。

只有在功能代码、测试、文档和实际验收边界都明确后才允许标记功能完成。面向使用者的说明应放在 `AI代码开发说明/`，实施计划可放在 `docs/lwj-docs/` 的上层文档中。
