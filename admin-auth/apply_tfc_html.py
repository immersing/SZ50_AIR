import re

def update_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    # 1. 替换 metrics-row
    # 查找 <div class="metrics-row"> 到 <!-- 近30天趋势图表 或 <!-- 7天周期切换
    idx_m = content.find('<div class="metrics-row">')
    idx_w = content.find('<!-- 7天周期切换与周轮换控制器 -->')
    if idx_m == -1 or idx_w == -1:
        print(f"Skipping {filepath}, markers not found: idx_m={idx_m}, idx_w={idx_w}")
        return

    new_metrics = '''<div class="metrics-row">
                <!-- 当月流量 -->
                <div class="metric-col">
                    <div class="metric-head-row">
                        <span class="metric-kicker">当月流量</span>
                        <strong class="metric-head-total" id="month-total-badge">--</strong>
                    </div>
                    <div class="breakdown-grid">
                        <div class="breakdown-card card-direct">
                            <div class="breakdown-card-title"><span class="pill-dot dot-direct"></span>直连通道</div>
                            <div class="breakdown-card-body">
                                <span>↓ <b id="month-direct-rx">--</b></span>
                                <span>↑ <b id="month-direct-tx">--</b></span>
                                <span class="breakdown-total">计: <strong id="month-direct-total">--</strong></span>
                            </div>
                        </div>
                        <div class="breakdown-card card-proxy">
                            <div class="breakdown-card-title"><span class="pill-dot dot-proxy"></span>代理通道</div>
                            <div class="breakdown-card-body">
                                <span>↓ <b id="month-proxy-rx">--</b></span>
                                <span>↑ <b id="month-proxy-tx">--</b></span>
                                <span class="breakdown-total">计: <strong id="month-proxy-total">--</strong></span>
                            </div>
                        </div>
                    </div>
                    <div id="month-result" class="stats-content-raw" style="display:none;"></div>
                    <div id="month-proxy-result" class="stats-content-raw" style="display:none;"></div>
                </div>

                <!-- 今日流量 -->
                <div class="metric-col">
                    <div class="metric-head-row">
                        <span class="metric-kicker">今日流量</span>
                        <strong class="metric-head-total" id="today-total-badge">--</strong>
                    </div>
                    <div class="breakdown-grid">
                        <div class="breakdown-card card-direct">
                            <div class="breakdown-card-title"><span class="pill-dot dot-direct"></span>直连通道</div>
                            <div class="breakdown-card-body">
                                <span>↓ <b id="today-direct-rx">--</b></span>
                                <span>↑ <b id="today-direct-tx">--</b></span>
                                <span class="breakdown-total">计: <strong id="today-direct-total">--</strong></span>
                            </div>
                        </div>
                        <div class="breakdown-card card-proxy">
                            <div class="breakdown-card-title"><span class="pill-dot dot-proxy"></span>代理通道</div>
                            <div class="breakdown-card-body">
                                <span>↓ <b id="today-proxy-rx">--</b></span>
                                <span>↑ <b id="today-proxy-tx">--</b></span>
                                <span class="breakdown-total">计: <strong id="today-proxy-total">--</strong></span>
                            </div>
                        </div>
                    </div>
                    <div id="today-result" class="stats-content-raw" style="display:none;"></div>
                    <div id="today-proxy-result" class="stats-content-raw" style="display:none;"></div>
                </div>
            </div>

            <div id="compare-alert" class="alert" style="display:none;"></div>

            '''

    # 2. 替换 chart-week-bar 和 charts-unified-grid
    idx_chart_end = content.find('<!-- 系统设置模块（滑块开关 + 流量限制设置） -->')
    if idx_chart_end == -1:
        idx_chart_end = content.find('class="setting-group"')

    assert idx_chart_end != -1, "Cannot find end of charts"

    new_chart_section = '''<!-- 7天周期切换与周轮换控制器 -->
            <div class="chart-week-bar">
                <div class="week-nav-actions">
                    <button type="button" class="week-nav-btn" id="week-prev-btn" title="查看上个七天">
                        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M15 18l-6-6 6-6"/></svg>
                        <span>上周</span>
                    </button>
                    <div class="week-range-badge">
                        <span class="week-text-main" id="week-range-text">-- ~ --</span>
                        <span class="week-text-tag is-current" id="week-tag">本周</span>
                    </div>
                    <button type="button" class="week-nav-btn" id="week-next-btn" title="查看下个七天" disabled>
                        <span>下周</span>
                        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M9 18l6-6-6-6"/></svg>
                    </button>
                    <button type="button" class="week-nav-btn week-now-btn" id="week-cur-btn" title="回到本周" style="display:none;">回到本周</button>
                </div>

                <!-- 周切换旁边的设备筛选控件 -->
                <div class="week-device-filter-wrap">
                    <label for="chart-device-select" class="week-filter-label">
                        <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.2" style="vertical-align: -1px; margin-right: 3px;"><rect x="2" y="3" width="20" height="14" rx="2" ry="2"></rect><line x1="8" y1="21" x2="16" y2="21"></line><line x1="12" y1="17" x2="12" y2="21"></line></svg>
                        <span>设备：</span>
                    </label>
                    <select id="chart-device-select" class="chart-device-dropdown">
                        <option value="">全部设备 (全机统计)</option>
                    </select>
                </div>

                <div class="chart-hint-swipe">
                    <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2"><path d="M7 16l-4-4m0 0l4-4m-4 4h18m-4 8l4-4m0 0l-4-4"/></svg>
                    <span>可左右滑动翻页 · 每周一轮换</span>
                </div>
            </div>

            <!-- 7天趋势图表合为一个网格区域（双柱分段二合一） -->
            <div class="charts-unified-grid" id="charts-unified-grid" style="grid-template-columns: 1fr;">
                <div class="chart-section chart-section-unified" id="chart-card-unified">
                    <div class="chart-title-row">
                        <div class="chart-title-group">
                            <strong id="chart-main-title">每日用量趋势 (7天)</strong>
                            <span class="channel-tag tag-direct" id="chart-device-tag">全机统计</span>
                        </div>
                        <div class="chart-legend chart-legend-four">
                            <span title="右柱下段"><span class="legend-dot rx-dot"></span>直连下载</span>
                            <span title="右柱上段"><span class="legend-dot rx-dot-proxy"></span>代理下载</span>
                            <span title="左柱下段"><span class="legend-dot tx-dot"></span>直连上传</span>
                            <span title="左柱上段"><span class="legend-dot tx-dot-proxy"></span>代理上传</span>
                        </div>
                    </div>
                    <div id="daily-traffic-chart" class="daily-chart-svg"></div>
                    <div id="daily-proxy-chart" style="display:none;"></div>
                </div>
            </div>
        </div>
        
        '''

    updated = content[:idx_m] + new_metrics + new_chart_section + content[idx_chart_end:]
    with open(filepath, 'w', encoding='utf-8', newline='\n') as f:
        f.write(updated)
    print(f"Successfully updated {filepath}")

for fp in [
    r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\ui\index.html',
    r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\ui\inner-pages\liuliang.html',
    r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\ui\templates\settings\liuliang.html'
]:
    update_file(fp)
