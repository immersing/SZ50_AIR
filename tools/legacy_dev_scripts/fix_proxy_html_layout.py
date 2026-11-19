# -*- coding: utf-8 -*-
p = r"C:\Users\19835\Desktop\SZ50_AIR_远程工具\ui\templates\settings\proxy.html"
with open(p, 'r', encoding='utf-8') as f:
    text = f.read()

# 1. 标题行：右侧放置【自动选优】滑块开关
old_title_row = """      <div class="card-title-row">
        <div class="title-with-icon">
          <span class="card-badge-icon">📋</span>
          <div>
            <h2>节点管理与导入</h2>
            <p class="card-subtitle">支持分类管理、一键全更新、全删除、测速选优与快速切换</p>
          </div>
        </div>

      </div>"""

new_title_row = """      <div class="card-title-row">
        <div class="title-with-icon">
          <span class="card-badge-icon">📋</span>
          <div>
            <h2>节点管理与导入</h2>
            <p class="card-subtitle">支持多订阅源并列、二级目录折叠、测速与快速切换</p>
          </div>
        </div>
        <div class="auto-best-switch-wrap" title="开启后，在拉取或更新订阅刷新节点后自动选择切换至延迟最低的可用节点">
          <span class="auto-best-switch-label">自动选优</span>
          <label class="toggle-switch small-switch">
            <input type="checkbox" id="auto-best-toggle" checked>
            <span class="slider"></span>
          </label>
        </div>
      </div>"""

assert old_title_row in text, "old_title_row not found"
text = text.replace(old_title_row, new_title_row, 1)

# 2. 分类栏右侧：纯粹放【⚡ 全部测速】和【🔄 全部更新】两个按钮
old_category_bar = """        <!-- 类别筛选控制栏 -->
        <div class="node-category-bar">
          <div class="category-tabs">
            <button type="button" class="cat-tab-btn active" id="cat-tab-sub">📡 订阅节点 (<span id="sub-node-count">0</span>)</button>
            <button type="button" class="cat-tab-btn" id="cat-tab-custom">📝 自定义节点 (<span id="custom-node-count">0</span>)</button>
            <button type="button" class="cat-tab-btn" id="cat-tab-all">全部 (<span id="node-count">0</span>)</button>
          </div>
          <div class="category-bar-actions">
            <div class="auto-best-switch-wrap" title="开启后，在测速或刷新/更新订阅后将自动切换至延迟最低的可用节点">
              <span class="auto-best-switch-label">自动选优</span>
              <label class="toggle-switch small-switch">
                <input type="checkbox" id="auto-best-toggle" checked>
                <span class="slider"></span>
              </label>
            </div>
            <button id="btn-sub-ping-all" class="action-btn small-btn" type="button" title="对所有节点并发测速（开启自动选优时自动切换最优）">⚡ 全部测速</button>
            <button id="btn-sub-update" class="action-btn small-btn" type="button" title="依次全量更新所有订阅的最新节点（开启自动选优时自动切换最优）">🔄 全部更新</button>
          </div>
        </div>"""

new_category_bar = """        <!-- 类别筛选控制栏 -->
        <div class="node-category-bar">
          <div class="category-tabs">
            <button type="button" class="cat-tab-btn active" id="cat-tab-sub">📡 订阅节点 (<span id="sub-node-count">0</span>)</button>
            <button type="button" class="cat-tab-btn" id="cat-tab-custom">📝 自定义节点 (<span id="custom-node-count">0</span>)</button>
            <button type="button" class="cat-tab-btn" id="cat-tab-all">全部 (<span id="node-count">0</span>)</button>
          </div>
          <div class="category-bar-actions">
            <button id="btn-sub-ping-all" class="action-btn small-btn" type="button" title="对所有订阅节点并发测速（只测速，不切换活动节点）">⚡ 全部测速</button>
            <button id="btn-sub-update" class="action-btn small-btn" type="button" title="依次全量更新所有订阅的最新节点">🔄 全部更新</button>
          </div>
        </div>"""

assert old_category_bar in text, "old_category_bar not found"
text = text.replace(old_category_bar, new_category_bar, 1)

# 3. 升级版本号为 v=3.5
text = text.replace('air-proxy.css?v=3.3', 'air-proxy.css?v=3.5')
text = text.replace('air-proxy.js?v=3.3', 'air-proxy.js?v=3.5')

with open(p, 'w', encoding='utf-8') as f:
    f.write(text)

print("Updated proxy.html successfully.")
