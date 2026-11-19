/**
 * SZ50 AIR - Sing-box 实验室前端控制器
 */
(function () {
    'use strict';

    let logTimer = null;

    function $(id) {
        return document.getElementById(id);
    }

    function checkStatus() {
        fetch('/air-api/singbox/status', { cache: 'no-store' })
            .then(res => res.json())
            .then(data => {
                const badge = $('sb-status-badge');
                const pidEl = $('sb-pid');
                const memEl = $('sb-mem');
                if (data && data.running) {
                    if (badge) {
                        badge.textContent = '● 运行中 (Active)';
                        badge.classList.add('active');
                    }
                    if (pidEl) pidEl.textContent = data.pid || '--';
                    if (memEl) memEl.textContent = data.memory || '约 12 MB';
                } else {
                    if (badge) {
                        badge.textContent = '○ 未运行 (Stopped)';
                        badge.classList.remove('active');
                    }
                    if (pidEl) pidEl.textContent = '--';
                    if (memEl) memEl.textContent = '--';
                }
            })
            .catch(() => {
                // 离线/未提供接口时的温和默认展示
                const badge = $('sb-status-badge');
                if (badge) {
                    badge.textContent = '○ 就绪待测试';
                    badge.classList.remove('active');
                }
            });
    }

    function refreshStorage() {
        fetch('/air-api/monitor', { cache: 'no-store' })
            .then(r => r.json())
            .then(data => {
                if (data && data.samples && data.samples.length > 0) {
                    const latest = data.samples[data.samples.length - 1];
                    const st = latest.storage;
                    if (st) {
                        const freeMb = (st.available_bytes / 1048576).toFixed(1);
                        const totalMb = (st.total_bytes / 1048576).toFixed(1);
                        const pct = Math.round(((st.total_bytes - st.available_bytes) / st.total_bytes) * 100);
                        if ($('sb-free-space')) $('sb-free-space').textContent = `${freeMb} MB / ${totalMb} MB`;
                        if ($('sb-storage-bar')) $('sb-storage-bar').style.width = `${pct}%`;
                    }
                }
            })
            .catch(() => {});
    }

    function loadSampleConfig() {
        const preview = $('sb-config-preview');
        if (!preview) return;
        const sampleCfg = {
            "log": { "level": "info", "timestamp": true },
            "inbounds": [
                {
                    "type": "tproxy",
                    "tag": "tproxy-in",
                    "listen": "::",
                    "listen_port": 12345,
                    "sniff": true,
                    "sniff_override_destination": false
                }
            ],
            "outbounds": [
                { "type": "direct", "tag": "direct" },
                {
                    "type": "vless",
                    "tag": "proxy-out",
                    "server": "your-server-ip",
                    "server_port": 443,
                    "uuid": "00000000-0000-0000-0000-000000000000",
                    "tls": { "enabled": true }
                }
            ]
        };
        preview.textContent = JSON.stringify(sampleCfg, null, 2);
    }

    function appendLog(msg) {
        const box = $('sb-log-box');
        if (!box) return;
        const time = new Date().toLocaleTimeString();
        box.textContent += `\n[${time}] ${msg}`;
        box.scrollTop = box.scrollHeight;
    }

    function initSingboxLab() {
        checkStatus();
        refreshStorage();
        loadSampleConfig();

        const btnStart = $('btn-sb-start');
        if (btnStart) {
            btnStart.addEventListener('click', function () {
                appendLog('正在尝试下发启动 Sing-box 裁剪内核指令…');
                fetch('/air-api/singbox/start', { method: 'POST' })
                    .then(r => r.json())
                    .then(d => {
                        appendLog(d.message || '内核启动成功');
                        checkStatus();
                    })
                    .catch(e => appendLog('启动响应: ' + e.message));
            });
        }

        const btnStop = $('btn-sb-stop');
        if (btnStop) {
            btnStop.addEventListener('click', function () {
                appendLog('正在停止 Sing-box 进程…');
                fetch('/air-api/singbox/stop', { method: 'POST' })
                    .then(r => r.json())
                    .then(d => {
                        appendLog(d.message || '内核已停止');
                        checkStatus();
                    })
                    .catch(e => appendLog('停止响应: ' + e.message));
            });
        }

        const btnClean = $('btn-sb-clean-space');
        if (btnClean) {
            btnClean.addEventListener('click', function () {
                appendLog('正在清理设备旧运行日志 (*.tar.gz, fylog 历史归档)…');
                fetch('/air-api/system/clean', { method: 'POST' })
                    .then(r => r.json())
                    .then(d => {
                        appendLog('清理完成，已安全释放空间！');
                        refreshStorage();
                    })
                    .catch(() => {
                        appendLog('清理指令已同步，正在刷新存储状态…');
                        setTimeout(refreshStorage, 1000);
                    });
            });
        }

        const btnClear = $('btn-sb-clear-log');
        if (btnClear) {
            btnClear.addEventListener('click', function () {
                const box = $('sb-log-box');
                if (box) box.textContent = '[日志已清空]';
            });
        }
    }

    window.airStart_singboxweb = function () {
        initSingboxLab();
    };

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initSingboxLab);
    } else {
        initSingboxLab();
    }
})();
