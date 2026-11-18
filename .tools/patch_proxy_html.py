# -*- coding: utf-8 -*-
p = r"C:\Users\19835\Desktop\SZ50_AIR_远程工具\ui\templates\settings\proxy.html"
with open(p, 'r', encoding='utf-8') as f:
    text = f.read()

# 1. 在节点管理卡片右上角增加【自动选优】主开关
old_actions = """        <div class="node-manage-actions">
          <button id="btn-ping-all" class="action-btn small-btn" type="button">⚡ 全部测速</button>
          <button id="btn-clear-all" class="action-btn small-btn danger-btn" type="button">🗑️ 清空列表</button>
        </div>"""

new_actions = """        <div class="node-manage-actions">
          <div class="auto-best-switch-wrap" title="开启后，在测速或刷新/更新订阅后将自动选择切换至延迟最低的可用节点">
            <span class="auto-best-switch-label">自动选优</span>
            <label class="toggle-switch small-switch">
              <input type="checkbox" id="auto-best-toggle" checked>
              <span class="slider"></span>
            </label>
          </div>
          <button id="btn-ping-all" class="action-btn small-btn" type="button">⚡ 全部测速</button>
          <button id="btn-clear-all" class="action-btn small-btn danger-btn" type="button">🗑️ 清空列表</button>
        </div>"""

assert old_actions in text, "old_actions not found"
text = text.replace(old_actions, new_actions, 1)

# 2. 订阅板块工具栏：按钮将全局选优改为全部测速
old_sub_tools = """            <div class="subs-toolbar-actions">
              <button id="btn-sub-auto-best" class="action-btn small-btn primary-action-btn" type="button" title="测试所有订阅下的节点延迟，并自动切换至最优节点">⚡ 全局选优</button>
              <button id="btn-sub-update" class="action-btn small-btn" type="button" title="依次全量更新所有订阅的最新节点">🔄 全部更新</button>
              <button id="btn-sub-clear" class="action-btn small-btn danger-btn" type="button" title="清空全部订阅源及归属节点">🗑️ 清空所有订阅</button>
            </div>"""

new_sub_tools = """            <div class="subs-toolbar-actions">
              <button id="btn-sub-ping-all" class="action-btn small-btn" type="button" title="对所有订阅源的节点进行测速（开启自动选优时测速后自动切换最优）">⚡ 全部测速</button>
              <button id="btn-sub-update" class="action-btn small-btn" type="button" title="依次全量更新所有订阅的最新节点（开启自动选优时刷新后自动选择最优）">🔄 全部更新</button>
              <button id="btn-sub-clear" class="action-btn small-btn danger-btn" type="button" title="清空全部订阅源及归属节点">🗑️ 清空所有订阅</button>
            </div>"""

assert old_sub_tools in text, "old_sub_tools not found"
text = text.replace(old_sub_tools, new_sub_tools, 1)

# 3. 彻底删除“特性与安全策略”卡片
old_info_panel = """    <!-- 规则与网络特性 -->
    <section class="proxy-card info-panel">
      <div class="card-title-row">
        <div class="title-with-icon">
          <span class="card-badge-icon">🛡️</span>
          <div>
            <h2>特性与安全策略</h2>
            <p class="card-subtitle">系统内核转发保障</p>
          </div>
        </div>
      </div>
      <ul class="feature-list">
        <li>
          <strong>全接口覆盖：</strong>
          Wi-Fi 局域网（热点设备）与 USB / 有线直连共享设备的全部外网 TCP 流量均由内核重定向至代理核心。
        </li>
        <li>
          <strong>智能分流保障：</strong>
          绕过大陆模式下，国内域名、大厂 CDN 与中国大陆 IP 自动直连，国外请求走代理加速，网速快且节省节点流量。
        </li>
        <li>
          <strong>内网白名单直连：</strong>
          局域网及保留网段（<code>192.168.0.0/16</code>、<code>10.0.0.0/8</code>、<code>172.16.0.0/12</code>）自动直连，不影响设备后台访问与内网互联。
        </li>
        <li>
          <strong>防回环与服务器穿透：</strong>
          节点服务器 IP 自动注入 iptables 白名单，代理通道流量直达服务器，杜绝死循环。
        </li>
        <li>
          <strong>故障安全回退：</strong>
          关闭代理或服务停止时，自动即时清理重定向规则，恢复纯蜂窝直连，保障不断网。
        </li>
      </ul>
    </section>"""

assert old_info_panel in text, "old_info_panel not found"
text = text.replace(old_info_panel, "", 1)

# 4. 更新版本号为 v=3.3
text = text.replace('air-proxy.css?v=3.2', 'air-proxy.css?v=3.3')
text = text.replace('air-proxy.js?v=3.2', 'air-proxy.js?v=3.3')

with open(p, 'w', encoding='utf-8') as f:
    f.write(text)

print("Updated proxy.html successfully.")
