/* liuliang 页逻辑（从原内联脚本抽出）
   · IIFE 隔离：这些脚本有几十个顶层声明，不隔离会和其它分页/主界面冲突
   · DOMContentLoaded 拦截：脚本是「切到该页时才动态加载」的，那时该事件早已触发，
     拦截后改为立即执行，否则页面会停在初始的"读取中"状态 */
(function(){
  var _ael = document.addEventListener.bind(document), _wrap = true;
  document.addEventListener = function(t, fn, o){
    if (_wrap && t === 'DOMContentLoaded') {
      if (document.readyState === 'loading') { return _ael(t, fn, o); }
      try { fn(); } catch (e) { console.error('[page-init]', e); }
      return;
    }
    return _ael(t, fn, o);
  };

        // 页面加载时初始化数据
        let refreshInterval = 30; // 30秒刷新间隔
        let refreshTimer;
        let currentData = {}; // 初始化数据对象
        let timerStartTime; // 记录定时器开始时间
        
        function airLiuInit() {
                        timerStartTime = Date.now();
            startAutoRefresh();
            loadStats();
            loadDailyChart();
        }
        if (document.readyState === 'loading') { window.addEventListener('load', airLiuInit); } else { airLiuInit(); }
        
        // 自动刷新功能（每30秒静默自动更新，移除倒计时行）
        function startAutoRefresh() {
            clearInterval(refreshTimer);
            refreshTimer = setInterval(() => {
                if (!document.hidden) {
                                        loadStats();
                    loadDailyChart();
                }
            }, 30000);
        }
        
        // 静默更新
        function showRefreshSuccess() {
        }
        
        // 渲染统计数据
        function renderStatsData(data) {
            currentData = { ...currentData, ...data };
            
            // 更新流量数据原始节点
            const todayEl = document.getElementById('today-result');
            const monthEl = document.getElementById('month-result');
            if (todayEl) todayEl.textContent = data.today_result || '无数据';
            if (monthEl) monthEl.textContent = data.month_result || '无数据';

            const todayBadge = document.getElementById('today-total-badge');
            const monthBadge = document.getElementById('month-total-badge');
            if (todayBadge && (todayBadge.textContent === '--' || todayBadge.textContent === '') && data.today_result) {
                const m = data.today_result.match(/总计\s*([0-9.]+\s*[A-Za-z]+)/);
                todayBadge.textContent = m ? m[1] : data.today_result;
            }
            if (monthBadge && (monthBadge.textContent === '--' || monthBadge.textContent === '') && data.month_result) {
                const m = data.month_result.match(/总计\s*([0-9.]+\s*[A-Za-z]+)/);
                monthBadge.textContent = m ? m[1] : data.month_result;
            }
            
            // 更新限制状态与滑块
            const limitStatusEl = document.getElementById('limit-status');
            const switchLimitEl = document.getElementById('switch-limit');
            if (data.limit_enabled === "1") {
                if (limitStatusEl) { limitStatusEl.textContent = "已启用"; limitStatusEl.className = "status enabled"; }
                if (switchLimitEl) switchLimitEl.checked = true;
            } else {
                if (limitStatusEl) { limitStatusEl.textContent = "已禁用"; limitStatusEl.className = "status disabled"; }
                if (switchLimitEl) switchLimitEl.checked = false;
            }
            
            // 更新飞行模式状态与滑块
            const flightStatusEl = document.getElementById('flight-status');
            const switchFlightEl = document.getElementById('switch-flight');
            const isFlight = (data.flight_status || "").includes("已启用");
            if (flightStatusEl) {
                flightStatusEl.textContent = isFlight ? "已启用" : "已禁用";
                flightStatusEl.className = isFlight ? "status enabled" : "status disabled";
            }
            if (switchFlightEl) switchFlightEl.checked = isFlight;
            
            // 更新统计服务状态与滑块
            const vnstatdStatusEl = document.getElementById('vnstatd-status');
            const switchVnstatdEl = document.getElementById('switch-vnstatd');
            const isVnstatdRunning = (data.vnstatd_status === "运行中");
            if (isVnstatdRunning) {
                if (vnstatdStatusEl) { vnstatdStatusEl.textContent = "运行中"; vnstatdStatusEl.className = "status enabled"; }
                if (switchVnstatdEl) switchVnstatdEl.checked = true;
            } else {
                if (vnstatdStatusEl) { vnstatdStatusEl.textContent = "未运行"; vnstatdStatusEl.className = "status disabled"; }
                if (switchVnstatdEl) switchVnstatdEl.checked = false;
            }
            
            // 更新限制值输入框
            if (data.current_limit) {
                const limitValEl = document.getElementById('limit-value');
                if (limitValEl && document.activeElement !== limitValEl) {
                    limitValEl.value = data.current_limit;
                }
            }
            
            // 显示比较结果
            const compareAlert = document.getElementById('compare-alert');
            if (compareAlert) {
                if (data.compare_result) {
                    compareAlert.textContent = data.compare_result;
                    compareAlert.style.display = 'block';
                } else {
                    compareAlert.style.display = 'none';
                }
            }
        }

        // 初始化 WebSocket / SSE 流式推送
        function initTrafficStream() {
            if (typeof EventSource !== 'undefined') {
                try {
                    const es = new EventSource('/air-api/traffic/stream');
                    es.onmessage = function (e) {
                        try {
                            const data = JSON.parse(e.data);
                            if (data && data.today_result) {
                                renderStatsData(data);
                            }
                        } catch (err) {}
                    };
                    es.onerror = function () {};
                } catch (e) {}
            }
        }

        // 从后端加载统计数据 (兼容与初始触发)
        function loadStats() {
            fetch('/cgi-bin/traffic.cgi?action=get_stats')
                .then(response => {
                    if (!response.ok) {
                        throw new Error('网络请求失败: ' + response.status);
                    }
                    return response.json();
                })
                .then(data => {
                    renderStatsData(data);
                })
                .catch(error => {
                    console.error('加载数据失败:', error);
                });
        }

        // 周状态管理与图表数据缓存
        let currentWeekOffset = 0; // 0=本周, -1=上个7天, -2=上上个7天...
        let cachedRawDays = [];
        let cachedRawProxyDays = [];
        let weekControlsBound = false;

        // 计算自然周周一 (当地时间 00:00:00，周一为每周第 1 天，每周一轮换)
        function getWeekMonday(refDate, weekOffset = 0) {
            const d = new Date(refDate);
            const day = d.getDay(); // 0 周日, 1-6 周一~六
            const diff = d.getDate() - day + (day === 0 ? -6 : 1);
            const monday = new Date(d.getFullYear(), d.getMonth(), diff + weekOffset * 7, 0, 0, 0, 0);
            return monday;
        }

        function formatDateISO(d) {
            const y = d.getFullYear();
            const m = String(d.getMonth() + 1).padStart(2, '0');
            const day = String(d.getDate()).padStart(2, '0');
            return `${y}-${m}-${day}`;
        }

        // 设备筛选全局状态
        let selectedDeviceMac = '';
        let deviceListMap = {};
        let cachedDeviceTraffic = {};

        // 构建 7 天统一双柱分段数据（包含直连与代理的 rx 与 tx）
        function buildUnifiedWeekDays(cellRecords, proxyRecords, mondayDate, targetMac) {
            const dayNames = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'];
            const todayStr = formatDateISO(new Date());
            const list = [];

            // 如果选择了特定设备，从设备统计中获取用量
            const devInfo = targetMac ? cachedDeviceTraffic[targetMac] : null;

            for (let i = 0; i < 7; i++) {
                const cur = new Date(mondayDate);
                cur.setDate(mondayDate.getDate() + i);
                const dateStr = formatDateISO(cur);
                const shortDate = dateStr.substring(5); // MM-DD
                const dayName = dayNames[i];
                const isToday = (dateStr === todayStr);

                let direct_rx = 0, direct_tx = 0, proxy_rx = 0, proxy_tx = 0;

                if (!targetMac) {
                    // 全机统计
                    const cFound = (cellRecords || []).find(r => r && r.date === dateStr);
                    const pFound = (proxyRecords || []).find(r => r && r.date === dateStr);

                    const c_rx = cFound ? (cFound.rx_bytes || 0) : 0;
                    const c_tx = cFound ? (cFound.tx_bytes || 0) : 0;

                    proxy_rx = pFound ? (pFound.rx_bytes || 0) : 0;
                    proxy_tx = pFound ? (pFound.tx_bytes || 0) : 0;

                    direct_rx = Math.max(0, c_rx - proxy_rx);
                    direct_tx = Math.max(0, c_tx - proxy_tx);
                    // 若直连上传因统计差异被扣减为 0，从直连今日权威汇总兜底
                    if (isToday && direct_tx === 0 && window.__airDirectTodayTx > 0) {
                        direct_tx = window.__airDirectTodayTx;
                    }
                } else if (devInfo) {
                    // 设备专属统计：
                    // 1. 先从设备历史每日归档 devInfo.daily 中匹配该日期的记录
                    const dayRec = Array.isArray(devInfo.daily) ? devInfo.daily.find(r => r && r.date === dateStr) : null;
                    if (dayRec) {
                        direct_rx = dayRec.direct_down_bytes || 0;
                        direct_tx = dayRec.direct_up_bytes || 0;
                        proxy_rx = dayRec.proxy_down_bytes || 0;
                        proxy_tx = dayRec.proxy_up_bytes || 0;
                    }
                    // 2. 如果是今天，取该设备今日真实的实时增量（绝不使用历史总累计 devInfo.down_bytes！）
                    if (isToday) {
                        direct_rx = devInfo.today_direct_down_bytes || 0;
                        direct_tx = devInfo.today_direct_up_bytes || 0;
                        proxy_rx = devInfo.today_proxy_down_bytes || 0;
                        proxy_tx = devInfo.today_proxy_up_bytes || 0;
                    }
                }

                const total_rx = direct_rx + proxy_rx;
                const total_tx = direct_tx + proxy_tx;

                list.push({
                    date: dateStr,
                    shortDate: shortDate,
                    dayName: dayName,
                    isToday: isToday,
                    direct_rx: direct_rx,
                    direct_tx: direct_tx,
                    proxy_rx: proxy_rx,
                    proxy_tx: proxy_tx,
                    total_rx: total_rx,
                    total_tx: total_tx,
                    total_bytes: total_rx + total_tx,
                    hasData: (total_rx + total_tx) > 0
                });
            }
            return list;
        }

        // 核心渲染：每日用量趋势二合一双柱分段图
        // 规范：左柱显示上传流量（下直连上代理），右柱显示下载流量（下直连上代理）
        function renderUnified7DayChart(weekDays, containerId, animClass) {
            const container = document.getElementById(containerId);
            if (!container) return;
            container.style.position = 'relative';

            // 计算当前 7 天的最大柱高（单柱最大值：取 max(total_rx, total_tx)）
            let maxBarVal = 1024 * 1024 * 20; // 兜底 20MB
            weekDays.forEach(d => {
                const dayMax = Math.max(d.total_rx, d.total_tx);
                if (dayMax > maxBarVal) maxBarVal = dayMax;
            });
            maxBarVal = maxBarVal * 1.18; // 18% 顶部呼吸留白

            const svgHeight = 168;
            const svgWidth = 600;
            const padLeft = 65;
            const padRight = 15;
            const padTop = 16;
            const padBottom = 38;
            const plotWidth = svgWidth - padLeft - padRight;
            const plotHeight = svgHeight - padTop - padBottom;

            const barSlot = plotWidth / 7;
            const subBarWidth = 11.5; // 并排柱子宽度
            const subGap = 2.5;       // 双柱之间的微间隙

            let svg = `<svg id="unified-chart-svg" viewBox="0 0 ${svgWidth} ${svgHeight}" style="width:100%;height:auto;display:block;overflow:visible;" role="img" aria-label="双柱分段流量趋势图">`;

            // 水平参考线与 Y 轴刻度
            for (let i = 0; i <= 3; i++) {
                const y = padTop + (plotHeight / 3) * i;
                const val = maxBarVal * (1 - i / 3);
                svg += `<line x1="${padLeft}" y1="${y}" x2="${svgWidth - padRight}" y2="${y}" stroke="currentColor" stroke-opacity="0.12" stroke-dasharray="2,2"/>`;
                svg += `<text x="${padLeft - 6}" y="${y + 4}" text-anchor="end" font-size="10" fill="#94a3b8">${fmtBytesLocal(val)}</text>`;
            }

            // 槽位高亮光标背景（鼠标掠过时实时移动并高亮）
            svg += `<rect id="chart-slot-highlight" x="0" y="${padTop}" width="${barSlot * 0.94}" height="${plotHeight}" rx="4" fill="rgba(37, 99, 235, 0.08)" style="display:none; pointer-events:none; transition: x 0.08s ease-out;" />`;

            // 辅助函数：绘制四角平滑微圆角矩形柱（不含浏览器原生黄色 title 弹窗）
            function drawRoundedBar(x, y, w, h, fill, r = 1.5) {
                if (h <= 0) return '';
                const actualR = Math.min(r, h / 2, w / 2);
                return `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" rx="${actualR.toFixed(1)}" fill="${fill}"></rect>`;
            }

            // 7 天并排双柱分段渲染
            weekDays.forEach((d, idx) => {
                const cx = padLeft + barSlot * idx + barSlot / 2;

                // 左柱（上传）与右柱（下载）X 坐标
                const leftBarX = cx - subBarWidth - subGap / 2;
                const rightBarX = cx + subGap / 2;

                // 左柱：上传高度计算
                const h_dir_tx = (d.direct_tx / maxBarVal) * plotHeight;
                const h_prx_tx = (d.proxy_tx / maxBarVal) * plotHeight;

                // 右柱：下载高度计算
                const h_dir_rx = (d.direct_rx / maxBarVal) * plotHeight;
                const h_prx_rx = (d.proxy_rx / maxBarVal) * plotHeight;

                // 1. 今日槽位常驻轻高亮底色背景
                if (d.isToday) {
                    svg += `<rect x="${cx - barSlot * 0.44}" y="${padTop}" width="${barSlot * 0.88}" height="${plotHeight}" rx="4" fill="rgba(37, 99, 235, 0.05)" />`;
                }

                // 2. 左柱渲染（上传：下直连 #10b981，上代理 #f59e0b）
                if (d.total_tx === 0) {
                    const zeroY = padTop + plotHeight - 2;
                    svg += `<rect x="${leftBarX}" y="${zeroY}" width="${subBarWidth}" height="2" fill="rgba(148, 163, 184, 0.3)" rx="1"></rect>`;
                } else {
                    const hasBoth = (h_dir_tx > 0 && h_prx_tx > 0);
                    const segGap = hasBoth ? 0.8 : 0;

                    // 下方柱子（直连上传）
                    if (h_dir_tx > 0) {
                        const y_dir = padTop + plotHeight - h_dir_tx;
                        svg += drawRoundedBar(leftBarX, y_dir, subBarWidth, h_dir_tx, '#10b981', 1.5);
                    }
                    // 上方柱子（代理上传）
                    if (h_prx_tx > 0) {
                        const y_prx = padTop + plotHeight - h_dir_tx - h_prx_tx - segGap;
                        svg += drawRoundedBar(leftBarX, y_prx, subBarWidth, h_prx_tx, '#f59e0b', 1.5);
                    }
                }

                // 3. 右柱渲染（下载：下直连 #2563eb，上代理 #8b5cf6）
                if (d.total_rx === 0) {
                    const zeroY = padTop + plotHeight - 2;
                    svg += `<rect x="${rightBarX}" y="${zeroY}" width="${subBarWidth}" height="2" fill="rgba(148, 163, 184, 0.3)" rx="1"></rect>`;
                } else {
                    const hasBoth = (h_dir_rx > 0 && h_prx_rx > 0);
                    const segGap = hasBoth ? 0.8 : 0;

                    // 下方柱子（直连下载）
                    if (h_dir_rx > 0) {
                        const y_dir = padTop + plotHeight - h_dir_rx;
                        svg += drawRoundedBar(rightBarX, y_dir, subBarWidth, h_dir_rx, '#2563eb', 1.5);
                    }
                    // 上方柱子（代理下载）
                    if (h_prx_rx > 0) {
                        const y_prx = padTop + plotHeight - h_dir_rx - h_prx_rx - segGap;
                        svg += drawRoundedBar(rightBarX, y_prx, subBarWidth, h_prx_rx, '#8b5cf6', 1.5);
                    }
                }

                // 4. X 轴文字标注：MM-DD 与星期几
                const textColor = d.isToday ? '#2563eb' : '#64748b';
                const subColor = d.isToday ? '#2563eb' : '#94a3b8';
                const weight = d.isToday ? '700' : 'normal';

                svg += `<text x="${cx}" y="${svgHeight - 20}" text-anchor="middle" font-size="10.5" font-weight="${weight}" fill="${textColor}">${d.shortDate}</text>`;
                svg += `<text x="${cx}" y="${svgHeight - 6}" text-anchor="middle" font-size="9" font-weight="${weight}" fill="${subColor}">${d.dayName}${d.isToday ? '·今' : ''}</text>`;

                // 5. 顶层透明感应覆盖层（全天槽位感应，灵敏响应鼠标 hover）
                const slotX = padLeft + barSlot * idx;
                svg += `<rect class="chart-hover-slot" data-idx="${idx}" x="${slotX}" y="${padTop}" width="${barSlot}" height="${plotHeight + 35}" fill="transparent" style="cursor:pointer;" />`;
            });

            svg += '</svg>';

            // 附带专属数据弹窗 Tooltip 容器
            let tipEl = container.querySelector('.traffic-chart-tooltip');
            if (!tipEl) {
                tipEl = document.createElement('div');
                tipEl.className = 'traffic-chart-tooltip';
                container.appendChild(tipEl);
            }

            container.innerHTML = svg;
            container.appendChild(tipEl);

            // 鼠标掠过交互监听
            const svgEl = container.querySelector('svg');
            const highlightRect = container.querySelector('#chart-slot-highlight');

            function showDayTooltip(idx, e) {
                const d = weekDays[idx];
                if (!d || !tipEl) return;

                // 移动并显示高亮条
                if (highlightRect) {
                    const hX = padLeft + barSlot * idx + (barSlot * 0.03);
                    highlightRect.setAttribute('x', hX.toFixed(1));
                    highlightRect.style.display = 'block';
                }

                // 构建气泡内容（对标信道雷达图谱）
                tipEl.innerHTML = `
                    <div class="traffic-tip-header">
                        <div class="traffic-tip-date">
                            <span>${d.date} (${d.dayName})</span>
                            ${d.isToday ? '<span class="traffic-tip-badge-today">今日</span>' : ''}
                        </div>
                        <div class="traffic-tip-total">${d.total_bytes === 0 ? '暂无用量记录' : '总计 ' + fmtBytesLocal(d.total_bytes)}</div>
                    </div>
                    <div class="traffic-tip-section">
                        <div class="traffic-tip-sec-title">
                            <span>左柱 · 上传流量</span>
                            <span>${fmtBytesLocal(d.total_tx)}</span>
                        </div>
                        <div class="traffic-tip-row">
                            <span class="traffic-tip-label"><span class="traffic-tip-dot" style="background:#10b981;"></span>直连上传</span>
                            <span class="traffic-tip-val">${fmtBytesLocal(d.direct_tx)}</span>
                        </div>
                        <div class="traffic-tip-row">
                            <span class="traffic-tip-label"><span class="traffic-tip-dot" style="background:#f59e0b;"></span>代理上传</span>
                            <span class="traffic-tip-val">${fmtBytesLocal(d.proxy_tx)}</span>
                        </div>
                    </div>
                    <div class="traffic-tip-section" style="border-top:1px dashed rgba(226, 232, 240, 0.8); padding-top:5px; margin-top:5px;">
                        <div class="traffic-tip-sec-title">
                            <span>右柱 · 下载流量</span>
                            <span>${fmtBytesLocal(d.total_rx)}</span>
                        </div>
                        <div class="traffic-tip-row">
                            <span class="traffic-tip-label"><span class="traffic-tip-dot" style="background:#2563eb;"></span>直连下载</span>
                            <span class="traffic-tip-val">${fmtBytesLocal(d.direct_rx)}</span>
                        </div>
                        <div class="traffic-tip-row">
                            <span class="traffic-tip-label"><span class="traffic-tip-dot" style="background:#8b5cf6;"></span>代理下载</span>
                            <span class="traffic-tip-val">${fmtBytesLocal(d.proxy_rx)}</span>
                        </div>
                    </div>
                `;

                tipEl.style.display = 'block';

                // 定位计算与溢出保护
                const cBox = container.getBoundingClientRect();
                let left = e.clientX - cBox.left + 14;
                let top = e.clientY - cBox.top - 20;

                if (left + 225 > cBox.width) {
                    left = e.clientX - cBox.left - 235;
                }
                if (left < 8) left = 8;
                if (top < 6) top = 6;

                tipEl.style.left = left + 'px';
                tipEl.style.top = top + 'px';
            }

            function hideDayTooltip() {
                if (tipEl) tipEl.style.display = 'none';
                if (highlightRect) highlightRect.style.display = 'none';
            }

            // 监听槽位交互
            container.querySelectorAll('.chart-hover-slot').forEach(slot => {
                slot.addEventListener('mouseenter', (e) => {
                    const idx = parseInt(slot.dataset.idx, 10);
                    showDayTooltip(idx, e);
                });
                slot.addEventListener('mousemove', (e) => {
                    const idx = parseInt(slot.dataset.idx, 10);
                    showDayTooltip(idx, e);
                });
            });

            if (svgEl) {
                svgEl.addEventListener('mouseleave', hideDayTooltip);
            }

            if (animClass) {
                container.classList.remove('chart-slide-in-right', 'chart-slide-in-left');
                void container.offsetWidth;
                container.classList.add(animClass);
                setTimeout(() => {
                    container.classList.remove('chart-slide-in-right', 'chart-slide-in-left');
                }, 260);
            }
        }

        // 统一渲染周图表（双柱分段二合一）
        function renderAllWeekCharts(animClass) {
            const today = new Date();
            const monday = getWeekMonday(today, currentWeekOffset);

            const unified7 = buildUnifiedWeekDays(cachedRawDays, cachedRawProxyDays, monday, selectedDeviceMac);

            // 更新周进度条与范围显示
            const monStr = unified7[0].shortDate;
            const sunStr = unified7[6].shortDate;
            const rangeEl = document.getElementById('week-range-text');
            const tagEl = document.getElementById('week-tag');
            const prevBtn = document.getElementById('week-prev-btn');
            const nextBtn = document.getElementById('week-next-btn');
            const curBtn = document.getElementById('week-cur-btn');
            const titleEl = document.getElementById('chart-main-title');
            const devTagEl = document.getElementById('chart-device-tag');

            if (rangeEl) rangeEl.textContent = `${monStr} ~ ${sunStr}`;
            if (tagEl) {
                if (currentWeekOffset === 0) {
                    tagEl.textContent = '本周';
                    tagEl.className = 'week-text-tag is-current';
                } else if (currentWeekOffset === -1) {
                    tagEl.textContent = '上周';
                    tagEl.className = 'week-text-tag is-past';
                } else {
                    tagEl.textContent = Math.abs(currentWeekOffset) + '周前';
                    tagEl.className = 'week-text-tag is-past';
                }
            }
            if (nextBtn) {
                nextBtn.disabled = (currentWeekOffset >= 0);
            }
            if (curBtn) {
                curBtn.style.display = (currentWeekOffset < 0) ? 'inline-flex' : 'none';
            }

            if (titleEl) {
                if (selectedDeviceMac && deviceListMap[selectedDeviceMac]) {
                    titleEl.textContent = `每日用量 · ${deviceListMap[selectedDeviceMac]}`;
                } else {
                    titleEl.textContent = '每日用量 · 全部设备';
                }
            }
            if (devTagEl) {
                if (selectedDeviceMac) {
                    const dev = cachedDeviceTraffic[selectedDeviceMac];
                    const totalStr = dev ? fmtBytesLocal((dev.down_bytes || 0) + (dev.up_bytes || 0)) : '--';
                    devTagEl.textContent = `累计总量 ${totalStr}`;
                    devTagEl.className = 'channel-tag tag-proxy';
                } else {
                    devTagEl.textContent = '全机统计';
                    devTagEl.className = 'channel-tag tag-direct';
                }
            }

            // 渲染二合一双柱分段图
            renderUnified7DayChart(unified7, 'daily-traffic-chart', animClass);
        }

        // 周分页切换
        function navigateWeek(delta, animClass) {
            if (delta > 0 && currentWeekOffset >= 0) return;
            currentWeekOffset += delta;
            const anim = animClass || (delta < 0 ? 'chart-slide-in-right' : 'chart-slide-in-left');
            renderAllWeekCharts(anim);
        }

        function resetToCurrentWeek() {
            if (currentWeekOffset === 0) return;
            currentWeekOffset = 0;
            renderAllWeekCharts('chart-slide-in-left');
        }

        // 初始化设备筛选下拉菜单
        async function initDeviceDropdown() {
            const select = document.getElementById('chart-device-select');
            if (!select) return;

            try {
                const [devRes, tfcRes] = await Promise.all([
                    fetch('/air-api/devices').then(r => r.ok ? r.json() : { devices: [] }).catch(() => ({ devices: [] })),
                    fetch('/air-api/traffic').then(r => r.ok ? r.json() : { clients: [] }).catch(() => ({ clients: [] }))
                ]);

                const devices = Array.isArray(devRes.devices) ? devRes.devices : [];
                const clients = Array.isArray(tfcRes.clients) ? tfcRes.clients : [];

                deviceListMap = {};
                cachedDeviceTraffic = {};

                clients.forEach(c => {
                    if (c.mac) cachedDeviceTraffic[c.mac] = c;
                });

                // 以权威设备列表为核心，按在线优先排序
                const sortedDevs = [...devices].sort((a, b) => {
                    if (Boolean(a.online) !== Boolean(b.online)) {
                        return a.online ? -1 : 1;
                    }
                    return 0;
                });

                const seenNames = new Set();
                const options = ['<option value="">全部设备 (全机统计)</option>'];

                sortedDevs.forEach(d => {
                    if (!d.mac) return;
                    const rawNote = (d.note || '').trim();
                    const baseName = rawNote || (d.source === 'usb' ? 'USB设备' : (d.addresses && d.addresses[0] ? d.addresses[0] : d.mac));
                    
                    // 同名设备去重（保留当前在线/权威设备，拒绝重复项）
                    const normName = baseName.toLowerCase();
                    if (seenNames.has(normName)) return;
                    seenNames.add(normName);

                    deviceListMap[d.mac] = baseName;

                    const ip = (d.addresses && d.addresses[0]) || (cachedDeviceTraffic[d.mac] && cachedDeviceTraffic[d.mac].ip) || '';
                    const ipPart = ip ? ` (${ip})` : '';
                    const statusPart = d.online ? ' · 在线' : ' · 离线';

                    options.push(`<option value="${d.mac}">${baseName}${ipPart}${statusPart}</option>`);
                });

                select.innerHTML = options.join('');
                select.value = selectedDeviceMac || '';

                select.addEventListener('change', function() {
                    selectedDeviceMac = this.value;
                    renderAllWeekCharts();
                });
            } catch (e) {
                console.warn('Failed to populate device dropdown:', e);
            }
        }

        function initWeekControls() {
            if (weekControlsBound) return;
            weekControlsBound = true;

            initDeviceDropdown();

            const prevBtn = document.getElementById('week-prev-btn');
            const nextBtn = document.getElementById('week-next-btn');
            const curBtn = document.getElementById('week-cur-btn');

            if (prevBtn) {
                prevBtn.addEventListener('click', () => navigateWeek(-1, 'chart-slide-in-right'));
            }
            if (nextBtn) {
                nextBtn.addEventListener('click', () => navigateWeek(1, 'chart-slide-in-left'));
            }
            if (curBtn) {
                curBtn.addEventListener('click', resetToCurrentWeek);
            }

            // 图表支持左右滑动手势
            const grid = document.getElementById('charts-unified-grid') || document.querySelector('.charts-unified-grid');
            if (grid) {
                let touchStartX = 0, touchStartY = 0;
                grid.addEventListener('touchstart', (e) => {
                    if (e.touches.length === 1) {
                        touchStartX = e.touches[0].clientX;
                        touchStartY = e.touches[0].clientY;
                    }
                }, { passive: true });

                grid.addEventListener('touchend', (e) => {
                    if (e.changedTouches.length === 1) {
                        const deltaX = e.changedTouches[0].clientX - touchStartX;
                        const deltaY = e.changedTouches[0].clientY - touchStartY;
                        if (Math.abs(deltaX) > 40 && Math.abs(deltaX) > Math.abs(deltaY) * 1.5) {
                            if (deltaX > 0) {
                                navigateWeek(-1, 'chart-slide-in-right');
                            } else {
                                navigateWeek(1, 'chart-slide-in-left');
                            }
                        }
                    }
                }, { passive: true });
            }
        }

        // 加载历史图表数据与全机/直连/代理用量统计
        function loadDailyChart() {
            const chartBox = document.getElementById('daily-traffic-chart');
            const proxyChartBox = document.getElementById('daily-proxy-chart');
            const todayProxyEl = document.getElementById('today-proxy-result');
            const monthProxyEl = document.getElementById('month-proxy-result');

            fetch('/air-api/traffic/daily', { cache: 'no-store' })
                .then(res => res.json())
                .then(data => {
                    if (data.ok) {
                        const days = data.days || [];
                        const proxyDays = data.proxy_days || [];
                        cachedRawDays = days;
                        cachedRawProxyDays = proxyDays;

                        const pToday = data.proxy_today || {};
                        const pMonth = data.proxy_month || {};

                        const pTodayRx = pToday.rx_bytes || 0;
                        const pTodayTx = pToday.tx_bytes || 0;
                        const pTodayTotal = pToday.total_bytes || (pTodayRx + pTodayTx);

                        const pMonthRx = pMonth.rx_bytes || 0;
                        const pMonthTx = pMonth.tx_bytes || 0;
                        const pMonthTotal = pMonth.total_bytes || (pMonthRx + pMonthTx);

                        const now = new Date();
                        const localTodayStr = now.getFullYear() + '-' + String(now.getMonth() + 1).padStart(2, '0') + '-' + String(now.getDate()).padStart(2, '0');
                        const todayStr = pToday.date || localTodayStr;
                        const monthPrefix = pMonth.date || todayStr.substring(0, 7);

                        // 从蜂窝统计中提取今日与当月 (优先后端聚合，兼容旧前端回退)
                        const cTodayItem = days.find(d => d.date === todayStr);
                        const cTodayRx = data.cellular_today ? data.cellular_today.rx_bytes : (cTodayItem ? (cTodayItem.rx_bytes || 0) : 0);
                        const cTodayTx = data.cellular_today ? data.cellular_today.tx_bytes : (cTodayItem ? (cTodayItem.tx_bytes || 0) : 0);
                        const cTodayTotal = data.cellular_today ? data.cellular_today.total_bytes : (cTodayItem ? (cTodayItem.total_bytes || (cTodayRx + cTodayTx)) : 0);

                        let cMonthRx = data.cellular_month ? data.cellular_month.rx_bytes : 0;
                        let cMonthTx = data.cellular_month ? data.cellular_month.tx_bytes : 0;
                        let cMonthTotal = data.cellular_month ? data.cellular_month.total_bytes : 0;
                        if (!data.cellular_month) {
                            days.forEach(d => {
                                if (d.date && d.date.startsWith(monthPrefix)) {
                                    cMonthRx += (d.rx_bytes || 0);
                                    cMonthTx += (d.tx_bytes || 0);
                                    cMonthTotal += (d.total_bytes || ((d.rx_bytes || 0) + (d.tx_bytes || 0)));
                                }
                            });
                        }

                        // 直连统计：优先直接读取后端高精度计算值 (蜂窝 - 真实代理节点IP流量)
                        const dTodayRx = data.direct_today ? data.direct_today.rx_bytes : Math.max(0, cTodayRx - pTodayRx);
                        const dTodayTx = data.direct_today ? data.direct_today.tx_bytes : Math.max(0, cTodayTx - pTodayTx);
                        window.__airDirectTodayTx = dTodayTx;
                        const dTodayTotal = data.direct_today ? data.direct_today.total_bytes : (dTodayRx + dTodayTx);

                        const dMonthRx = data.direct_month ? data.direct_month.rx_bytes : Math.max(0, cMonthRx - pMonthRx);
                        const dMonthTx = data.direct_month ? data.direct_month.tx_bytes : Math.max(0, cMonthTx - pMonthTx);
                        const dMonthTotal = data.direct_month ? data.direct_month.total_bytes : (dMonthRx + dMonthTx);

                        // 更新今日卡片
                        const todayBadge = document.getElementById('today-total-badge');
                        if (todayBadge) todayBadge.textContent = fmtBytesLocal(cTodayTotal > 0 ? cTodayTotal : (dTodayTotal + pTodayTotal));
                        const tDRx = document.getElementById('today-direct-rx'); if (tDRx) tDRx.textContent = fmtBytesLocal(dTodayRx);
                        const tDTx = document.getElementById('today-direct-tx'); if (tDTx) tDTx.textContent = fmtBytesLocal(dTodayTx);
                        const tDTotal = document.getElementById('today-direct-total'); if (tDTotal) tDTotal.textContent = fmtBytesLocal(dTodayTotal);
                        const tPRx = document.getElementById('today-proxy-rx'); if (tPRx) tPRx.textContent = fmtBytesLocal(pTodayRx);
                        const tPTx = document.getElementById('today-proxy-tx'); if (tPTx) tPTx.textContent = fmtBytesLocal(pTodayTx);
                        const tPTotal = document.getElementById('today-proxy-total'); if (tPTotal) tPTotal.textContent = fmtBytesLocal(pTodayTotal);

                        // 更新当月卡片
                        const monthBadge = document.getElementById('month-total-badge');
                        if (monthBadge) monthBadge.textContent = fmtBytesLocal(cMonthTotal > 0 ? cMonthTotal : (dMonthTotal + pMonthTotal));
                        const mDRx = document.getElementById('month-direct-rx'); if (mDRx) mDRx.textContent = fmtBytesLocal(dMonthRx);
                        const mDTx = document.getElementById('month-direct-tx'); if (mDTx) mDTx.textContent = fmtBytesLocal(dMonthTx);
                        const mDTotal = document.getElementById('month-direct-total'); if (mDTotal) mDTotal.textContent = fmtBytesLocal(dMonthTotal);
                        const mPRx = document.getElementById('month-proxy-rx'); if (mPRx) mPRx.textContent = fmtBytesLocal(pMonthRx);
                        const mPTx = document.getElementById('month-proxy-tx'); if (mPTx) mPTx.textContent = fmtBytesLocal(pMonthTx);
                        const mPTotal = document.getElementById('month-proxy-total'); if (mPTotal) mPTotal.textContent = fmtBytesLocal(pMonthTotal);

                        // 保持兼容旧节点文本
                        if (todayProxyEl) todayProxyEl.textContent = `下载: ${fmtBytesLocal(pTodayRx)} 上传: ${fmtBytesLocal(pTodayTx)} 总计: ${fmtBytesLocal(pTodayTotal)}`;
                        if (monthProxyEl) monthProxyEl.textContent = `下载: ${fmtBytesLocal(pMonthRx)} 上传: ${fmtBytesLocal(pMonthTx)} 总计: ${fmtBytesLocal(pMonthTotal)}`;

                        // 渲染7天柱状图与绑定周翻页控件
                        initWeekControls();
                        renderAllWeekCharts();
                    } else {
                        if (chartBox) chartBox.innerHTML = '<div class="chart-empty">暂无历史数据</div>';
                        if (proxyChartBox) proxyChartBox.innerHTML = '<div class="chart-empty">暂无代理历史记录</div>';
                    }
                })
                .catch(() => {
                    if (chartBox) chartBox.innerHTML = '<div class="chart-empty">流量历史图表加载中…</div>';
                    if (proxyChartBox) proxyChartBox.innerHTML = '<div class="chart-empty">代理历史图表加载中…</div>';
                });
        }

        function fmtBytesLocal(bytes) {
            const gb = bytes / (1024 * 1024 * 1024);
            if (gb >= 0.1) return gb.toFixed(2) + ' GiB';
            const mb = bytes / (1024 * 1024);
            return mb.toFixed(1) + ' MiB';
        }

        
        // 设置流量限制
        document.getElementById('set-limit').addEventListener('click', function() {
            const limitValue = document.getElementById('limit-value').value;
            
            if (isNaN(limitValue) || parseFloat(limitValue) <= 0) {
                showToast('请输入大于0的数字', 'error');
                return;
            }
            
            fetch('/cgi-bin/traffic.cgi', {
                method: 'POST',
                headers: { 
                    'Content-Type': 'application/x-www-form-urlencoded' 
                },
                body: `action=set_limit&limit=${encodeURIComponent(limitValue)}`
            })
            .then(response => response.json())
            .then(data => {
                showToast(data.message);
                setTimeout(loadStats, 1000);
            })
            .catch(error => {
                showToast('设置失败', 'error');
                console.error('Error:', error);
            });
        });
        
        // 滑块开关直接控制流量限制（彻底移除冲突的切换模式按钮）
        const switchLimitEl = document.getElementById('switch-limit');
        if (switchLimitEl) {
            switchLimitEl.addEventListener('change', function() {
                const sw = this;
                sw.disabled = true;
                showToast('切换中...', 'processing');
                
                fetch('/cgi-bin/traffic.cgi', {
                    method: 'POST',
                    headers: { 
                        'Content-Type': 'application/x-www-form-urlencoded' 
                    },
                    body: 'action=toggle_limit'
                })
                .then(response => response.json())
                .then(data => {
                    showToast(data.message);
                    setTimeout(() => {
                        loadStats();
                        sw.disabled = false;
                    }, 1000);
                })
                .catch(error => {
                    showToast('流量限制切换失败', 'error');
                    console.error('Error:', error);
                    sw.checked = !sw.checked;
                    sw.disabled = false;
                });
            });
        }
        
        // 滑块开关直接控制飞行模式（彻底移除冲突的切换模式按钮）
        const switchFlightEl = document.getElementById('switch-flight');
        if (switchFlightEl) {
            switchFlightEl.addEventListener('change', function() {
                const sw = this;
                sw.disabled = true;
                showToast('切换中...', 'processing');
                
                fetch('/cgi-bin/traffic.cgi', {
                    method: 'POST',
                    headers: { 
                        'Content-Type': 'application/x-www-form-urlencoded' 
                    },
                    body: 'action=toggle_flight'
                })
                .then(response => response.json())
                .then(data => {
                    showToast(data.message);
                    setTimeout(() => {
                        loadStats();
                        sw.disabled = false;
                    }, 4000);
                })
                .catch(error => {
                    showToast('飞行模式切换失败', 'error');
                    console.error('Error:', error);
                    sw.checked = !sw.checked;
                    sw.disabled = false;
                });
            });
        }

        // 启停统计服务 (vnstatd)
        document.getElementById('switch-vnstatd').addEventListener('change', async function() {
            const sw = this;
            const wantEnable = sw.checked;
            sw.disabled = true;
            showToast(wantEnable ? '统计服务启动中...' : '统计服务停止中...', 'processing');
            
            try {
                const res = await fetch('/air-api/traffic/vnstatd', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ enabled: wantEnable })
                });
                const data = await res.json();
                if (data.ok) {
                    sw.checked = !!data.running;
                    const stEl = document.getElementById('vnstatd-status');
                    stEl.textContent = data.running ? '运行中' : '未运行';
                    stEl.className = 'status ' + (data.running ? 'enabled' : 'disabled');
                    showToast(data.message || (data.running ? '统计服务已启动' : '统计服务已停止'));
                } else {
                    throw new Error(data.error || '操作失败');
                }
            } catch (err) {
                sw.checked = !wantEnable;
                showToast('统计服务切换失败: ' + err.message, 'error');
            } finally {
                sw.disabled = false;
                setTimeout(loadStats, 1000);
            }
        });

        // 清空统计数据
        document.getElementById('clear-stats').addEventListener('click', async function() {
            if (!await airConfirm({
                title: '确定要清空所有流量统计吗？此操作不可撤销！',
                confirmText: '清空统计',
            })) {
                return;
            }
            
            // 同时清空网卡零点基准、vnStat库与代理30天历史
            try {
                await fetch('/air-api/traffic/daily', { method: 'DELETE' });
            } catch (e) {}

            fetch('/cgi-bin/traffic.cgi', {
                method: 'POST',
                headers: { 
                    'Content-Type': 'application/x-www-form-urlencoded' 
                },
                body: 'action=clear_stats'
            })
            .then(response => response.json())
            .then(data => {
                showToast(data.message || '统计已清空');
                setTimeout(() => {
                    loadStats();
                    loadDailyChart();
                }, 500);
            })
            .catch(error => {
                showToast('清空失败', 'error');
                console.error('Error:', error);
            });
        });
        
        /**
         * 显示全局提示框
         * @param {string} text - 提示文本
         * @param {string} type - 类型（空为成功，error为错误，info为信息，processing为处理中）
         */
        function showToast(text, type = '') {
            if (typeof window.airToast === 'function') {
                window.airToast(text, type);
                return;
            }
            const toast = document.getElementById('liu-toast');
            const toastText = document.getElementById('liu-toast-text');
            
            toastText.textContent = text;
            toast.className = 'toast';
            if (type === 'error') {
                toast.classList.add('error');
            } else if (type === 'info') {
                toast.classList.add('info');
            } else if (type === 'processing') {
                toast.classList.add('processing');
            }
            toast.classList.add('show');
            
            if (toast.timeoutId) {
                clearTimeout(toast.timeoutId);
            }
            
            toast.timeoutId = setTimeout(() => {
                toast.classList.remove('show');
            }, 3000);
        }
  document.addEventListener = _ael; _wrap = false;
    window.airLiuReload = function() { loadStats(); loadDailyChart(); };
    initTrafficStream();
})();
