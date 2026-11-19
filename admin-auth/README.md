# Admin Auth 目录说明

## 目录职责

```text
admin-auth/
├── src/                  Go 网关源码和 Go 测试
├── scripts/
│   ├── deploy/           ADB 真机部署、验收、回滚脚本
│   ├── diagnostics/      诊断、探测、API 和功能验证脚本
│   └── device/           设备端启动、守护、代理和 CGI 脚本
├── config/               配置模板，不存放真实凭据
├── dist/                 本地构建产物，不提交真实设备运行文件
└── build.ps1             Windows 测试和 Linux ARM64 构建入口
```

## Go 构建与测试

在项目根目录执行：

```powershell
.\admin-auth\build.ps1
```

或直接进入源码目录：

```powershell
Set-Location .\admin-auth\src
$env:GO111MODULE = "off"
go test .
```

构建产物输出到 `admin-auth/dist/admin-gateway`，不会再写回 `src/`。

## 部署脚本

部署脚本位于 `admin-auth/scripts/deploy/`。部署前先核对脚本中的目标二进制：

- 网关二进制：`admin-auth/dist/admin-gateway`
- 代理脚本：`admin-auth/scripts/device/proxy_iptables.sh`
- 启动脚本：`admin-auth/scripts/device/start.sh`

部署脚本不应直接读取或提交设备上的 `credentials.json`、订阅状态或运行时配置。

## 诊断与设备脚本

- `scripts/diagnostics/`：只做读取、探测、验收或可控测试。
- `scripts/device/`：推送到设备后使用的运行脚本。
- `scripts/device/proxy_iptables.sh`、`start.sh`、`supervise.sh` 是运行耦合组，修改后必须同步验证设备端副本。
