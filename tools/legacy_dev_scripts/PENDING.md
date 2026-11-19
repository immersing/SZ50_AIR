# 待办（按用户 2026-09-25 晚交代，下次接着做）

## 1. 「DNS 隧道解析」开关名称旁加提示

用户原话：「你加一个（节点无 udp 转发时需关闭）在旁边就可以」

- 位置：`ui/index.html` 里 `udp-row-dns-tunnel` 那一行的开关名，改成
  `DNS 隧道解析 (节点无 UDP 转发时需关闭)` —— 与现有命名风格一致（前置条件/依赖写进名称）。
- 同步：`ui/templates/settings/proxy.html` → 跑 `python ui/build_inner.py`。
- 版本号：`ui/air-ui.js` 里 `airProxy` 的 `air-proxy.js?v=N` 不用动（只改 HTML），
  但 `ui/index.html` 里的 `air-ui.js?v=N` **要 +1**（index.html 自身变了也得击穿缓存）。
- 部署：push `ui/index.html` 到 `/webui/index.html`，核对 md5。
- README：场景/开关表处提一句该提示。

## 2. 已知风险（用户问过，暂不处理）

节点不支持 UDP 转发时，DNS 隧道（境外域名经隧道解析到 1.1.1.1）会**完全解析失败** ——
因为国内那台解析器配了 `skipFallback: true`，不在兜底列表里，没有备选。
用户明确说**不用加自动兜底**，靠手动关开关应对，所以只在开关名旁加提示即可。
