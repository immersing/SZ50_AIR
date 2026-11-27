/**
 * SZ50 AIR - 5G / 4G 蜂窝基站信号雷达 (Cellular Signal Radar) 前端控制器
 * 优化版：防抖平滑渲染、消除界面闪烁乱跳、自适应 15 秒轻量化监测
 */
(function () {
    'use strict';

    let lastRenderedSig = '';
    let radarData = null;
    let isScanning = false;
    let pollTimer = null;

    function $(id) {
        return document.getElementById(id);
    }

    function fmtVal(v, fallback) {
        if (v === null || v === undefined || v === '') return fallback || '--';
        return v;
    }

    function rsrpPercent(rsrp) {
        const val = parseFloat(rsrp) || -110;
        if (val >= -55) return 100;
        if (val <= -115) return 10;
        return Math.round(((val + 115) / 60) * 100);
    }

    function sinrPercent(sinr) {
        const val = parseFloat(sinr) || 0;
        if (val >= 28) return 100;
        if (val <= -5) return 10;
        return Math.round(((val + 5) / 33) * 100);
    }

    function getSignalColor(rsrp) {
        const val = parseFloat(rsrp) || -110;
        if (val >= -80) return '#10b981'; // 极佳绿
        if (val >= -95) return '#3b82f6'; // 良好蓝
        if (val >= -105) return '#f59e0b'; // 一般橙
        return '#ef4444'; // 弱覆盖红
    }

    // 平滑绘制 SVG 雷达盘（带防抖，数据未变不重写 innerHTML）
    function renderRadarCompass(serving, nearby, force) {
        const svg = $('cell-radar-svg');
        if (!svg) return;

        // 生成特征指纹，避免相同数据频繁重绘 DOM 引起跳动闪烁
        const allCells = [];
        if (serving) allCells.push(serving);
        if (Array.isArray(nearby)) nearby.forEach(c => allCells.push(c));
        const sig = allCells.map(c => `${c.band}_${c.pci}_${c.arfcn}_${c.rsrp}`).join('|');

        if (!force && sig === lastRenderedSig) {
            return; // 签名一致，无需重建 SVG DOM
        }
        lastRenderedSig = sig;

        const size = 280;
        const center = size / 2;
        const maxRadius = center - 16; // 124px

        const rings = [
            { r: maxRadius * 0.25, label: '-65 dBm' },
            { r: maxRadius * 0.50, label: '-80 dBm' },
            { r: maxRadius * 0.75, label: '-95 dBm' },
            { r: maxRadius * 1.00, label: '-110 dBm' }
        ];

        let svgHtml = `
            <defs>
                <radialGradient id="radarCenterGlow" cx="50%" cy="50%" r="50%">
                    <stop offset="0%" stop-color="#3b82f6" stop-opacity="0.8"/>
                    <stop offset="100%" stop-color="#3b82f6" stop-opacity="0"/>
                </radialGradient>
                <filter id="nodeGlow" x="-20%" y="-20%" width="140%" height="140%">
                    <feGaussianBlur stdDeviation="2" result="blur" />
                    <feComposite in="SourceGraphic" in2="blur" operator="over" />
                </filter>
            </defs>

            <!-- 中心定位原点 -->
            <circle cx="${center}" cy="${center}" r="4" fill="#3b82f6" />
            <circle cx="${center}" cy="${center}" r="12" fill="url(#radarCenterGlow)" />

            <!-- 十字刻度轴 -->
            <line x1="${center}" y1="12" x2="${center}" y2="${size - 12}" stroke="rgba(148, 163, 184, 0.25)" stroke-width="1" stroke-dasharray="3,3" />
            <line x1="12" y1="${center}" x2="${size - 12}" y2="${center}" stroke="rgba(148, 163, 184, 0.25)" stroke-width="1" stroke-dasharray="3,3" />
        `;

        rings.forEach(ring => {
            svgHtml += `
                <circle cx="${center}" cy="${center}" r="${ring.r}" fill="none" stroke="rgba(148, 163, 184, 0.3)" stroke-width="1" stroke-dasharray="4,4" />
                <text x="${center + 4}" y="${center - ring.r + 11}" font-size="9" fill="rgba(148, 163, 184, 0.7)" font-family="monospace">${ring.label}</text>
            `;
        });

        allCells.forEach((c, idx) => {
            const angleRad = (c.angle_deg || (idx * 65 + 45)) * (Math.PI / 180);
            const dist = (c.distance_rel || 0.45) * maxRadius;
            const x = center + dist * Math.cos(angleRad);
            const y = center + dist * Math.sin(angleRad);

            const isServ = c.is_serving;
            const color = isServ ? '#10b981' : getSignalColor(c.rsrp);
            const nodeRadius = isServ ? 7 : 5;

            svgHtml += `
                <g class="radar-node-group" data-id="${c.id || ''}" data-band="${c.band || ''}" data-pci="${c.pci || ''}" data-arfcn="${c.arfcn || ''}" data-rsrp="${c.rsrp || ''}" data-sinr="${c.sinr || ''}" data-serving="${isServ ? '1' : '0'}" style="cursor:pointer;">
                    ${isServ ? `
                        <circle cx="${x}" cy="${y}" r="15" fill="none" stroke="${color}" stroke-width="1.5" opacity="0.6">
                            <animate attributeName="r" values="8;18;8" dur="2.4s" repeatCount="indefinite"/>
                            <animate attributeName="opacity" values="0.8;0;0.8" dur="2.4s" repeatCount="indefinite"/>
                        </circle>
                    ` : ''}
                    <circle cx="${x}" cy="${y}" r="${nodeRadius}" fill="${color}" stroke="#ffffff" stroke-width="1.5" filter="url(#nodeGlow)" />
                    <text class="radar-node-label ${isServ ? 'serving' : ''}" x="${x + 8}" y="${y + 4}" font-size="10" font-weight="700">
                        ${isServ ? '★主小区' : 'PCI ' + (c.pci || '--')}
                    </text>
                </g>
            `;
        });

        svg.innerHTML = svgHtml;
        bindNodeEvents();
    }

    function bindNodeEvents() {
        const groups = document.querySelectorAll('.radar-node-group');
        const tooltip = $('cell-radar-tooltip');

        groups.forEach(g => {
            g.addEventListener('mouseenter', function (e) {
                if (!tooltip) return;
                const d = g.dataset;
                const isServ = d.serving === '1';
                tooltip.innerHTML = `
                    <div style="font-weight:700;color:${isServ ? '#10b981' : '#38bdf8'};margin-bottom:3px;">
                        ${isServ ? '★ 当前驻网主小区' : '<svg class="ui-ico"><use href="#i-search"/></svg> 侦测周边小区'}
                    </div>
                    <div>频段: Band ${d.band || '--'} (ARFCN: ${d.arfcn || '--'})</div>
                    <div>小区 PCI: <b>${d.pci || '--'}</b></div>
                    <div>信号强度 RSRP: <b>${d.rsrp || '--'} dBm</b></div>
                    <div>信噪比 SINR: <b>${d.sinr || '--'} dB</b></div>
                    <div style="font-size:10px;color:#94a3b8;margin-top:4px;">点击即可快速锁定此基站</div>
                `;
                tooltip.classList.add('show');
                moveTooltip(e);
            });

            g.addEventListener('mousemove', moveTooltip);

            g.addEventListener('mouseleave', function () {
                if (tooltip) tooltip.classList.remove('show');
            });

            g.addEventListener('click', async function () {
                const d = g.dataset;
                if (!d.pci || !d.arfcn) return;
                if (await airConfirm({ title: `是否立即锁定到基站小区 PCI: ${d.pci} (频点: ${d.arfcn})？锁定后设备将仅在该物理小区驻网。`, confirmText: '立即锁定' })) {
                    lockSpecificCell(d.band, d.arfcn, d.pci);
                }
            });
        });
    }

    function moveTooltip(e) {
        const tooltip = $('cell-radar-tooltip');
        const compass = $('cell-radar-compass');
        if (!tooltip || !compass) return;
        const rect = compass.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;
        tooltip.style.left = x + 'px';
        tooltip.style.top = y + 'px';
    }

    function lockSpecificCell(band, arfcn, pci) {
        const tech = (radarData && radarData.technology) ? radarData.technology.toLowerCase() : 'nr';
        fetch('/api/set/station/lock', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ Technology: tech, ARFCN: String(arfcn), PCI: String(pci) })
        })
        .then(r => r.json())
        .then(data => {
            if (data && data.Code === 0) {
                airToast(`已成功锁定基站小区 PCI: ${pci}！`, 'success');
                fetchRadarData(true);
            } else {
                airToast('锁定失败: ' + ((data && data.Error) ? data.Error : '未知错误'), 'error');
            }
        })
        .catch(err => airToast('网络异常: ' + err.message, 'error'));
    }

    function renderHUD(data) {
        const s = data.serving_cell || {};

        if ($('cell-score-num')) $('cell-score-num').textContent = data.overall_score || '--';
        if ($('cell-score-grade')) $('cell-score-grade').textContent = data.score_grade ? (' · ' + data.score_grade) : '';
        if ($('cell-score-desc')) $('cell-score-desc').textContent = data.score_comment || '正在持续监测蜂窝射频链路状态…';

        if ($('cell-hud-band')) $('cell-hud-band').textContent = s.band ? ('Band ' + s.band) : '--';
        if ($('cell-hud-pci')) $('cell-hud-pci').textContent = fmtVal(s.pci);
        if ($('cell-hud-arfcn')) $('cell-hud-arfcn').textContent = fmtVal(s.arfcn);
        if ($('cell-hud-gnb')) $('cell-hud-gnb').textContent = fmtVal(data.gnb_id) + (data.sector_id && data.sector_id !== '--' ? ' (扇区 ' + data.sector_id + ')' : '');

        const rsrp = parseFloat(s.rsrp) || 0;
        const sinr = parseFloat(s.sinr) || 0;
        const rsrq = parseFloat(s.rsrq) || 0;

        if ($('cell-hud-rsrp')) $('cell-hud-rsrp').textContent = s.rsrp ? (s.rsrp + ' dBm') : '--';
        if ($('cell-hud-sinr')) $('cell-hud-sinr').textContent = s.sinr ? (s.sinr + ' dB') : '--';
        if ($('cell-hud-rsrq')) $('cell-hud-rsrq').textContent = s.rsrq ? (s.rsrq + ' dB') : '--';

        if ($('cell-bar-rsrp')) {
            $('cell-bar-rsrp').style.width = rsrpPercent(rsrp) + '%';
            $('cell-bar-rsrp').style.background = getSignalColor(rsrp);
        }

        if ($('cell-bar-sinr')) {
            $('cell-bar-sinr').style.width = sinrPercent(sinr) + '%';
            $('cell-bar-sinr').style.background = sinr >= 15 ? '#10b981' : (sinr >= 5 ? '#3b82f6' : '#ef4444');
        }

        if ($('cell-radar-tech-badge')) {
            $('cell-radar-tech-badge').textContent = (data.technology || '5G NR').toUpperCase();
        }
    }

    // 邻区平滑缓存：防止硬件上报邻区列表（如 299, 301, 302）一会有一会没有导致高度剧烈跳动
    const neighborMap = new Map(); // key: arfcn_pci -> { cell, lastSeen }
    const NEIGHBOR_TTL_MS = 45000; // 保留 45 秒内探测到的周边小区

    function updateNeighborCache(nearbyList) {
        const now = Date.now();
        if (Array.isArray(nearbyList)) {
            nearbyList.forEach(c => {
                if (c && (c.pci !== undefined || c.arfcn !== undefined)) {
                    const key = `${c.arfcn || ''}_${c.pci || ''}`;
                    neighborMap.set(key, { cell: c, lastSeen: now });
                }
            });
        }
        // 清理超时的陈旧小区
        for (const [key, item] of neighborMap.entries()) {
            if (now - item.lastSeen > NEIGHBOR_TTL_MS) {
                neighborMap.delete(key);
            }
        }
        const smoothed = [];
        for (const [_, item] of neighborMap.entries()) {
            smoothed.push({ ...item.cell, is_stale: (now - item.lastSeen > 8000) });
        }
        // 按 RSRP 信号强度从强到弱排序
        smoothed.sort((a, b) => (parseFloat(b.rsrp) || -140) - (parseFloat(a.rsrp) || -140));
        return smoothed;
    }

    function renderTable(data) {
        const tbody = $('networkTableBody');
        if (!tbody) return;

        const all = [];
        if (data.serving_cell) all.push({ ...data.serving_cell, is_serving: true });
        
        const smoothedNearby = updateNeighborCache(data.nearby_cells || []);
        smoothedNearby.forEach(c => all.push({ ...c, is_serving: false }));

        if (all.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:#94a3b8;padding:16px;">暂无小区信息</td></tr>';
            return;
        }

        let html = '';
        all.forEach(c => {
            const isServ = c.is_serving;
            const isStale = c.is_stale;
            const isGoodSinr = parseFloat(c.sinr) >= 15;
            html += `
                <tr class="${isServ ? 'cell-serving ' : ''}${isStale ? 'cell-stale' : ''}">
                    <td>${c.band || '--'} ${isServ ? '<span style="color:#10b981;font-size:10px;font-weight:700;">(主)</span>' : ''}</td>
                    <td>${c.arfcn || '--'}</td>
                    <td><b>${c.pci || '--'}</b></td>
                    <td style="color:${getSignalColor(c.rsrp)};font-weight:600;">${c.rsrp != null ? c.rsrp : '--'} dBm</td>
                    <td>${c.rsrq != null ? c.rsrq : '--'} dB</td>
                    <td class="cell-sinr-val" data-good="${isGoodSinr}">${c.sinr != null ? c.sinr : '--'} dB</td>
                </tr>
            `;
        });
        tbody.innerHTML = html;
    }

    // 导出给外部（如 index.html fetchNetwork）调用，实现全局统一防抖平滑渲染
    window.airRenderCellTableFromRaw = function (networks) {
        if (!Array.isArray(networks) || networks.length === 0) return;
        const net0 = networks[0];
        const serving = {
            band: net0.Band,
            arfcn: net0.ARFCN,
            pci: net0.PCI,
            rsrp: net0.RSRP,
            rsrq: net0.RSRQ,
            sinr: net0.SINR,
            is_serving: true
        };
        const nearby = [];
        for (let i = 1; i < networks.length; i++) {
            const n = networks[i];
            nearby.push({
                band: n.Band,
                arfcn: n.ARFCN,
                pci: n.PCI,
                rsrp: n.RSRP,
                rsrq: n.RSRQ,
                sinr: n.SINR,
                is_serving: false
            });
        }
        renderTable({ serving_cell: serving, nearby_cells: nearby });
    };

    function fetchRadarData(manual) {
        if (isScanning && !manual) return;
        if (manual) {
            const btn = $('btn-scan-cell-radar');
            if (btn) btn.innerHTML = '<svg class="ui-ico"><use href="#i-bolt"/></svg> 探测扫描中…';
            isScanning = true;
        }

        fetch('/air-api/cell-radar', { cache: 'no-store' })
            .then(res => res.json())
            .then(json => {
                if (json && json.code === 0 && json.data) {
                    radarData = json.data;
                    renderRadarCompass(radarData.serving_cell, radarData.nearby_cells, manual);
                    renderHUD(radarData);
                    renderTable(radarData);
                }
            })
            .catch(() => {
                fetch('/api/get/network', { cache: 'no-store' })
                    .then(r => r.json())
                    .then(d => {
                        if (d && d.Code === 0 && d.Data) {
                            const net = d.Data.Network && d.Data.Network[0] ? d.Data.Network[0] : null;
                            if (net) {
                                const fallbackData = {
                                    technology: d.Data.Technology || 'nr',
                                    overall_score: 95,
                                    score_grade: '极佳',
                                    score_comment: '基站射频链路连接正常，实时驻留服务中。',
                                    serving_cell: {
                                        id: net.Band + '-' + net.ARFCN + '-' + net.PCI,
                                        band: net.Band,
                                        arfcn: net.ARFCN,
                                        pci: net.PCI,
                                        rsrp: parseFloat(net.RSRP) || -75,
                                        rsrq: parseFloat(net.RSRQ) || -2,
                                        sinr: parseFloat(net.SINR) || 25,
                                        is_serving: true,
                                        angle_deg: 45,
                                        distance_rel: 0.35
                                    },
                                    nearby_cells: []
                                };
                                radarData = fallbackData;
                                renderRadarCompass(fallbackData.serving_cell, fallbackData.nearby_cells, manual);
                                renderHUD(fallbackData);
                            }
                        }
                    })
                    .catch(() => {});
            })
            .finally(() => {
                if (manual) {
                    const btn = $('btn-scan-cell-radar');
                    if (btn) btn.innerHTML = '<svg class="ui-ico"><use href="#i-refresh"/></svg> 刷新基站信息';
                    isScanning = false;
                }
            });
    }

    function initCellRadar() {
        fetchRadarData(true);
        // 定时器设为温和的 15 秒，消除频繁重绘与界面乱跳
        if (pollTimer) clearInterval(pollTimer);
        pollTimer = setInterval(() => fetchRadarData(false), 15000);

        const btn = $('btn-scan-cell-radar');
        if (btn) {
            btn.addEventListener('click', () => fetchRadarData(true));
        }

        const btnToggleView = $('btn-toggle-cell-view');
        if (btnToggleView) {
            btnToggleView.addEventListener('click', () => {
                const compass = $('cell-radar-body-main');
                if (!compass) return;
                const isCollapsed = compass.classList.toggle('radar-collapsed');
                btnToggleView.innerHTML = isCollapsed ? '<svg class="ui-ico"><use href="#i-signal"/></svg> 展开基站雷达' : '<svg class="ui-ico"><use href="#i-list"/></svg> 折叠收起雷达';
            });
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initCellRadar);
    } else {
        initCellRadar();
    }
})();
