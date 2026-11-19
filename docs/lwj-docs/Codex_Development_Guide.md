# RK3568-Based Edge AI Unmanned Retail System
# Codex 辅助完整开发实施文档

> 中文项目名：基于 RK3568 的边缘 AI 无人零售系统
>
> 英文项目名：RK3568-Based Edge AI Unmanned Retail System
>
> 目标平台：RK3568 + Linux 4.19/Buildroot + Qt 5.15 + OpenCV 4.5.x + RKNN Runtime
>
> 主要语言：C++17、Python、Shell、TypeScript
>
> 构建方式：CMake + RK3568 Buildroot 交叉工具链
>
> 建议周期：单人 14～16 周，另预留 1～2 周硬件与环境问题缓冲
> 文档定位：把项目拆成可由 Codex 辅助完成、可逐步验收、可形成 Git 证据链的工程任务。

---

## 1. 文档目的

本项目不是“让 Codex 一次生成全部代码”，而是由你控制架构、任务边界和验收标准，Codex 负责局部设计、编码、测试、脚本、文档和问题分析。

完整开发闭环固定为：

```text
明确当前小目标
    ↓
Codex 阅读仓库与相关文档
    ↓
Codex 先输出设计方案，不修改代码
    ↓
人工审查模块边界、接口、线程与资源释放
    ↓
Codex 按确认后的设计进行最小范围实现
    ↓
查看 git diff
    ↓
本机编译与单元测试
    ↓
RK3568 板端部署与实机验证
    ↓
异常路径测试
    ↓
记录测试证据和 worklog
    ↓
提交 Git
```

一个步骤只有同时具备“代码、测试、日志、验收记录和 Git 提交”，才算完成。

---

## 2. 项目最终完成定义

系统必须形成如下完整闭环：

```text
USB/MIPI 摄像头
    ↓
V4L2 图像采集
    ↓
OpenCV 预处理
    ↓
RKNN INT8 模型在 RK3568 NPU 推理
    ↓
置信度过滤 + NMS + 坐标还原
    ↓
多帧稳定确认与重复计数抑制
    ↓
商品目录、购物车与交易状态机
    ↓
Qt 本地界面 + ALSA 语音提示
    ↓
SQLite 本地交易持久化
    ↓
Rockchip MPP/GStreamer H.264 编码
    ↓
TCP 控制通道与视频通道
    ↓
FastAPI 后台 + Vue 管理页面
    ↓
断网缓存、自动重连、离线补传、运行监控
```

项目只有满足以下条件才算真正完成：

- 终端程序运行在 RK3568 实机，而不只是 Ubuntu PC。
- 使用实时摄像头，而不只是单张图片或离线视频。
- 模型通过 RKNN Toolkit2 转换并以 INT8 方式运行在 NPU。
- 商品识别能够进入购物车并完成模拟结算。
- 交易数据在 SQLite 中保持主表和明细表一致。
- 本地 UI、AI 推理、编码、网络和音频互不阻塞。
- 后台能查看设备状态、交易记录和实时视频。
- 断网后本地交易仍然可用，恢复网络后自动补传。
- 有功能、AI、网络、性能、稳定性和故障恢复测试报告。
- 所有简历指标均来自实测，而不是估算。

---

## 3. 固定技术方案

### 3.1 RK3568 终端

| 层次 | 固定方案 |
|---|---|
| 操作系统 | 当前 RK3568 Buildroot/Linux 4.19.232 |
| 目标工具链 | `aarch64-buildroot-linux-gnu-gcc/g++ 10.3.0` |
| C++ 标准 | C++17 |
| 构建 | CMake，单独使用 `build-rk3568/` |
| UI | Qt 5.15 Widgets，UI 线程只负责绘制 |
| 摄像头 | V4L2 MMAP 为主，OpenCV 负责颜色转换与图像处理 |
| AI | RKNN Toolkit2 转换，RKNN Runtime 板端推理 |
| 视频编码 | Rockchip MPP 优先，GStreamer 硬编码作为备选 |
| 音频 | ALSA `libasound`，独立播放线程 |
| 数据库 | SQLite3，WAL + 事务 |
| 网络 | POSIX Socket，自定义二进制协议 |
| 日志 | 异步日志、按大小和日期滚动 |
| 自启动 | Buildroot init.d；系统具备 systemd 时再提供 systemd 版本 |

### 3.2 模型开发环境

| 项目 | 方案 |
|---|---|
| 数据集 | 第一版 5～10 类商品，另使用通用 person 类 |
| 标注 | YOLO 格式 |
| 训练 | Ubuntu PC + PyTorch/Ultralytics 或固定训练框架 |
| 导出 | ONNX，固定输入尺寸 |
| 检查 | ONNX Runtime + Netron |
| 转换 | RKNN Toolkit2，目标平台明确设为 RK3568 |
| 量化 | INT8，使用真实终端摄像头代表性图像 |
| 评估 | FP32/ONNX/INT8 RKNN 三方对比 |

### 3.3 后台系统

| 层次 | 方案 |
|---|---|
| 后端 | Python FastAPI |
| 后台数据库 | 开发阶段 SQLite，完整版本可切换 MySQL |
| 前端 | Vue 3 + TypeScript + Element Plus |
| 设备控制 | TCP 长连接，由后端设备接入服务维护 |
| Web API | REST API |
| 实时状态 | WebSocket |
| 视频预览 | 后端接收 H.264，转为浏览器可播放链路 |
| 部署 | Ubuntu 主机，Docker Compose 作为最终交付方式 |

---

## 4. 推荐仓库结构

```text
rk3568-edge-retail/
├── AGENTS.md
├── README.md
├── CHANGELOG.md
├── CMakeLists.txt
├── cmake/
│   ├── toolchain-rk3568.cmake
│   └── options.cmake
├── terminal/
│   ├── CMakeLists.txt
│   ├── include/edge_retail/
│   ├── src/
│   │   ├── app/
│   │   ├── camera/
│   │   ├── ai/
│   │   ├── pipeline/
│   │   ├── product/
│   │   ├── trade/
│   │   ├── storage/
│   │   ├── audio/
│   │   ├── video/
│   │   ├── network/
│   │   ├── monitor/
│   │   ├── config/
│   │   ├── logging/
│   │   └── ui/
│   └── tests/
│       ├── unit/
│       ├── integration/
│       └── performance/
├── tools/
│   ├── camera_test/
│   ├── rknn_test/
│   ├── h264_test/
│   ├── protocol_test/
│   └── mock_server/
├── model/
│   ├── README.md
│   ├── datasets/
│   ├── configs/
│   ├── scripts/
│   │   ├── collect_frames.py
│   │   ├── split_dataset.py
│   │   ├── train.py
│   │   ├── export_onnx.py
│   │   ├── validate_onnx.py
│   │   ├── convert_rknn.py
│   │   └── compare_outputs.py
│   └── artifacts/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── device_gateway/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   ├── tests/
│   ├── requirements.txt
│   └── Dockerfile
├── web/
│   ├── src/
│   ├── tests/
│   ├── package.json
│   └── Dockerfile
├── protocol/
│   ├── device_protocol.md
│   ├── message_types.md
│   └── test_vectors/
├── config/
│   ├── device.json
│   ├── camera.json
│   ├── ai.json
│   ├── video.json
│   ├── server.json
│   └── products.json
├── assets/
│   ├── models/
│   ├── labels/
│   ├── audio/
│   └── images/
├── scripts/
│   ├── configure_pc.sh
│   ├── configure_rk3568.sh
│   ├── build_pc.sh
│   ├── build_rk3568.sh
│   ├── deploy_rk3568.sh
│   ├── run_terminal.sh
│   ├── collect_metrics.sh
│   ├── fault_injection.sh
│   └── package_release.sh
├── deploy/
│   ├── init.d/
│   ├── systemd/
│   ├── docker-compose.yml
│   └── nginx/
├── docs/
│   ├── architecture/
│   ├── design/
│   ├── api/
│   ├── tests/
│   ├── reports/
│   ├── logs/
│   ├── worklog.md
│   ├── bug_review.md
│   └── interview_notes.md
└── releases/
```

### 4.1 主程序规划

第一版只保留一个正式终端可执行程序：

```text
edge_retail_terminal
```

它负责：

- Qt 主线程和界面生命周期；
- 摄像头采集线程；
- RKNN 推理线程；
- 交易状态机；
- SQLite 存储线程；
- H.264 编码线程；
- TCP 控制和视频发送线程；
- ALSA 音频线程；
- 运行指标线程。

每个硬件模块另外提供独立测试程序，先单独跑通后再接入正式程序。这样既能减少早期集成复杂度，也能保留可复现的硬件验证入口。

---

## 5. 你与 Codex 的职责边界

### 5.1 你必须负责

- 确认项目范围和模块边界。
- 确认真实硬件、设备节点、显示方式和工具链路径。
- 审查 Codex 给出的设计是否符合 RK3568 实际环境。
- 审查每次 `git diff`，禁止盲目接受大范围修改。
- 执行交叉编译、板端部署、串口/SSH 调试和硬件测试。
- 判断性能数据是否真实、测试方法是否合理。
- 保存日志、截图、视频和测试结果。
- 能独立讲清楚核心代码和关键问题。

### 5.2 适合交给 Codex 的工作

- 阅读现有仓库并梳理调用关系。
- 生成模块设计文档和接口草案。
- 实现职责清晰的 C++、Python、Shell、FastAPI 和 Vue 小任务。
- 补充 CMake、测试、Mock、部署脚本和文档。
- 根据完整编译日志进行最小修复。
- 根据性能日志定位内存复制、队列积压和慢路径。
- 对当前 diff 做代码审查和测试覆盖分析。

### 5.3 不允许直接交给 Codex 决定的内容

- 在没有板卡资料时猜测 GPIO、摄像头 MIPI、显示屏或编解码器配置。
- 未确认接口前一次性重构整个终端工程。
- 未备份时修改 Buildroot、设备树、系统启动脚本或根文件系统。
- 根据理论值编造推理时延、准确率、码率、内存和稳定性数据。
- 未经审查自动执行可能删除数据、写块设备或覆盖系统文件的命令。
- 把所有业务逻辑堆进 `main.cpp`、Qt Widget 或一个“万能管理器”。

---

## 6. Codex 的仓库级规则：AGENTS.md

在仓库根目录创建 `AGENTS.md`，建议内容如下：

```markdown
# Project Instructions

## Project
This repository implements an RK3568-based edge AI unmanned retail system.
The production target is RK3568 Buildroot Linux 4.19 with Qt 5.15,
OpenCV 4.5.x, RKNN Runtime, ALSA, SQLite and hardware H.264 encoding.

## Core Rules
1. Read the relevant design document before modifying code.
2. Work on only the requested module.
3. Do not make unrelated refactors.
4. Before editing, list the files you expect to change.
5. After editing, list every changed file and explain why.
6. C++ code uses C++17 and CMake.
7. The target compiler is aarch64-buildroot-linux-gnu-g++ 10.3.0.
8. Do not link x86_64 host libraries into RK3568 targets.
9. UI objects may only be accessed from the Qt UI thread.
10. RKNN context may only be accessed by the inference thread.
11. SQLite connections may not be shared across threads.
12. Each thread must support stop, wake-up and join.
13. Each resource must have a deterministic release path.
14. Frame queues are bounded and may drop old frames.
15. Trade, database and synchronization events must not be silently dropped.
16. Paths, ports, thresholds, model files and device nodes must be configurable.
17. main.cpp only assembles modules and controls lifecycle.
18. Every failure path must produce a useful log message and error code.
19. Never fabricate board test results or performance numbers.
20. Do not modify Buildroot, device tree or boot scripts unless explicitly requested.

## Required Validation
For every code task, provide:
- build command;
- unit or minimal test command;
- expected output;
- one abnormal-path test;
- rollback instructions when system files are changed.

## Code Review Rules
Focus on:
- incorrect ownership or lifetime;
- data races and deadlocks;
- blocking operations in UI, capture or network callbacks;
- unbounded queues;
- missing protocol length validation;
- SQLite transaction consistency;
- RKNN preprocessing/postprocessing mismatch;
- frame coordinate mapping errors;
- memory copies in the video hot path;
- incorrect target-library linkage;
- missing cleanup and reconnect logic.
```

还可在子目录放置更具体的 `AGENTS.md`：

- `terminal/AGENTS.md`：C++、线程、资源释放和交叉编译规则；
- `model/AGENTS.md`：数据集、导出、量化和准确率对比规则；
- `backend/AGENTS.md`：API、数据库幂等和设备协议规则；
- `web/AGENTS.md`：TypeScript、页面状态和 API 调用规则。

---

## 7. 每个模块的统一开发闭环

### 7.1 模块设计 Prompt

```text
请先阅读：
- AGENTS.md
- docs/architecture/system_architecture.md
- 与当前模块相关的现有代码和设计文档

当前任务：为【模块名称】编写设计文档，先不要修改代码。

设计文档必须包含：
1. 模块目标；
2. 模块职责；
3. 明确不属于该模块的职责；
4. 输入与输出；
5. 核心数据结构；
6. 对外接口；
7. 对象所有权与数据生命周期；
8. 线程模型和停止顺序；
9. 队列容量与满队列策略；
10. 正常流程；
11. 错误处理和错误码；
12. 资源释放；
13. 日志字段；
14. 配置项；
15. 最小测试；
16. 异常测试；
17. 性能风险；
18. 与其他模块的依赖；
19. 需要新增或修改的文件；
20. 当前仍无法确认的问题。

只输出设计，不写代码，不假设未提供的硬件参数。
```

### 7.2 代码实现 Prompt

```text
设计文档已经人工确认。
请严格按照该设计实现【模块名称】。

要求：
1. 只修改当前模块所必需的文件；
2. 修改前先列出计划修改的文件；
3. 不增加设计外的新功能；
4. 不做无关重构；
5. 保持 C++17 和现有 CMake 风格；
6. 所有线程提供 stop、唤醒和 join；
7. 所有资源具有明确释放路径；
8. 所有失败路径输出模块名、错误码和关键参数；
9. 增加最小单元测试或独立测试程序；
10. 完成后执行可在当前环境执行的构建和测试；
11. 无法执行的板端测试必须明确标记为“待人工在 RK3568 验证”；
12. 最后输出：修改文件、设计对应关系、构建命令、测试命令、预期结果和已知限制。
```

### 7.3 编译错误修复 Prompt

```text
下面是完整编译命令和完整错误日志。
请先定位第一个根因，不要根据后续级联错误大范围修改。

要求：
1. 说明错误属于头文件、类型、链接、ABI、sysroot、CMake 还是运行库问题；
2. 检查目标架构是否为 aarch64；
3. 检查是否错误链接了 x86_64 库；
4. 给出最小修复方案；
5. 只修改与根因直接相关的文件；
6. 不通过删功能、注释代码或关闭整个模块绕过错误；
7. 修改后重新执行原构建命令。

构建命令：
<粘贴命令>

完整日志：
<粘贴日志>
```

### 7.4 板端问题分析 Prompt

```text
这是 RK3568 板端的系统信息、启动命令和完整日志。
请按“现象 -> 证据 -> 可能原因 -> 下一条验证命令”的方式分析。
不要一次给出大量未经验证的修改。

环境：
- Linux 4.19.232 / Buildroot
- Qt 5.15.2
- OpenCV 4.5.5
- aarch64

请重点判断：
1. 动态库或 GLIBCXX 不匹配；
2. Qt eglfs/wayland/linuxfb 平台插件问题；
3. 原系统 launcher/compositor 覆盖界面；
4. 摄像头格式或 buffer 申请失败；
5. RKNN Runtime 与模型版本不匹配；
6. ALSA 设备名或采样参数不匹配；
7. MPP/GStreamer 硬件插件缺失；
8. 文件权限、设备节点和环境变量问题。

系统信息：
<粘贴命令输出>

启动命令：
<粘贴命令>

日志：
<粘贴完整日志>
```

### 7.5 Diff 审查 Prompt

```text
请只审查当前 git diff，不修改代码。

按严重程度输出：
- Blocker：会导致崩溃、数据损坏、安全问题或主流程错误；
- Major：线程、资源、协议、数据库一致性或性能隐患；
- Minor：可维护性、日志和测试问题。

重点检查：
1. 数据竞争、死锁和线程退出；
2. cv::Mat/QImage/视频 buffer 生命周期；
3. 队列是否无界或满时策略错误；
4. UI 线程是否执行阻塞操作；
5. RKNN 输入格式、量化参数、坐标映射和 NMS；
6. SQLite 事务、重复交易和异常中断；
7. TCP 包长、CRC、半包、粘包和重连；
8. 内存复制和热路径性能；
9. 错误日志是否足够定位；
10. 测试是否覆盖正常和异常路径。

每个问题必须给出文件、位置、原因和最小修改建议。
```

---

## 8. 模块完成标准 Definition of Done

每一个步骤完成时都要检查：

```text
[ ] 已有设计文档
[ ] 设计已经人工审查
[ ] 修改范围与设计一致
[ ] PC 或交叉编译通过
[ ] 目标产物经 file 检查为 ARM aarch64
[ ] 最小正常路径通过
[ ] 至少一个异常路径通过
[ ] 板端相关功能已在 RK3568 实测
[ ] 无明显泄漏、死锁和无法退出的问题
[ ] 关键日志可用于定位问题
[ ] 配置未散落硬编码
[ ] 测试输入可复现
[ ] 测试结果已保存
[ ] worklog 已更新
[ ] README/设计/接口文档已按需更新
[ ] git status 干净并已提交
```

禁止把“Codex 已生成代码”视为完成。

---

## 9. 全项目里程碑

| 里程碑 | 核心结果 | 建议时间 |
|---|---|---:|
| M0 环境基线 | 工具链、Qt、OpenCV、RKNN、摄像头、ALSA、SQLite 单项验证 | 第 1 周 |
| M1 视觉最小闭环 | 720P 采集 + Qt 预览 + PC 模型 + 板端 RKNN 推理 | 第 2～4 周 |
| M2 终端业务 MVP | 多线程流水线 + 商品稳定确认 + 购物车 + SQLite + 语音 | 第 5～8 周 |
| M3 远程监控闭环 | H.264 + TCP + 后台设备接入 + Web 视频与交易 | 第 9～11 周 |
| M4 可靠性闭环 | 断线重连、离线补传、配置下发、自启动、监控 | 第 12 周 |
| M5 工程化交付 | 24h 稳定性、性能报告、部署包、演示和简历材料 | 第 13～14 周 |

---

# 10. 详细分步开发计划

## 第 0 步：冻结项目范围并建立 Codex 上下文

### 目标

让 Codex 首先理解项目边界，不直接写代码。

### 任务

- 建立根目录 `AGENTS.md`。
- 创建 `docs/architecture/system_architecture.md`。
- 创建 `docs/project_scope.md`，明确本期和二期功能。
- 创建 `docs/worklog.md` 和 `docs/bug_review.md`。
- 固定正式技术栈和命名。
- 创建 `docs/decisions/`，记录架构决策。

### Codex Prompt

```text
请阅读当前仓库和项目计划，先不要写业务代码。
为“RK3568-Based Edge AI Unmanned Retail System”建立项目上下文文档。

请创建或完善：
1. AGENTS.md；
2. docs/project_scope.md；
3. docs/architecture/system_architecture.md；
4. docs/worklog.md；
5. docs/bug_review.md；
6. docs/decisions/README.md。

必须明确：
- 本期必须完成的闭环；
- 暂不实现的商用支付、复杂多人轨迹和商用防盗；
- RK3568、Qt、OpenCV、RKNN、SQLite、ALSA、H.264、TCP、FastAPI、Vue 的职责；
- 图像帧可以丢旧帧，交易与数据库事件不可静默丢失；
- 所有性能数据必须来自实测。

只建立文档和空目录，不实现功能。
```

### 验收标准

- Codex 能准确描述完整数据流。
- 文档明确区分本期、二期和不做范围。
- 后续新会话只阅读 `AGENTS.md` 和架构文档即可恢复项目上下文。
- Git 产生首个基线提交：`chore: initialize project context and architecture`。

---

## 第 1 步：RK3568 环境与硬件基线审计

### 目标

确认板端真实能力，避免后续由 Codex 根据假设生成无法运行的代码。

### 人工执行命令

```bash
uname -a
cat /proc/cpuinfo | head -n 30
cat /proc/cmdline
cat /etc/os-release 2>/dev/null || true
uname -m

# Qt
qmake -v 2>/dev/null || true
find / -path '*plugins/platforms/libqeglfs.so' 2>/dev/null | head
find / -path '*plugins/platforms/libqwayland*' 2>/dev/null | head

# OpenCV
pkg-config --modversion opencv4 2>/dev/null || true

# 摄像头
ls -l /dev/video* 2>/dev/null
v4l2-ctl --list-devices 2>/dev/null || true
v4l2-ctl -d /dev/video0 --list-formats-ext 2>/dev/null || true

# 显示
ls -l /dev/fb* 2>/dev/null
for f in /sys/class/drm/*/status; do echo "$f: $(cat "$f" 2>/dev/null)"; done
ps | grep -E 'weston|wayland|launcher|surfaceflinger|android' | grep -v grep

# 音频
aplay -l 2>/dev/null || true
cat /proc/asound/cards 2>/dev/null || true

# RKNN / RGA / MPP
find /usr /lib /opt -iname '*rknn*' -o -iname '*rga*' -o -iname '*mpp*' 2>/dev/null | head -n 100

# 系统资源
free -h
df -h
cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null || true
```

### Codex Prompt

```text
请根据我提供的 RK3568 环境命令输出生成 docs/reports/environment_baseline.md。

文档必须包含：
1. 系统、内核和 aarch64 架构；
2. Qt 版本与可用平台插件；
3. OpenCV 版本；
4. 摄像头节点、格式、分辨率和帧率；
5. DRM/fb 显示状态；
6. 可能覆盖 Qt 界面的现有进程；
7. ALSA 声卡和设备；
8. RKNN、RGA、MPP 相关库；
9. 内存、存储和温度；
10. 已确认项、风险项、缺失项；
11. 每个缺失项对应的下一条验证命令。

禁止根据文件名猜测功能可用，必须区分“发现文件”和“已运行验证”。
```

### 交付物

- `docs/reports/environment_baseline.md`
- 原始命令输出：`docs/logs/environment_raw.txt`
- 硬件连接照片或拓扑图

### 验收标准

- 明确使用 Buildroot 工具链而不是 Ubuntu 通用 aarch64 工具链。
- 明确 Qt 实际显示后端和原系统 UI 覆盖问题。
- 明确摄像头可用格式，优先选择 MJPEG 或 YUYV 720P。
- 明确板端是否已有 RKNN Runtime、ALSA、SQLite、MPP/GStreamer 能力。

---

## 第 2 步：固定交叉编译、部署和运行链路

### 目标

形成“一条命令构建、一条命令部署、一条命令运行”的可重复链路。

### 必须使用的原则

- 使用 ATK-DLRK3568 Buildroot 工具链 `aarch64-buildroot-linux-gnu-g++ 10.3.0`。
- 不使用会生成 `GLIBCXX_3.4.29/30` 依赖的错误工具链。
- Qt、OpenCV、SQLite、ALSA、RKNN 头文件和库必须来自同一目标 sysroot。
- PC 版和 RK3568 版使用不同构建目录。

### Codex Prompt

```text
请为当前工程设计并实现 RK3568 交叉编译与部署基础设施。

新增：
- cmake/toolchain-rk3568.cmake
- scripts/build_pc.sh
- scripts/build_rk3568.sh
- scripts/deploy_rk3568.sh
- scripts/run_terminal.sh
- docs/rk3568_build_and_deploy.md

要求：
1. 工具链路径通过环境变量 RK3568_TOOLCHAIN_ROOT 指定；
2. 编译器前缀为 aarch64-buildroot-linux-gnu-；
3. sysroot 由编译器 -print-sysroot 获取，获取失败时明确报错；
4. PC 构建目录为 build-pc，板端构建目录为 build-rk3568；
5. 交叉构建后使用 file 检查产物必须是 ARM aarch64；
6. 可选使用 readelf 检查动态链接器和 NEEDED；
7. 部署目标通过 RK3568_HOST、RK3568_USER、RK3568_DEPLOY_DIR 配置；
8. deploy 脚本复制二进制、配置、模型、标签和音频，不覆盖数据库；
9. 脚本使用 set -euo pipefail；
10. 只创建基础 hello 程序用于验证，不实现业务模块。
```

### 验收命令

```bash
export RK3568_TOOLCHAIN_ROOT=/实际工具链路径
export RK3568_HOST=开发板IP
export RK3568_USER=root
export RK3568_DEPLOY_DIR=/opt/edge_retail

bash scripts/build_rk3568.sh
file build-rk3568/edge_retail_hello
readelf -h build-rk3568/edge_retail_hello | grep -E 'Class|Machine'
bash scripts/deploy_rk3568.sh
ssh ${RK3568_USER}@${RK3568_HOST} "${RK3568_DEPLOY_DIR}/edge_retail_hello"
```

### 验收标准

- `file` 输出为 `ELF 64-bit ... ARM aarch64`。
- 板端运行不出现 `GLIBCXX_xxx not found`。
- 重新拉取仓库后，仅修改环境变量即可重复构建和部署。
- 部署脚本不会删除数据库和日志。

---

## 第 3 步：创建工程骨架和 CMake 目标

### 目标

建立可独立扩展、可单模块测试的工程结构。

### Codex Prompt

```text
请按照 AGENTS.md 和仓库规划创建工程骨架。

要求：
1. 正式程序命名为 edge_retail_terminal；
2. 使用 C++17；
3. 顶层 CMake 提供可选项：
   BUILD_TERMINAL
   BUILD_TESTS
   BUILD_TOOLS
   ENABLE_QT
   ENABLE_RKNN
   ENABLE_MPP
4. 每个模块有独立 CMakeLists.txt；
5. main.cpp 只创建 AppContext 和启动生命周期，不写业务逻辑；
6. 先创建空模块目录和接口占位，不实现功能；
7. 增加 tests/smoke/test_startup.cpp；
8. 支持 PC 最小构建和 RK3568 最小交叉构建；
9. 输出 targets_overview.md，说明每个目标的作用。
```

### 验收标准

- PC 和 RK3568 都能构建最小程序。
- 关闭 Qt、RKNN 或 MPP 选项时仍可构建基础目标。
- 源码不依赖绝对路径。
- `main.cpp` 不超过约 100 行，且只负责组装和生命周期。

---

## 第 4 步：配置、日志、错误码和生命周期基础模块

### 目标

先建立所有模块共同依赖的工程底座。

### 任务

- JSON 配置加载、默认值、范围校验。
- 分模块错误码。
- 异步日志或第一版线程安全日志。
- `AppContext`、启动和停止顺序。
- 信号处理，仅设置停止标志，不在信号处理器里做复杂操作。

### 推荐配置

```text
config/device.json
config/camera.json
config/ai.json
config/video.json
config/server.json
config/products.json
```

### Codex Prompt

```text
请先设计并实现“配置管理、日志、错误码和应用生命周期基础模块”。

要求：
1. 配置加载失败时指出文件、字段和原因；
2. 缺少可选字段使用默认值，缺少必需字段启动失败；
3. 对分辨率、帧率、端口、队列容量、阈值做范围校验；
4. 日志包含时间、级别、线程、模块、错误码和消息；
5. 日志目录和等级可配置；
6. AppContext 按依赖顺序启动模块，按相反顺序停止；
7. SIGINT/SIGTERM 只触发统一 stop；
8. 增加配置单元测试：正常、缺字段、类型错误、越界、文件不存在；
9. 不接入摄像头、RKNN 或 Qt 业务。
```

### 验收标准

- 五类配置异常都能输出明确日志。
- Ctrl+C 后程序在 3 秒内正常退出。
- 日志文件可滚动，或至少具备后续滚动扩展接口。
- 配置中敏感字段不会在日志中原样打印。

---

## 第 5 步：摄像头独立能力测试

### 目标

先用最小程序验证摄像头格式、buffer、帧率和稳定性，不直接接 Qt 或 AI。

### 实施顺序

```text
640×480@15
→ 640×480@30
→ 1280×720@25
→ 目标像素格式
→ 2 小时稳定性
```

### Codex Prompt

```text
请实现 tools/camera_test，使用 V4L2 MMAP 直接采集摄像头。

要求：
1. 支持命令行参数 device、width、height、fps、pixel-format、buffer-count；
2. 默认 buffer-count=4；
3. 查询设备能力并打印实际协商参数；
4. 统计实际 FPS、超时、DQBUF 失败和丢帧；
5. 可选择每 N 帧保存一张图片用于验证；
6. 支持 YUYV 和 MJPEG；
7. 摄像头拔出后输出错误并结束或进入有限次数重试；
8. stop 后 STREAMOFF、munmap 和 close；
9. 不使用 Qt，不调用 RKNN；
10. 给出 640×480 和 720P 测试命令。
```

### 验收标准

- 能打印驱动实际返回的分辨率、格式和帧率。
- 720P 目标配置下实际 FPS 达到摄像头能力范围。
- 连续 2 小时无崩溃、无持续内存增长。
- 摄像头拔出时不出现段错误。
- 若 720P 内存不足，日志能反映 buffer 申请或格式转换失败的位置。

---

## 第 6 步：正式 CameraCapture 模块

### 目标

将摄像头测试代码整理为可供 UI、AI 和编码共享的正式模块。

### 核心数据结构

```cpp
struct VideoFrame {
    uint64_t frame_id;
    uint64_t capture_timestamp_us;
    int width;
    int height;
    PixelFormat format;
    std::shared_ptr<FrameBuffer> buffer;
};
```

### Codex Prompt

```text
请基于已经验收的 camera_test 设计并实现 CameraCapture 模块。

要求：
1. 复用已验证的 V4L2 逻辑，不重新写另一套；
2. 输出 VideoFrame，不直接操作 Qt、RKNN 或编码器；
3. frame_id 单调递增，时间戳使用 monotonic clock；
4. 采集线程只做采集和最小必要转换；
5. 支持向多个消费者发布帧，但禁止每个消费者都无条件深拷贝；
6. 提供 start、stop、join 和状态查询；
7. 断开后按配置重试；
8. 输出 capture_fps、timeout_count、drop_count、reconnect_count；
9. 增加 fake frame source，使 PC 单元测试不依赖摄像头；
10. 增加正常启动、设备不存在和停止唤醒测试。
```

### 验收标准

- 正式模块的采集性能与 `camera_test` 基本一致。
- 无消费者时不会无限积累帧。
- 停止命令可以唤醒阻塞采集并安全退出。
- Fake source 可以稳定驱动后续 PC 测试。

---

## 第 7 步：Qt 显示基线与实时预览

### 目标

解决 RK3568 上 Qt 显示平台问题，并稳定显示摄像头画面。

### 特别注意

当前板端曾出现 eglfs 程序闪现后被 Android/原 launcher 覆盖的问题。本步骤必须记录：

- 使用的 `QT_QPA_PLATFORM`；
- 显示输出 DSI/HDMI；
- 是否需要停止原 launcher/compositor；
- 必要环境变量；
- 恢复原系统 UI 的方式。

### Codex Prompt

```text
请实现 Qt Widgets 终端界面第一版，仅完成设备状态和摄像头预览。

要求：
1. Qt UI 线程只绘制，不直接采集摄像头；
2. CameraCapture 通过 signal/slot 或线程安全最新帧缓存提供图像；
3. cv::Mat/QImage 转换必须明确内存所有权，禁止引用已释放 buffer；
4. UI 只显示最新帧，旧帧可丢弃；
5. 显示 capture FPS、display FPS、分辨率和摄像头状态；
6. 摄像头异常时显示故障占位页，UI 不能崩溃；
7. 支持 --fullscreen；
8. 支持 eglfs、wayland 或 linuxfb 的运行脚本参数；
9. docs/qt_display_rk3568.md 记录启动、停止原 UI 和恢复方法；
10. 暂不接入 RKNN、购物车和网络。
```

### 验收标准

- RK3568 实机可持续显示摄像头画面。
- 720P 输入下 UI 基础目标 ≥20 FPS，优化目标稳定 25 FPS。
- 连续 2 小时不闪退、不被原系统 UI 覆盖。
- 摄像头拔出后界面仍可操作，并显示故障状态。
- 停止终端程序后显示资源正常释放。

---

## 第 8 步：商品类别、数据集和评估方案

### 目标

先固定可落地的识别范围，再开始训练。

### 第一版建议

- 5～10 类包装差异明显的商品。
- 每类 300～800 张图像作为目标，不足时先完成小型验证集。
- 必须包含实际 RK3568 摄像头采集的画面。
- 训练、验证、测试按场景隔离，避免同一段视频拆帧后跨集合泄漏。

### Codex Prompt

```text
请为商品检测项目创建完整的数据集工程方案和辅助脚本，但不要虚构数据。

新增：
- model/README.md
- model/configs/classes.yaml
- model/scripts/collect_frames.py
- model/scripts/check_labels.py
- model/scripts/split_dataset.py
- model/scripts/dataset_report.py
- docs/reports/dataset_plan.md

要求：
1. 类别 ID、商品名称和终端 products.json 可建立映射；
2. collect_frames 支持摄像头或视频按间隔采帧；
3. split_dataset 按视频/采集批次划分，避免相邻帧泄漏；
4. 检查空标注、越界框、重复框、非法类别；
5. 报告各类别数量、尺寸分布、场景分布；
6. 明确强光、弱光、遮挡、旋转、远近和相似包装场景；
7. 不自动下载不明来源数据；
8. 所有路径可通过参数指定。
```

### 验收标准

- 类别表冻结并建立版本号。
- 训练/验证/测试不存在明显数据泄漏。
- 标注检查脚本无错误。
- 数据集报告能显示类别不平衡和缺失场景。
- 测试集保留到最终模型评估阶段，不用于调参。

---

## 第 9 步：PC 模型训练、导出 ONNX 和基线评估

### 目标

先在 PC 上得到可复现、可正确推理的 ONNX 模型。

### Codex Prompt

```text
请为当前商品检测数据集建立可复现的训练、导出和评估脚本。

新增或完善：
- model/configs/train.yaml
- model/scripts/train.py
- model/scripts/export_onnx.py
- model/scripts/validate_onnx.py
- model/scripts/evaluate.py
- docs/reports/model_pc_baseline.md

要求：
1. 固定随机种子并记录软件版本、输入尺寸、类别和超参数；
2. 选择轻量模型，优先满足 RK3568 实时推理；
3. ONNX 使用固定输入尺寸，避免第一版动态 shape；
4. 使用 ONNX Runtime 对完整测试集评估；
5. 输出每类 Precision、Recall、F1、混淆矩阵和整体 mAP；
6. 保存误检和漏检样本；
7. 明确预处理的 RGB/BGR、归一化、letterbox 和输入布局；
8. 不把训练集结果当作验收结果；
9. 训练命令和导出命令可复制；
10. 报告中记录模型文件 SHA256。
```

### 验收标准

- ONNX 模型能够由 ONNX Runtime 加载。
- ONNX 结果与训练框架结果基本一致。
- 固定场景基础目标 Precision/Recall ≥85%，目标值 ≥90%，最终以实际数据为准。
- 输出错误样本分析，不只提供一个 mAP 数字。
- 导出过程可复现。

---

## 第 10 步：ONNX 转 RKNN 与 INT8 量化

### 目标

得到可在 RK3568 NPU 加载的 `.rknn` 模型，并验证量化精度。

### Codex Prompt

```text
请基于当前 ONNX 模型设计并实现 RKNN 转换、INT8 量化和输出对比脚本。

新增：
- model/scripts/prepare_quant_dataset.py
- model/scripts/convert_rknn.py
- model/scripts/inspect_rknn_io.py
- model/scripts/compare_outputs.py
- docs/reports/rknn_conversion_report.md

要求：
1. target_platform 明确为 rk3568；
2. 量化数据集来自实际终端摄像头场景；
3. 转换配置必须与 ONNX 预处理一致；
4. 记录输入 shape、layout、dtype、mean/std、通道顺序；
5. 对比 ONNX FP32 与 RKNN INT8 的检测数量、类别、置信度和框坐标；
6. 输出不支持算子、转换警告和量化误差；
7. 生成模型版本 manifest，包含 SHA256、类别版本和转换参数；
8. 转换失败时不得通过删除后处理或更改类别绕过；
9. 脚本不自动覆盖已发布模型；
10. 给出 PC 模拟和板端验证命令。
```

### 验收标准

- `.rknn` 文件成功生成。
- 转换日志中无未处理的关键警告。
- INT8 相比 ONNX 的精度下降处于可接受范围，并有实测报告。
- 模型 manifest 能关联到 ONNX、数据集和类别版本。
- RGB/BGR、letterbox 和量化参数已人工核对。

---

## 第 11 步：RK3568 板端 RKNN 推理独立测试

### 目标

在不接 Qt、交易和网络的情况下，单独验证 NPU 推理链路。

### Codex Prompt

```text
请实现 tools/rknn_test 和可复用的 RknnDetector 模块。

要求：
1. 支持输入单张图片和目录批量测试；
2. 加载 .rknn 和 labels 文件；
3. 打印 RKNN 输入输出 tensor 属性；
4. 实现与训练一致的 letterbox、颜色转换和量化输入；
5. 调用 rknn_init、rknn_inputs_set、rknn_run、rknn_outputs_get；
6. 实现反量化、置信度过滤、NMS 和坐标还原；
7. 输出 preprocess、inference、postprocess 和 total 时延；
8. 所有 RKNN 资源在失败路径也必须释放；
9. 支持连续运行 N 次，统计平均值、P50、P95、P99；
10. 保存带框图片用于与 ONNX 结果人工对比；
11. 不接入 Qt 和摄像头实时流。
```

### 验收标准

- RK3568 NPU 成功运行，输出类别和框基本正确。
- 基础目标单帧推理 ≤100 ms，优化目标 45～70 ms，以实测为准。
- 连续 1000 次推理无崩溃、无明显内存持续增长。
- 同一测试图像的 ONNX 与 RKNN 结果差异可解释。
- 坐标能正确映射回原图，不出现整体偏移或拉伸。

---

## 第 12 步：实时摄像头 + RKNN 推理 + Qt 显示

### 目标

完成第一个核心视觉闭环。

### 线程模型

```text
Camera Thread -> bounded frame queue -> AI Thread
Camera Thread -> latest frame cache -> UI Thread
AI Thread     -> latest result cache -> UI Thread
```

### Codex Prompt

```text
请将 CameraCapture、RknnDetector 和 Qt UI 集成为实时视觉闭环。

要求：
1. 采集、推理和 UI 分离；
2. 采集到 AI 队列容量默认 2，满时丢最旧帧；
3. UI 显示最新原始帧和与 frame_id 匹配的检测结果；
4. 检测结果包含 frame_id、时间戳和各阶段耗时；
5. 推理线程不得操作 QWidget；
6. RKNN context 仅由推理线程使用；
7. UI 不卡住时仍允许 AI 跳帧；
8. 显示 capture FPS、AI FPS、UI FPS 和 P95 推理时延；
9. 模型加载失败时进入无 AI 预览模式；
10. 增加 fake camera + fake detector 的 PC 集成测试；
11. 所有线程支持统一停止顺序。
```

### 验收标准

- 720P 摄像头稳定预览并显示检测框。
- UI ≥20 FPS，推理不阻塞 UI。
- 连续 4 小时无死锁和无法退出。
- AI 队列不会持续增长。
- 检测框与画面匹配，不明显滞后或错帧。

### 里程碑

完成本步骤即达到 **M1 视觉最小闭环**。

---

## 第 13 步：检测稳定确认与重复计数抑制

### 目标

把逐帧目标检测结果转换成稳定的“商品出现/离开事件”。

### 第一版策略

- 限定一个结算识别区域 ROI。
- 同类别目标连续 N 帧满足置信度和 IoU 条件后确认。
- 已确认目标在冷却窗口内不重复加入。
- 连续 M 帧消失后允许下一次加入。
- 第一版可使用简单 IoU 匹配，不必立即引入复杂跟踪器。

### Codex Prompt

```text
请设计并实现 DetectionStabilizer，将逐帧 AIResult 转换为稳定商品事件。

要求：
1. 输入为带 frame_id 和时间戳的检测结果；
2. 支持 ROI、最低置信度、连续确认帧数、丢失帧数和冷却时间配置；
3. 第一版使用类别 + IoU 进行短时关联；
4. 输出 ProductAppeared、ProductConfirmed、ProductLost；
5. 同一商品保持在镜头前时不能连续重复确认；
6. person 类不进入购物车；
7. 允许记录被抑制原因；
8. 使用离线检测序列进行单元测试；
9. 测试抖动、短暂遮挡、重复框、低置信度和多商品场景；
10. 不直接修改购物车。
```

### 验收标准

- 同一商品持续展示 30 秒只产生一次确认事件。
- 短暂 1～2 帧漏检不会立即视为商品离开。
- 商品真正移出并重新放入后能产生新事件。
- 50 次单商品演示中无明显重复加入。
- 参数均可配置并记录在测试报告中。

---

## 第 14 步：商品目录、购物车和交易状态机

### 目标

形成“识别—加入购物车—确认—模拟支付—完成/取消”的业务闭环。

### 状态机

```text
Idle
  -> Detecting
  -> CartReady
  -> Paying
  -> Success / Failed / Cancelled
  -> Idle
```

### Codex Prompt

```text
请设计并实现商品目录、购物车和交易状态机。

要求：
1. products.json 包含 product_id、class_id、name、price_cent、enabled 和图片；
2. 价格使用整数分，禁止使用浮点金额；
3. DetectionStabilizer 只产生事件，由 TradeController 决定是否加入购物车；
4. 购物车支持增减数量、删除、清空和计算总价；
5. 交易 ID 全局唯一；
6. 状态转换必须显式校验，非法转换返回错误；
7. UI 通过 signal/slot 接收状态快照，不直接修改内部状态；
8. 支持模拟支付成功、失败和超时；
9. 增加状态机单元测试和 100 次随机状态序列测试；
10. 暂不接真实支付。
```

### 验收标准

- 完成完整交易演示闭环。
- 非法状态转换被拒绝并记录日志。
- 金额计算无浮点误差。
- 同一商品不会因连续帧自动无限增加数量。
- 取消交易后购物车和状态正确恢复。

---

## 第 15 步：SQLite 持久化与事务一致性

### 目标

保证交易、明细、AI 事件和设备事件可靠落盘。

### 核心要求

- 数据库线程独占 SQLite 连接。
- 启用 WAL。
- 交易主表与明细表在同一事务中提交。
- `synced=0` 表示待上传。
- 关键写入失败不得静默丢弃。

### Codex Prompt

```text
请设计并实现 SQLiteStorage 和独立数据库任务线程。

表至少包含：
- products
- transactions
- transaction_items
- ai_events
- device_events
- sync_outbox

要求：
1. 启动时自动迁移数据库版本；
2. 交易主表和明细表使用单一事务；
3. SQLite 连接仅在数据库线程中使用；
4. 其他线程通过有界任务队列提交 DBTask；
5. 交易任务不可丢，队列满时需阻塞、落盘或明确失败；
6. 使用参数绑定；
7. 启用 WAL、busy_timeout 和外键；
8. 提供按交易 ID 幂等插入；
9. 增加数据库打开失败、只读目录、重复交易 ID 和事务中断测试；
10. 提供 sqlite3 查询与一致性检查脚本。
```

### 验收标准

- 100 笔模拟交易的主表、明细和金额全部一致。
- 重复提交同一交易 ID 不产生重复交易。
- 强制终止进程后，已提交交易不丢失。
- 数据库路径不可写时程序明确降级或停止，不崩溃。
- `PRAGMA integrity_check;` 返回 `ok`。

### 里程碑

完成本步骤即可形成“视觉 + 交易 + 本地持久化”的核心 MVP。

---

## 第 16 步：ALSA 异步语音播放

### 目标

实现不阻塞 UI 和 AI 的本地语音提示。

### Codex Prompt

```text
请实现 AudioPlayer 和 AudioTaskQueue，基于 ALSA 异步播放 WAV。

要求：
1. 独立音频线程；
2. 解析 PCM WAV 头，校验格式；
3. 支持设备名、音量和音频路径配置；
4. 支持普通、高优先级和紧急语音；
5. 高优先级可打断低优先级；
6. 处理 underrun、设备忙和设备断开；
7. 其他模块只提交 AudioTask，不直接调用阻塞播放；
8. 退出时唤醒队列并关闭 PCM；
9. 提供 tools/audio_test；
10. 测试连续触发、非法 WAV、设备不存在和快速退出。
```

### 验收标准

- “识别到商品、请确认购物车、支付成功、支付失败、网络异常”可正确触发。
- 连续 100 次触发不崩溃。
- 播放期间 UI FPS 和 AI 推理无明显下降。
- 音频设备异常时主业务仍可运行。

---

## 第 17 步：H.264 硬件编码独立测试

### 目标

先将摄像头帧编码为可在 PC 播放的 H.264 文件。

### 优先级

```text
Rockchip MPP 原生接口
→ GStreamer Rockchip 硬件插件
→ PC 软件编码仅用于模拟
```

### Codex Prompt

```text
请先审计板端现有 MPP、RGA 和 GStreamer 能力，然后实现 tools/h264_test。

要求：
1. 不根据库文件名假定编码可用，先生成探测命令；
2. 输入为 CameraCapture 输出的 VideoFrame；
3. 支持 1280x720、25 FPS、2.5 Mbps、GOP 25～50；
4. 输出 SPS/PPS、IDR 和普通帧；
5. 保存裸 H.264 文件；
6. 统计编码 FPS、平均/P95 编码耗时和实际码率；
7. 编码队列有界，拥塞时丢弃旧非关键帧；
8. 尽量减少颜色转换和深拷贝；
9. 失败路径释放 MPP/GStreamer 资源；
10. 给出 ffplay/ffprobe 验证命令；
11. 记录实际使用的硬件插件或 API。
```

### 验收标准

- 720P@25FPS 持续编码至少 1 小时。
- 码率控制在 2～5 Mbps。
- PC 使用 `ffplay` 或 `ffmpeg` 正常解码。
- 新文件开头包含正确参数集和关键帧。
- 编码不拖慢 UI 和推理主链路。

---

## 第 18 步：自定义 TCP 协议与粘包拆包

### 目标

建立可版本化、可测试的终端—后台通信协议。

### 推荐包头字段

```text
magic
version
message_type
flags
sequence
payload_length
timestamp_ms
crc32
```

控制通道和视频通道分离。

### Codex Prompt

```text
请先编写 protocol/device_protocol.md，再实现协议编解码库和测试。

要求：
1. 明确网络字节序；
2. 定义最大 payload 长度；
3. 支持 REGISTER、HEARTBEAT、DEVICE_STATUS、AI_EVENT、TRANSACTION、CONFIG_UPDATE、VIDEO_START、VIDEO_STOP、VIDEO_FRAME、ACK、ERROR；
4. 解码器支持半包、粘包和一次收到多包；
5. 校验 magic、version、长度和 CRC；
6. 非法长度不得分配超大内存；
7. sequence 用于 ACK 和重发；
8. 增加固定 test vectors；
9. 使用随机分块对同一字节流进行 property-style 测试；
10. 测试非法 magic、错误 CRC、超长包、截断包和未知类型；
11. 协议库不依赖 Qt UI。
```

### 验收标准

- 1000 个随机组合包经随机分块输入后全部正确还原。
- 非法长度和 CRC 错误被拒绝，进程不崩溃。
- 协议文档与实际枚举和字段一致。
- 不同端序测试结果一致。

---

## 第 19 步：终端网络客户端、心跳和断线重连

### 目标

实现设备注册、状态上报、事件上传和自动重连。

### Codex Prompt

```text
请实现 DeviceClient 和 VideoStreamClient。

要求：
1. 控制连接和视频连接分离；
2. 连接成功后发送 REGISTER；
3. 每 3～5 秒发送 HEARTBEAT；
4. 连续 3 次超时判定断线；
5. 重连退避为 1、2、4、8、10 秒并设置上限；
6. 重连成功后重新注册并恢复状态；
7. 发送队列有界；
8. 交易和设备事件先进入 sync_outbox，再异步发送；
9. 收到 ACK 后更新同步状态；
10. 视频拥塞时允许丢旧帧，交易消息不允许静默丢失；
11. socket 操作不得阻塞 UI；
12. 增加 mock server 和断线测试；
13. 支持服务端重启后自动恢复。
```

### 验收标准

- 后台关闭再启动后，终端自动恢复连接。
- 基础重连时间 ≤10 秒，优化目标 ≤5 秒。
- 控制消息无解析错乱。
- 网络不可用时本地交易仍可完成。
- 视频发送拥塞不会造成终端内存持续增长。

---

## 第 20 步：离线缓存、幂等上传和配置版本

### 目标

保证断网期间交易不丢，恢复网络后不重复。

### Codex Prompt

```text
请实现离线同步和配置版本控制。

要求：
1. 所有待同步业务事件写入 sync_outbox；
2. 后台以 transaction_id/event_id 做幂等处理；
3. 终端只有收到 ACK 后才标记 synced；
4. 超时重发不会产生重复后台记录；
5. 批量同步可配置批次大小；
6. 配置包含 config_version 和 checksum；
7. 终端只接受更高版本且校验通过的配置；
8. 应用新配置前保留 last_known_good；
9. 需要重启的配置只标记 pending_restart；
10. 测试断网创建 100 笔交易、恢复、重复 ACK、服务端中途重启；
11. 输出同步统计和失败原因。
```

### 验收标准

- 断网期间产生 100 笔交易，恢复后后台最终正好 100 笔。
- 重复发送不产生重复记录。
- 错误 checksum 配置被拒绝。
- 旧版本配置不能覆盖新版本。
- 配置应用失败时恢复上一个有效版本。

---

## 第 21 步：FastAPI 后台核心服务

### 目标

建立设备接入、业务存储和管理 API。

### Codex Prompt

```text
请设计并实现 FastAPI 后台核心服务。

模块包括：
1. device_gateway：接收终端 TCP 连接和协议包；
2. REST API：设备、商品、交易、事件、配置；
3. WebSocket：向 Web 推送设备实时状态；
4. 数据库模型和迁移；
5. 交易幂等；
6. 设备在线状态和最后心跳；
7. 配置版本管理；
8. 基础鉴权；
9. 结构化日志；
10. pytest 测试。

要求：
- TCP 接入层与 REST API 层解耦；
- 交易 ID 有唯一约束；
- 不在 async 事件循环中执行长时间阻塞操作；
- 对输入长度、类型和权限做校验；
- 提供本地启动和 Docker 启动命令；
- 第一版后台数据库可使用 SQLite，但代码保留切换 MySQL 的结构。
```

### 验收标准

- 终端注册后后台显示在线。
- 心跳超时后设备正确变为离线。
- 能查询交易、明细、商品和设备事件。
- 重复交易上传返回幂等 ACK。
- API 测试通过，错误输入返回明确状态码。

---

## 第 22 步：Vue 管理页面

### 目标

实现可演示的后台管理界面。

### 页面范围

- 设备列表与设备详情；
- 实时状态；
- 商品管理；
- 交易查询与明细；
- 日志与告警；
- 实时监控页面；
- 基础统计。

### Codex Prompt

```text
请使用 Vue 3 + TypeScript + Element Plus 实现后台管理页面。

要求：
1. API 客户端集中封装；
2. 类型定义与后端 schema 对齐；
3. 页面包含加载、空数据和错误状态；
4. 设备在线状态通过 WebSocket 更新；
5. 商品价格以分传输、以货币格式显示；
6. 交易支持时间、设备和状态筛选；
7. 交易详情显示商品、数量、单价和总价；
8. 不在组件中散落服务器地址；
9. 增加关键组件测试；
10. 提供开发构建和生产构建命令。
```

### 验收标准

- 页面能正确显示至少 1 台终端的实时状态。
- 商品增改后后台数据正确。
- 交易筛选和详情正确。
- 后台离线或接口失败时页面不会白屏。
- 生产构建成功。

---

## 第 23 步：实时视频接收和浏览器预览

### 目标

完成从 RK3568 H.264 编码到后台浏览器播放的全链路。

### Codex Prompt

```text
请设计并实现终端 H.264 视频接收、缓存和浏览器预览链路。

要求：
1. 后台区分设备和视频会话；
2. 新订阅者加入时等待或请求 SPS/PPS + IDR；
3. 视频缓存必须有上限；
4. 客户端断开后及时释放缓存；
5. 第一版选择一种明确的浏览器播放方案并说明原因；
6. 记录终端编码时间、后台接收时间和浏览器显示时间；
7. 支持后台发送 VIDEO_START/VIDEO_STOP；
8. 无查看者时可停止或降低视频发送；
9. 服务端重启和浏览器刷新后可恢复；
10. 增加码流记录工具用于离线排查；
11. 不允许视频压力影响交易和心跳处理。
```

### 验收标准

- 后台可远程启动和停止指定设备的视频。
- 浏览器可连续播放 30 分钟。
- 基础端到端时延 ≤500 ms，优化目标 200～300 ms，以实测为准。
- 浏览器刷新后能重新播放。
- 视频异常不会影响控制通道和交易上传。

### 里程碑

完成本步骤即达到 **M3 远程监控闭环**。

---

## 第 24 步：远程配置、命令处理和安全边界

### 目标

实现后台对终端的有限、可审计控制。

### 可支持命令

- 更新商品与价格；
- 更新 AI 阈值；
- 更新视频码率；
- 启停视频；
- 拉取状态；
- 导出日志；
- 安全重启终端应用。

### Codex Prompt

```text
请实现终端 CommandDispatcher 和后台命令状态跟踪。

要求：
1. 使用明确白名单，不允许任意 shell 命令；
2. 每个命令包含 command_id、类型、参数、创建时间和超时；
3. 参数做类型、范围和权限校验；
4. 返回 RECEIVED、RUNNING、SUCCESS 或 FAILED；
5. 重复 command_id 不重复执行；
6. 修改配置使用版本和 checksum；
7. 日志导出限制路径，只允许日志目录；
8. 终端不得把密钥写入日志；
9. 所有命令写审计日志；
10. 增加非法命令、越界参数、重复命令和超时测试。
```

### 验收标准

- 非白名单命令被拒绝。
- 重复命令不会重复执行。
- 配置下发有版本、ACK 和失败原因。
- 命令执行记录可在后台查询。

---

## 第 25 步：运行监控、自启动和故障恢复

### 目标

让终端从“Demo”升级为可长期运行的嵌入式应用。

### 监控指标

- capture/UI/AI/encode FPS；
- preprocess/inference/postprocess P50/P95/P99；
- CPU、内存、温度、磁盘；
- 队列长度和丢帧；
- 摄像头、网络和数据库异常次数；
- 当前软件、模型和配置版本。

### Codex Prompt

```text
请实现 RuntimeMonitor、健康状态、日志轮转和应用自启动。

要求：
1. 每 5～10 秒生成一次运行指标快照；
2. 从 /proc 和 /sys 读取 CPU、内存、温度和磁盘；
3. 指标读取失败不影响主程序；
4. 日志按日期/大小滚动并限制总空间；
5. 磁盘不足时停止非关键日志和视频文件保存；
6. 摄像头、网络和模型状态进入统一 HealthStatus；
7. 提供 Buildroot init.d 启动脚本；
8. 若提供 systemd 版本，需单独放置，不假定板端一定有 systemd；
9. 进程异常退出后可自动拉起；
10. 启动失败需保留日志，防止无限快速重启；
11. 提供 watchdog 测试步骤和关闭方法。
```

### 验收标准

- 开机后终端程序自动启动。
- 强制结束进程后能够自动恢复。
- 日志不会无限占满磁盘。
- 后台可查看核心运行指标。
- 恢复机制不会形成毫秒级无限重启循环。

---

## 第 26 步：全链路系统集成

### 目标

按固定顺序合并所有已经单独验收的模块。

### 集成顺序

```text
配置与日志
→ CameraCapture
→ Qt Preview
→ RknnDetector
→ DetectionStabilizer
→ TradeController
→ SQLiteStorage
→ AudioPlayer
→ H264Encoder
→ DeviceClient
→ OfflineSync
→ RuntimeMonitor
```

### Codex Prompt

```text
请对整个终端和后台做集成一致性检查，不增加新功能。

检查：
1. 所有 CMake target 和依赖；
2. PC 与 RK3568 构建选项；
3. 头文件、命名空间和接口一致性；
4. 配置字段与默认值；
5. start/stop 顺序；
6. 队列容量和满队列策略；
7. frame_id 和时间戳传递；
8. 交易 ID、事件 ID 和 ACK；
9. 数据库 schema 与后台 schema；
10. 协议枚举和文档；
11. UI、音频、视频、网络是否阻塞；
12. README 和脚本命令是否真实存在；
13. 删除临时调试代码和重复实现；
14. 输出一份集成风险清单和最小修复 diff。

禁止重写已验收模块，只做必要的一致性修复。
```

### 验收场景

1. 启动后台。
2. 启动 RK3568 终端。
3. 后台显示设备在线。
4. 摄像头识别商品。
5. 商品稳定确认后加入购物车。
6. 本地模拟支付成功。
7. SQLite 生成完整交易。
8. 语音播放成功。
9. 后台显示交易。
10. 后台启动视频，浏览器正常播放。
11. 断开网络，继续完成本地交易。
12. 恢复网络，离线交易自动补传。

### 验收标准

- 上述 12 个步骤连续执行 10 次全部成功。
- 每次失败都可通过日志定位到模块和错误码。
- 退出时所有线程能在合理时间内完成 join。

---

## 第 27 步：功能、AI 和网络测试体系

### 目标

把演示流程变成可重复的测试用例。

### Codex Prompt

```text
请根据当前实现生成并补充完整测试体系。

需要：
1. C++ 单元测试；
2. 模块集成测试；
3. Python 后台测试；
4. Vue 关键组件测试；
5. 协议 fuzz/property 测试；
6. AI 离线测试集评估；
7. 终端端到端测试脚本；
8. 故障注入脚本；
9. docs/tests/test_cases.md；
10. docs/reports/test_report_template.md。

测试至少覆盖：
- 摄像头启动、拔插和超时；
- 模型加载失败；
- 商品稳定与重复抑制；
- 交易成功、失败、取消；
- 数据库只读、重复 ID 和异常退出；
- 音频设备缺失；
- H.264 编码失败；
- TCP 半包、粘包、CRC、超长包；
- 后台重启和网络断开；
- 离线补传与重复 ACK；
- 配置版本和错误 checksum。
```

### 验收标准

- 每个核心模块至少有正常路径和异常路径测试。
- 所有测试命令可复制。
- 测试报告包含环境、步骤、期望、实际、证据和结论。
- 不允许用“手动看起来正常”代替关键数据一致性测试。

---

## 第 28 步：性能优化与指标测量

### 目标

获得可用于简历和面试的真实量化结果。

### 时间戳链路

```text
T0 采集完成
T1 预处理开始
T2 NPU 开始
T3 NPU 结束
T4 后处理完成
T5 UI 显示
T6 编码完成
T7 终端发送
T8 后台接收
T9 浏览器显示
```

### Codex Prompt

```text
请为当前系统增加低开销性能埋点和离线统计工具。

要求：
1. 统一 monotonic 时间戳；
2. 记录 preprocess、inference、postprocess、AI total、UI、encode、network 和 end-to-end；
3. 输出平均值、最大值、P50、P95、P99；
4. 记录各队列最大长度和丢弃数量；
5. 记录 CPU、内存、温度和磁盘；
6. 统计视频平均/峰值码率；
7. 性能日志可导出 CSV；
8. 提供分析脚本生成 Markdown 表格；
9. 先测基线，再提出优化，禁止先改代码后没有对照；
10. 优先检查重复颜色转换、深拷贝、队列积压和阻塞写盘；
11. 不编造 NPU 利用率，无法读取时明确标记不可用。
```

### 基础验收目标

| 指标 | 基础目标 | 优化目标 |
|---|---:|---:|
| 摄像头 | 720P 实际稳定采集 | 720P@25 FPS |
| UI | ≥20 FPS | 稳定 25 FPS |
| 单帧 AI 推理 | ≤100 ms | 45～70 ms |
| H.264 码率 | 2～5 Mbps | 按网络调整 |
| 端到端视频时延 | ≤500 ms | 200～300 ms |
| 断线重连 | ≤10 s | ≤5 s |
| 交易数据丢失 | 0 | 0 |

### 验收标准

- 每个数字都有测试环境、样本数、命令和原始数据。
- 报告区分平均值与 P95/P99。
- 优化前后使用同一输入和同一配置。
- 性能埋点本身不会显著降低系统性能。

---

## 第 29 步：24 小时稳定性与故障注入

### 目标

证明系统不是只能短时间演示。

### 测试场景

- 持续摄像头采集和推理；
- 周期性加入商品并完成交易；
- 周期性启停视频；
- 周期性断开网络；
- 后台重启；
- 摄像头热插拔；
- 音频设备占用；
- 模型文件错误；
- 数据库路径只读；
- 磁盘空间阈值告警；
- 进程强制终止和自动拉起；
- 高温或降频观察。

### Codex Prompt

```text
请生成 24 小时稳定性测试方案、自动化脚本和报告模板。

要求：
1. 每分钟记录进程 RSS、CPU、温度、FPS、推理 P95、队列长度和重连次数；
2. 每隔固定时间模拟一次交易；
3. 周期性断网并恢复；
4. 周期性重启后台服务；
5. 故障注入动作、开始时间和恢复时间必须记录；
6. 脚本不能误删除系统文件；
7. 测试失败时保留最近日志、配置、数据库状态和指标；
8. 输出内存趋势、错误次数、数据一致性和恢复时间；
9. 报告不得只写“运行 24 小时正常”，必须提供原始统计；
10. 生成停止测试和恢复环境的命令。
```

### 验收标准

- 连续运行至少 24 小时。
- 无死锁、无不可恢复崩溃。
- 预热后内存无明显持续线性增长。
- 所有已提交交易均存在且后台无重复。
- 摄像头、网络和后台故障能按设计恢复。
- 日志和数据库未占满磁盘。

---

## 第 30 步：发布、部署、演示和简历材料

### 目标

形成可交付、可复现、可面试讲解的完整项目。

### Codex Prompt

```text
请基于当前已经通过测试的仓库完成发布整理，不增加新功能。

生成或完善：
1. README.md；
2. docs/architecture/system_architecture.md；
3. docs/rk3568_build_and_deploy.md；
4. docs/model_training_and_rknn.md；
5. protocol/device_protocol.md；
6. docs/api/backend_api.md；
7. docs/tests/test_cases.md；
8. docs/reports/functional_test_report.md；
9. docs/reports/performance_report.md；
10. docs/reports/stability_report.md；
11. docs/demo_script.md；
12. docs/interview_notes.md；
13. CHANGELOG.md；
14. scripts/package_release.sh；
15. releases/manifest.json。

要求：
- 所有命令必须与实际程序参数一致；
- 版本、模型 SHA256、配置版本和依赖写入 manifest；
- 发布包不包含密钥、原始隐私数据和无关构建缓存；
- 部署包包含二进制、动态库清单、配置模板、模型、标签、音频和启动脚本；
- 简历指标只引用性能报告中的真实值；
- 提供完整回滚和卸载方法。
```

### 最终验收清单

```text
[ ] 全新目录可按 README 构建
[ ] RK3568 部署脚本可重复执行
[ ] 开机自动启动
[ ] 摄像头、AI、UI、交易、SQLite、音频全部可用
[ ] H.264 和后台视频可用
[ ] 设备状态、商品和交易后台页面可用
[ ] 断网交易和恢复补传可用
[ ] 24 小时测试通过
[ ] 功能、性能和稳定性报告齐全
[ ] 演示视频完成
[ ] README 无失效命令
[ ] Git tag 与发布包版本一致
[ ] 简历描述中的每个数字均可追溯
```

---

# 11. 每日实际使用 Codex 的方式

每天只推进一个可在当天闭环的小目标。

### 上午

```text
1. 阅读上一日 worklog 和未解决问题。
2. git status 确保工作区状态明确。
3. 明确今天唯一主目标和不做范围。
4. 让 Codex 只做仓库阅读与设计。
5. 人工审查设计。
```

### 下午

```text
6. 让 Codex 按设计实现。
7. 查看 git diff --stat 和 git diff。
8. 在 PC 上构建和执行单元测试。
9. 交叉编译并检查 aarch64 产物。
10. 部署 RK3568 实测。
11. 返回完整日志给 Codex做最小修复。
12. 进行异常路径测试。
```

### 晚上

```text
13. 更新 docs/worklog.md。
14. 保存命令、日志、截图和测试数据。
15. 让 Codex 对当前 diff 做一次只读审查。
16. 修复 Blocker/Major 问题。
17. Git 提交。
18. 写下一步入口条件。
```

---

## 12. Worklog 模板

```markdown
## YYYY-MM-DD：模块名称

### 今日目标

### 相关设计文档

### 修改文件

### 实际执行命令

### 正常路径结果

### 异常路径结果

### RK3568 板端结果

### 性能数据

### 遇到的问题

### 根因与修复

### 未解决问题

### Git commit

### 下一步入口条件
```

---

## 13. Git 提交和分支建议

### 分支

```text
main                  可演示、已验收版本
feature/camera        摄像头模块
feature/rknn          模型与推理
feature/trade         交易与数据库
feature/video         编码和视频
feature/network       协议和设备通信
feature/backend       FastAPI 后台
feature/web           Vue 页面
test/stability        稳定性与故障注入
```

单人开发也建议每个大模块使用短生命周期分支，避免 Codex 大范围改动后无法回退。

### 提交示例

```text
chore: initialize RK3568 cross-build workflow
feat(camera): add V4L2 mmap capture and reconnect
feat(ai): add RKNN INT8 detector and NMS postprocess
feat(pipeline): decouple capture inference and UI threads
feat(trade): add cart and transaction state machine
feat(storage): persist transactions with SQLite WAL
feat(video): add RK3568 H264 hardware encoder
feat(network): add framed TCP protocol and reconnect
feat(backend): add device gateway and transaction APIs
test(stability): add 24-hour fault-injection workflow
docs: add deployment performance and demo reports
```

### 每次提交前

```bash
git status
git diff --check
git diff --stat
cmake --build build-pc --parallel
ctest --test-dir build-pc --output-on-failure
bash scripts/build_rk3568.sh
file build-rk3568/terminal/edge_retail_terminal
```

---

## 14. Codex 使用中的常见错误

### 错误 1：一次要求完成整个项目

结果通常是目录很多、代码看似完整，但依赖、线程、硬件和接口全部未经验证。

正确做法：一次完成一个可单独测试的模块。

### 错误 2：没有先让 Codex 阅读仓库

Codex 可能重复实现已有类、破坏接口或使用错误路径。

正确做法：先要求列出相关文件、数据流和拟修改文件。

### 错误 3：只粘贴最后几行编译错误

后续错误常是第一个错误引发的级联结果。

正确做法：提供完整命令和从第一个 error 开始的完整日志。

### 错误 4：在 PC 构建成功就认为 RK3568 可用

PC 上链接的是 x86_64 Qt/OpenCV/SQLite，不能证明目标程序可运行。

正确做法：必须交叉编译、`file` 检查、板端 `ldd` 和实机运行。

### 错误 5：让 Codex猜测板卡问题

Qt 显示、MIPI 摄像头、MPP 和 RKNN 高度依赖板卡系统。

正确做法：先执行探测命令，把原始输出交给 Codex分析。

### 错误 6：为了“看起来快”使用无界队列

AI 或网络一旦变慢，内存会持续增长，延迟也越来越大。

正确做法：图像和视频队列有界且丢旧帧，业务事件可靠落盘。

### 错误 7：让 UI 线程做推理、编码或网络

结果是界面卡顿和“无响应”。

正确做法：UI 只绘制，耗时工作在独立线程。

### 错误 8：直接接受 Codex 的性能结论

Codex 无法替代真实板端测量。

正确做法：让 Codex 生成埋点和分析脚本，你负责实测。

---

## 15. 关键风险与专门处理

| 风险 | 处理策略 |
|---|---|
| Qt 界面被原 UI 覆盖 | 识别并停止原 launcher/compositor；记录恢复方法；固定 QPA 平台 |
| 工具链/GLIBCXX 冲突 | 统一 Buildroot GCC 10.3.0 与对应 sysroot |
| Qt/OpenCV 主机库误链接 | 检查 CMake search path、`file`、`readelf`、`ldd` |
| 摄像头 buffer 内存不足 | V4L2 MMAP、4 个 buffer 起步、先 640×480 再 720P、减少深拷贝 |
| RKNN 转换不支持算子 | 固定输入、替换不支持算子、保留 ONNX/RKNN 对比报告 |
| RGB/BGR 或 letterbox 错误 | 把预处理参数写入 manifest，使用同图三端对比 |
| UI 因 AI 卡顿 | 有界 AI 队列，UI 取最新帧和最新结果 |
| 商品重复加入 | ROI、多帧确认、IoU 关联、丢失和冷却窗口 |
| 视频延迟持续增加 | 视频队列有界，丢旧帧，控制与视频连接分离 |
| 数据库异常断电 | WAL、事务、幂等 ID、完整性检查 |
| 网络断开影响交易 | 本地优先、outbox 落盘、恢复补传 |
| 多线程退出崩溃 | 明确停止顺序、唤醒阻塞、join 后再释放依赖 |
| 温度降频 | 记录温度与时延，增加散热，必要时降低推理频率 |
| Codex 大范围误改 | 小分支、小任务、先设计、审查 diff、频繁提交 |

---

## 16. 建议的 14 周安排

| 周 | 主要步骤 | 周末验收物 |
|---:|---|---|
| 1 | 0～4 | 环境基线、工具链、工程骨架、配置日志 |
| 2 | 5～7 | V4L2 采集与 RK3568 Qt 预览 |
| 3 | 8～9 | 数据集、PC 模型、ONNX 基线 |
| 4 | 10～12 | RKNN INT8、板端 NPU 实时视觉闭环 |
| 5 | 13～14 | 稳定商品事件、购物车和状态机 |
| 6 | 15 | SQLite 交易持久化 MVP |
| 7 | 16 | ALSA 异步语音与终端 UI 完善 |
| 8 | 17 | H.264 硬件编码 |
| 9 | 18～19 | TCP 协议、心跳和重连 |
| 10 | 20～21 | 离线同步、FastAPI 后台 |
| 11 | 22～23 | Vue 管理页面和浏览器视频 |
| 12 | 24～26 | 配置下发、监控、自启动、全链路集成 |
| 13 | 27～28 | 功能、AI、网络和性能测试 |
| 14 | 29～30 | 24h 稳定性、发布、演示和简历材料 |

遇到 RKNN、MPP 或 Qt 显示环境问题时，应使用预留缓冲周，不要删减测试和文档来“赶进度”。

---

## 17. 最终演示脚本

```text
1. 展示 RK3568、摄像头、屏幕、扬声器和后台拓扑。
2. 展示终端版本、模型版本和配置版本。
3. 启动终端，后台显示设备上线。
4. 展示商品，Qt 实时绘制检测框和置信度。
5. 商品经过稳定确认后加入购物车。
6. 展示商品名称、数量、单价和总价。
7. 播放本地语音提示。
8. 模拟支付成功，SQLite 生成交易。
9. 后台显示交易和设备状态。
10. 后台启动视频，浏览器显示实时画面。
11. 断开网络，终端继续识别和完成交易。
12. 恢复网络，后台收到离线交易且不重复。
13. 展示 FPS、推理 P95、码率、视频时延、CPU、内存和温度。
14. 展示 24 小时稳定性报告和故障恢复结果。
```

---

## 18. 项目完成后的简历数据采集表

| 指标 | 测试值 | 测试方法 | 原始证据 |
|---|---:|---|---|
| 摄像头分辨率/FPS | 待实测 | 运行指标 CSV | 文件路径 |
| RKNN 推理平均/P95/P99 | 待实测 | 1000+ 帧统计 | 文件路径 |
| UI FPS | 待实测 | 显示线程统计 | 文件路径 |
| 商品 Precision/Recall/mAP | 待实测 | 独立测试集 | 报告路径 |
| H.264 平均码率 | 待实测 | ffprobe/网络统计 | 文件路径 |
| 端到端视频时延 | 待实测 | T0～T9 时间戳 | 文件路径 |
| 断线重连时间 | 待实测 | 故障注入 | 文件路径 |
| 交易数据丢失/重复 | 待实测 | 断网 100 笔测试 | 文件路径 |
| 24h 内存变化 | 待实测 | RSS 趋势 | 文件路径 |
| 摄像头恢复时间 | 待实测 | 热插拔测试 | 文件路径 |

只有填写了该表并能打开原始证据后，才能把数字写进简历。

---

## 19. 第一周立即执行清单

```text
[ ] 创建仓库和 AGENTS.md
[ ] 固定项目范围与系统架构
[ ] 执行 RK3568 环境审计命令
[ ] 保存环境原始日志
[ ] 固定 Buildroot GCC 10.3.0 工具链
[ ] 建立 build-pc 和 build-rk3568
[ ] 运行 aarch64 hello 程序
[ ] 验证 Qt 平台插件和原系统 UI 覆盖问题
[ ] 验证 /dev/video0 格式和 720P 能力
[ ] 验证 OpenCV 目标库
[ ] 验证 RKNN Runtime 示例
[ ] 验证 ALSA WAV 播放
[ ] 验证 SQLite 写入和 WAL
[ ] 探测 MPP/GStreamer H.264 能力
[ ] 输出 environment_baseline.md
[ ] 完成第一个可重复构建和部署脚本
```

第一周没有完成这些基线验证前，不让 Codex 开始批量生成业务模块。

---

## 20. 最终原则

```text
Codex 负责加速阅读、设计、编码、测试和整理；
你负责架构、硬件、审查、验证和真实数据。

先小模块，后集成；
先设计，后编码；
先独立验证，后接主程序；
先正常路径，后异常路径；
先保留证据，后写简历指标。
```

一个真正适合校招和面试展示的项目，不是代码文件数量多，而是你能展示：

- 为什么这样划分线程和模块；
- 如何把 ONNX 量化并部署到 RK3568 NPU；
- 如何避免 UI 卡顿和视频队列积压；
- 如何防止商品重复计数；
- 如何保证交易数据一致；
- 如何处理粘包、心跳、重连和离线补传；
- 如何定位 Qt、工具链、摄像头、RKNN 和 MPP 的板端问题；
- 如何通过测试数据证明系统稳定、实时且可靠。
