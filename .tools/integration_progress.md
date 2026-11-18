# 内嵌页整合进度（取消 iframe 嵌套）

目标：把内嵌 iframe 页面整合进主界面。
AT 控制台(8080) 与 网页终端(7681) 是设备上的独立服务页面，**无法整合，保持 iframe**。

## 统一做法（照搬即可）

1. **HTML**：`ui/inner-pages/<name>.html` 的 `<main>` 内容内联到 `ui/index.html` 的 `#<name>-section`
   - 用 `.panel-heading` 取代内嵌页头（`air-page-header` / `devices-hero` / `proxy-hero`）
   - ⚠️ **页头里的功能按钮不能一起删**（代理页的 `#btn-test-latency` 就在页头里，删了 JS 会报 addEventListener of null）
2. **CSS**：把该页样式表加进 index.html（原先只在内嵌页里引用）；容器补
   `.main-content .<shell>{max-width:none;width:100%;margin:0;padding:0}`
3. **JS**：切到该页时**动态注入**该页脚本（各页 JS 零改造、天然按需）——
   `air-ui.js` 里的 `airPageJs` 映射 + `showSection` 注入 `<script>`
   - 顶层声明有冲突的文件（如 `air-monitor` / `air-devices` 都有顶层 `render`）必须**加 IIFE 包裹**
   - 轮询条件加本 section 可见性判断，切走就不请求

## 进度

- [x] **monitor（状态监测）** ✓ 数据/13 图表/11 温度项正常
- [x] **devices（连接设备）** ✓ 4 台在线数据正常
- [x] **proxyweb（代理设置）** ✓ 状态卡 + 节点/分流/规则齐全，`#btn-test-latency` 已保留
- [x] **chargeweb（电池设置）** ✓ 由 air-charge.js 挂载，60% 电量等正常
- [x] **clashui（系统设置）** ✓ 2026-09-23 完成 —— 自带样式抽成 `air-system.css`、脚本抽成 `air-system.js`；
      iframe 0；SFP 开关实测可切换、改密码表单可交互、退出/重启/关机按钮已绑定；零 JS 报错
- [ ] clashweb → sim.html（网络与 SIM）49KB 原厂页
- [ ] tfcweb → liuliang.html（流量管理）48KB 原厂页
- [ ] usbmodeweb → z50_air_wifi.html（WiFi 设置）39KB 原厂页
- [ ] band / speedtest —— 无导航项（遗留页），无需内联

## ⚠️ 发现一个既有问题（非本次引入）

`atcommand`（快捷调试）**在导航里有入口，但没有对应的 section 容器** —— 9/21 的备份版就是这样。
`airSections` 里也没有它（只有 11 个），点它等同于访问不存在的 section。
需要你确认：这个页面是废弃了（那就把导航项也去掉），还是要有内容（那我要知道它该放什么）。

## 踩过的坑（务必照做）

1. **绝不要写 `io.open(p,'w').write(load(p)...)`** —— Python 先截断再求值，会把文件清空（本会话因此清空过 index.html，靠 Downloads 里的 v2.13 备份才恢复）
2. **正则别用非贪婪去匹配 `<main>` 或 `<section>`** —— 页面内部有嵌套标签，会提前截断（代理页因此丢过 29 个元素、结构断裂）。提取用贪婪、替换用「下一个 section 起点」做右边界
3. **air-ui.js 里插语句要在完整语句边界**，否则 `const loc=if(...)` 语法错误 → 首页导航全挂
4. **改完 JS 先 `node --check`**，再 push
5. **adb push 别吞输出**（曾被 `>/dev/null 2>&1` 掩盖过静默失败）
6. 每次内联后校验：该 section 的 iframe 数为 0、JS 引用的元素都在、切页无 pageerror
