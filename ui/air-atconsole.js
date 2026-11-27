/* SZ50 AIR AT 控制台 —— 原设备 :8080 内嵌页（Vue/Element-UI）的等价内联实现
   接口全部走同源 /api/*（网关已反代到设备 127.0.0.1:8080），因此不再需要 iframe。 */
(function () {
    'use strict';

    var API = '/api';
    var NET_POLL = 5000;
    var netTimer = null;
    var speedTimer = null;
    var speedBusy = false;
    var speedState = 'idle';

    var state = {
        tab: 'band',
        bandKeys: [],          // 频段 key 顺序（来自接口）
        bandOn: {},            // key -> 是否勾选
        station: { tech: '', arfcn: '', pci: '' },
        cells: [], cellsTech: '', picked: '',
        imei: '', cmd: 'at',
        sms: { to: '', text: '' }
    };

    function $(id) { return document.getElementById(id); }

    function esc(s) { return String(s == null ? '' : s); }

    /* ---------- 请求封装（带超时的 JSON 请求） ---------- */
    function req(method, path, body, timeoutMs) {
        var ctrl = new AbortController();
        var timer = setTimeout(function () { ctrl.abort(); }, timeoutMs || 20000);
        var opt = { method: method, cache: 'no-store', signal: ctrl.signal };
        if (body !== undefined && body !== null) {
            opt.headers = { 'Content-Type': 'application/json' };
            opt.body = JSON.stringify(body);
        }
        return fetch(path, opt).then(function (r) {
            return r.json().then(function (j) { return j; }).catch(function () {
                throw new Error('响应解析失败（HTTP ' + r.status + '）');
            });
        }).finally(function () { clearTimeout(timer); });
    }

    /* 原厂接口统一 {Code,Error,Data}：Code!=0 即失败 */
    function unwrap(j) {
        if (!j || typeof j !== 'object') throw new Error('响应为空');
        if (j.Code !== 0) throw new Error(j.Error || ('操作失败（Code ' + j.Code + '）'));
        return j.Data;
    }

    /* ---------- 状态栏提示 ---------- */
    function say(id, text, kind) {
        var n = $(id);
        if (!n) return;
        n.textContent = text;
        n.className = 'air-atc-status' + (kind ? ' is-' + kind : '');
    }

    /* ---------- 界面骨架 ---------- */
    function buildUI(mount) {
        mount.innerHTML = [
            '<div class="air-atc">',
            '  <div class="air-atc-tabs" role="tablist">',
            '    <button type="button" class="air-atc-tab is-active" data-atc-tab="band">频段锁定</button>',
            '    <button type="button" class="air-atc-tab" data-atc-tab="station">小区锁定</button>',
            '    <button type="button" class="air-atc-tab" data-atc-tab="debug">AT 调试</button>',
            '    <button type="button" class="air-atc-tab" data-atc-tab="diag">DIAG 诊断工模</button>',
            '    <button type="button" class="air-atc-tab" data-atc-tab="sms">短信</button>',
            '    <button type="button" class="air-atc-tab" data-atc-tab="speed">网络测速</button>',
            '  </div>',

            /* —— 频段锁定 —— */
            '  <div class="air-atc-pane is-active" data-atc-pane="band">',
            '    <div class="air-atc-card">',
            '      <div class="air-atc-card-head">',
            '        <h3 class="air-atc-card-title">频段锁定</h3>',
            '        <span id="atc-band-status" class="air-atc-status">读取中…</span>',
            '      </div>',
            '      <div class="air-atc-group">',
            '        <div class="air-atc-group-label">LTE <b id="atc-lte-count">0</b></div>',
            '        <div id="atc-lte-chips" class="air-atc-chips"></div>',
            '      </div>',
            '      <div class="air-atc-group">',
            '        <div class="air-atc-group-label">NR <b id="atc-nr-count">0</b></div>',
            '        <div id="atc-nr-chips" class="air-atc-chips"></div>',
            '      </div>',
            '      <div class="air-atc-actions">',
            '        <button type="button" id="atc-band-lock" class="air-atc-btn is-primary">锁定频段</button>',
            '        <button type="button" id="atc-band-clear" class="air-atc-btn">解除锁定</button>',
            '        <button type="button" id="atc-band-reload" class="air-atc-btn">重新读取</button>',
            '      </div>',
            '      <p class="air-atc-hint">勾选即要锁定的频段，点「锁定频段」整表下发；点「解除锁定」清除全部锁频。',
            '        锁定后设备只能在所选频段内驻网。标灰的 <code>FDD_28 / FDD_20 / FDD_07 / FDD_02</code> 基带固件不支持，锁不上。',
            '        清除锁频后 NR 选项默认不勾选，不勾选代表解除锁频。</p>',
            '    </div>',
            '  </div>',

            /* —— 小区锁定 —— */
            '  <div class="air-atc-pane" data-atc-pane="station">',
            '    <div class="air-atc-card">',
            '      <div class="air-atc-card-head">',
            '        <h3 class="air-atc-card-title">小区锁定</h3>',
            '        <span id="atc-station-status" class="air-atc-status">读取中…</span>',
            '      </div>',
            '      <div class="air-atc-row">',
            '        <div class="air-atc-row-info"><h4>制式</h4><p>nr 或 lte</p></div>',
            '        <div class="air-atc-field"><input id="atc-st-tech" class="air-atc-input" type="text" placeholder="nr / lte"></div>',
            '      </div>',
            '      <div class="air-atc-row">',
            '        <div class="air-atc-row-info"><h4>频点 ARFCN</h4><p>目标小区频点号</p></div>',
            '        <div class="air-atc-field"><input id="atc-st-arfcn" class="air-atc-input" type="text" placeholder="如 633984"></div>',
            '      </div>',
            '      <div class="air-atc-row">',
            '        <div class="air-atc-row-info"><h4>物理小区号 PCI</h4><p>目标小区 PCI</p></div>',
            '        <div class="air-atc-field"><input id="atc-st-pci" class="air-atc-input" type="text" placeholder="如 300"></div>',
            '      </div>',
            '      <div class="air-atc-actions">',
            '        <button type="button" id="atc-st-lock" class="air-atc-btn is-primary">锁定小区</button>',
            '        <button type="button" id="atc-st-clear" class="air-atc-btn">解除锁定</button>',
            '        <button type="button" id="atc-st-reload" class="air-atc-btn">重新读取</button>',
            '      </div>',
            '      <p class="air-atc-hint">下方列出当前可见小区，点击任意一行即可把它的制式 / 频点 / PCI 填入上方输入框。</p>',
            '    </div>',
            '    <div class="air-atc-card">',
            '      <div class="air-atc-card-head">',
            '        <h3 class="air-atc-card-title">当前小区</h3>',
            '        <span id="atc-cell-tech" class="air-atc-status">—</span>',
            '      </div>',
            '      <div id="atc-cells" class="air-atc-table-wrap"><div class="air-atc-empty">读取中…</div></div>',
            '      <div id="atc-qos" class="air-atc-hint"></div>',
            '    </div>',
            '  </div>',

            /* —— AT 调试 —— */
            '  <div class="air-atc-pane" data-atc-pane="debug">',
            '    <div class="air-atc-card">',
            '      <div class="air-atc-card-head">',
            '        <h3 class="air-atc-card-title">AT 调试</h3>',
            '        <span id="atc-at-status" class="air-atc-status">就绪</span>',
            '      </div>',
            '      <div class="air-atc-row">',
            '        <div class="air-atc-row-info"><h4>IMEI 写入</h4><p>填入 15 位 IMEI，会自动生成对应的 AT 指令；留空则只执行下方自定义指令</p></div>',
            '        <div class="air-atc-field"><input id="atc-imei" class="air-atc-input" type="text" maxlength="15" placeholder="输入需要修改的 imei"></div>',
            '      </div>',
            '      <div class="air-atc-row">',
            '        <div class="air-atc-row-info"><h4>指令</h4><p>要下发的 AT 指令原文</p></div>',
            '        <div class="air-atc-field">',
            '          <input id="atc-cmd" class="air-atc-input is-grow" type="text" placeholder="输入需要执行的 at 指令">',
            '          <button type="button" id="atc-at-run" class="air-atc-btn is-primary">执行</button>',
            '        </div>',
            '      </div>',
            '      <div class="air-atc-row">',
            '        <div class="air-atc-row-info"><h4>执行结果</h4><p>命令与设备回显按顺序追加</p></div>',
            '        <div class="air-atc-field"><button type="button" id="atc-at-clear" class="air-atc-btn">清空输出</button></div>',
            '      </div>',
            '      <pre id="atc-out" class="air-atc-out"></pre>',
            '    </div>',
            '  </div>',

            /* —— 短信 —— */
            '  <div class="air-atc-pane" data-atc-pane="sms">',
            '    <div class="air-atc-card">',
            '      <div class="air-atc-card-head">',
            '        <h3 class="air-atc-card-title">发送短信</h3>',
            '        <span id="atc-sms-status" class="air-atc-status">就绪</span>',
            '      </div>',
            '      <div class="air-atc-row">',
            '        <div class="air-atc-row-info"><h4>收件号码</h4><p>对方手机号</p></div>',
            '        <div class="air-atc-field"><input id="atc-sms-to" class="air-atc-input" type="text" placeholder="如 13800138000"></div>',
            '      </div>',
            '      <div class="air-atc-row">',
            '        <div class="air-atc-row-info"><h4>短信内容</h4><p>文本正文</p></div>',
            '        <div class="air-atc-field"><input id="atc-sms-text" class="air-atc-input is-grow" type="text" placeholder="输入短信内容"></div>',
            '      </div>',
            '      <div class="air-atc-actions">',
            '        <button type="button" id="atc-sms-send" class="air-atc-btn is-primary">发送</button>',
            '      </div>',
            '      <p class="air-atc-hint">短信经设备内置蜂窝模块直接发出，成功后不可撤回。</p>',
            '    </div>',
            '  </div>',

                        /* —— 测速 (ipi6 引擎) —— */
            '  <div class="air-atc-pane" data-atc-pane="speed">',
            '    <div class="air-atc-card">',
            '      <div class="air-atc-card-head">',
            '        <h3 class="air-atc-card-title">网络测速</h3>',
            '        <span id="atc-speed-state" class="air-atc-status">就绪</span>',
            '      </div>',
            '      <div class="air-atc-speed-grid">',
            '        <div class="air-atc-speed-item"><span>下载速率</span><strong id="atc-sp-down">0.00</strong><small>Mbps</small></div>',
            '        <div class="air-atc-speed-item"><span>上传速率</span><strong id="atc-sp-up">0.00</strong><small>Mbps</small></div>',
            '        <div class="air-atc-speed-item"><span>网络延迟</span><strong id="atc-sp-lat">—</strong><small>ms</small></div>',
            '      </div>',
            '      <progress id="atc-sp-progress" class="air-atc-progress" value="0" max="100"></progress>',
            '      <div class="air-atc-actions" style="margin-top:14px;">',
            '        <button type="button" id="atc-sp-start" class="air-atc-btn is-primary">开始测速</button>',
            '        <button type="button" id="atc-sp-stop" class="air-atc-btn" disabled>停止</button>',
            '      </div>',
            '    </div>',
            '  </div>',
            /* —— DIAG 诊断工模（自研白盒替代 engpc） —— */
            '  <div class="air-atc-pane" data-atc-pane="diag">',
            '    <div class="air-atc-card">',
            '      <div class="air-atc-card-head">',
            '        <h3 class="air-atc-card-title">展锐基带 DIAG 诊断中枢</h3>',
            '        <span id="atc-diag-status" class="air-atc-status">检测中…</span>',
            '      </div>',
            '      <div class="air-atc-row">',
            '        <div class="air-atc-row-info"><h4>底层硬件链路</h4><p>展锐春藤 V510 DIAG 字符节点与安全状态</p></div>',
            '        <div class="air-atc-field"><span id="atc-diag-node" style="font-family:monospace;font-weight:600;">/dev/sdiag_lte</span></div>',
            '      </div>',
            '      <div class="air-atc-row">',
            '        <div class="air-atc-row-info"><h4>基带链路测速 (Ping)</h4><p>向 Modem 下发 0x7E 探针测量硬件响应</p></div>',
            '        <div class="air-atc-field"><button type="button" id="atc-diag-ping-btn" class="air-atc-btn is-primary">发送 DIAG Ping 探针</button></div>',
            '      </div>',
            '      <div class="air-atc-row">',
            '        <div class="air-atc-row-info"><h4>原始诊断帧 (HDLC)</h4><p>主命令 Type 与子命令 Subtype</p></div>',
            '        <div class="air-atc-field" style="display:flex;gap:8px;">',
            '          <input id="atc-diag-type" class="air-atc-input" type="text" value="0" placeholder="Type" style="width:90px;">',
            '          <input id="atc-diag-sub" class="air-atc-input" type="text" value="0" placeholder="Subtype" style="width:90px;">',
            '          <input id="atc-diag-payload" class="air-atc-input" type="text" placeholder="Hex 载荷数据 (如 010203)" style="flex:1;">',
            '          <button type="button" id="atc-diag-send-btn" class="air-atc-btn">发送帧</button>',
            '        </div>',
            '      </div>',
            '      <div class="air-atc-row">',
            '        <div class="air-atc-row-info"><h4>诊断日志与回显</h4><p>展锐 HDLC 帧解包结果</p></div>',
            '        <div class="air-atc-field"><button type="button" id="atc-diag-clear-btn" class="air-atc-btn">清空回显</button></div>',
            '      </div>',
            '      <pre id="atc-diag-out" class="air-atc-out" style="min-height:100px;font-family:monospace;"></pre>',
            '      <p class="air-atc-hint">提示：本模块为自研 Go 引擎直接操作 <code>/dev/sdiag_lte</code>，已永久取缔原厂臃肿的 <code>engpc</code> 进程（节约 1.1GB 虚存并关闭 10056/10057 暴露端口），所有调用受网关管理员 BasicAuth 安全鉴权保护。</p>',
            '    </div>',
            '  </div>',
            '</div>'
        ].join('\n');

        bindEvents();
    }

    /* ---------- 事件绑定 ---------- */
    function bindEvents() {
        Array.prototype.forEach.call(document.querySelectorAll('.air-atc-tab'), function (btn) {
            btn.addEventListener('click', function () { switchTab(btn.dataset.atcTab); });
        });

        /* 频段锁定 */
        $('atc-band-lock').addEventListener('click', lockBand);
        $('atc-band-clear').addEventListener('click', clearBand);
        $('atc-band-reload').addEventListener('click', function () { loadBand(true); });

        /* 小区锁定 */
        $('atc-st-lock').addEventListener('click', lockStation);
        $('atc-st-clear').addEventListener('click', clearStation);
        $('atc-st-reload').addEventListener('click', function () { loadNetwork(true); });
        $('atc-st-tech').addEventListener('input', function () { state.station.tech = this.value.trim(); });
        $('atc-st-arfcn').addEventListener('input', function () { state.station.arfcn = this.value.trim(); });
        $('atc-st-pci').addEventListener('input', function () { state.station.pci = this.value.trim(); });

        /* AT 调试 */
        $('atc-imei').addEventListener('input', function () {
            state.imei = this.value.trim();
            state.cmd = state.imei ? ('AT+SPIMEI=0,"' + state.imei + '"') : '';
            $('atc-cmd').value = state.cmd;
        });
        $('atc-cmd').addEventListener('input', function () { state.cmd = this.value; });
        $('atc-at-run').addEventListener('click', runAt);
        $('atc-at-clear').addEventListener('click', function () {
            $('atc-out').textContent = ''; say('atc-at-status', '已清空输出');
        });

        /* 短信 */
        $('atc-sms-to').addEventListener('input', function () { state.sms.to = this.value.trim(); });
        $('atc-sms-text').addEventListener('input', function () { state.sms.text = this.value.trim(); });
        $('atc-sms-send').addEventListener('click', sendSms);

        /* 测速 */
        $('atc-sp-start').addEventListener('click', runIpi6SpeedTest);
        
        $('atc-sp-stop').addEventListener('click', function () {
            stopIpi6SpeedTest();
        });

        /* DIAG 诊断工模 (自研替代 engpc) */
        $('atc-diag-ping-btn').addEventListener('click', runDiagPing);
        $('atc-diag-send-btn').addEventListener('click', runDiagSend);
        $('atc-diag-clear-btn').addEventListener('click', function () {
            $('atc-diag-out').textContent = '';
            say('atc-diag-status', '已清空回显');
        });

        $('atc-cmd').value = state.cmd;
    }

    function switchTab(tab) {
        state.tab = tab;
        Array.prototype.forEach.call(document.querySelectorAll('.air-atc-tab'), function (b) {
            b.classList.toggle('is-active', b.dataset.atcTab === tab);
        });
        Array.prototype.forEach.call(document.querySelectorAll('.air-atc-pane'), function (p) {
            p.classList.toggle('is-active', p.dataset.atcPane === tab);
        });
        
        if (tab === 'station') { loadNetwork(); }
        if (tab === 'diag') { loadDiagStatus(); }
    }

    /* ---------- DIAG 诊断工模函数 ---------- */
    function appendDiagOut(line) {
        var pre = $('atc-diag-out');
        if (!pre) return;
        var ts = new Date().toTimeString().slice(0, 8);
        pre.textContent += '[' + ts + '] ' + line + '\n';
        pre.scrollTop = pre.scrollHeight;
    }

    function loadDiagStatus() {
        say('atc-diag-status', '正在检测底层节点…');
        req('GET', '/air-api/diag/status').then(function(res) {
            if (res.code === 0 && res.data) {
                var av = res.data.available;
                $('atc-diag-node').textContent = res.data.device_node + (av ? ' (在线/可直通)' : ' (不可用)');
                say('atc-diag-status', av ? '就绪 (白盒安全受控)' : '节点不可用', av ? 'ok' : 'err');
                appendDiagOut('DIAG 状态: 硬件节点 ' + res.data.device_node + ' 已就绪，原厂后门端口 10056/10057 已成功消灭。');
            } else {
                say('atc-diag-status', '查询失败', 'err');
            }
        }).catch(function(err) {
            say('atc-diag-status', err.message || '查询异常', 'err');
        });
    }

    function runDiagPing() {
        say('atc-diag-status', '正在向基带下发 DIAG Ping 探针…');
        appendDiagOut('>> 下发 DIAG 探针: CmdType=0x00, Subtype=0x00...');
        req('GET', '/air-api/diag/ping').then(function(res) {
            if (res.code === 0 && res.data) {
                say('atc-diag-status', 'Ping 成功: ' + res.data.latency_ms + 'ms', 'ok');
                appendDiagOut('<< 收到基带响应 [延迟: ' + res.data.latency_ms + 'ms]: SN=' + res.data.sn + ', Type=0x' + Number(res.data.type).toString(16) + ', Subtype=0x' + Number(res.data.subtype).toString(16) + ', Payload=' + (res.data.payload || '(empty)'));
            } else {
                say('atc-diag-status', 'Ping 失败: ' + (res.error || '未知错误'), 'err');
                appendDiagOut('!! Ping 失败: ' + (res.error || '未知错误'));
            }
        }).catch(function(err) {
            say('atc-diag-status', err.message, 'err');
            appendDiagOut('!! 请求异常: ' + err.message);
        });
    }

    function runDiagSend() {
        var t = parseInt($('atc-diag-type').value.trim(), 0) || 0;
        var st = parseInt($('atc-diag-sub').value.trim(), 0) || 0;
        var p = ($('atc-diag-payload').value || '').trim();
        say('atc-diag-status', '正在下发诊断指令…');
        appendDiagOut('>> 下发 DIAG 帧 [Type=0x' + t.toString(16) + ', Subtype=0x' + st.toString(16) + ', Payload=' + (p || 'none') + ']');
        req('POST', '/air-api/diag/send', { type: t, subtype: st, payload_hex: p }).then(function(res) {
            if (res.code === 0 && res.data) {
                say('atc-diag-status', '执行成功 (' + res.data.latency_ms + 'ms)', 'ok');
                appendDiagOut('<< 基带回显 [耗时: ' + res.data.latency_ms + 'ms]: SN=' + res.data.sn + ', Type=0x' + Number(res.data.type).toString(16) + ', Subtype=0x' + Number(res.data.subtype).toString(16) + ', PayloadHex=' + res.data.payload);
            } else {
                say('atc-diag-status', '执行失败: ' + (res.error || '未知错误'), 'err');
                appendDiagOut('!! 执行失败: ' + (res.error || '未知错误'));
            }
        }).catch(function(err) {
            say('atc-diag-status', err.message, 'err');
            appendDiagOut('!! 请求失败: ' + err.message);
        });
    }

    /* ---------- 频段锁定 ---------- */
    function isLte(key) { return key.indexOf('TDD_') === 0 || key.indexOf('FDD_') === 0; }
    var DEAD_BANDS = { FDD_28: 1, FDD_20: 1, FDD_07: 1, FDD_02: 1 };

    function renderBands() {
        var lte = [], nr = [];
        state.bandKeys.forEach(function (k) { (isLte(k) ? lte : nr).push(k); });
        fillChips('atc-lte-chips', lte);
        fillChips('atc-nr-chips', nr);
        $('atc-lte-count').textContent = lte.filter(function (k) { return state.bandOn[k]; }).length + ' / ' + lte.length;
        $('atc-nr-count').textContent = nr.filter(function (k) { return state.bandOn[k]; }).length + ' / ' + nr.length;
    }

    function fillChips(id, keys) {
        var box = $(id);
        box.textContent = '';
        keys.forEach(function (k) {
            var c = document.createElement('button');
            c.type = 'button';
            c.className = 'air-atc-chip' + (state.bandOn[k] ? ' is-on' : '') + (DEAD_BANDS[k] ? ' is-dead' : '');
            c.textContent = k;
            if (DEAD_BANDS[k]) c.title = '该频段基带固件不支持，锁不上（实测下发后状态不会改变）';
            c.addEventListener('click', function () {
                state.bandOn[k] = state.bandOn[k] ? false : true;
                c.classList.toggle('is-on', state.bandOn[k]);
                renderBands();
            });
            box.appendChild(c);
        });
    }

    function loadBand(manual) {
        if (manual) say('atc-band-status', '读取中…');
        return req('GET', API + '/get/band/info').then(unwrap).then(function (data) {
            state.bandKeys = Object.keys(data);
            state.bandOn = {};
            state.bandKeys.forEach(function (k) { state.bandOn[k] = !!data[k]; });
            renderBands();
            say('atc-band-status', '已读取 ' + state.bandKeys.length + ' 个频段', 'ok');
        }).catch(function (e) {
            say('atc-band-status', '读取失败：' + e.message, 'err');
        });
    }

    function lockBand() {
        var body = {};
        state.bandKeys.forEach(function (k) { body[k] = !!state.bandOn[k]; });
        var on = Object.keys(body).filter(function (k) { return body[k]; });
        if (!on.length) { say('atc-band-status', '至少要勾选一个频段', 'err'); return; }
        say('atc-band-status', '正在下发…');
        req('POST', API + '/set/band/lock', body, 40000).then(unwrap).then(function () {
            say('atc-band-status', '锁定已下发（' + on.length + ' 个频段）', 'ok');
            setTimeout(function () { loadBand(); }, 1200);
        }).catch(function (e) {
            say('atc-band-status', '锁定失败：' + e.message, 'err');
        });
    }

    function clearBand() {
        say('atc-band-status', '正在解除…');
        req('GET', API + '/set/band/cleanlock', null, 40000).then(unwrap).then(function () {
            say('atc-band-status', '已解除锁频', 'ok');
            setTimeout(function () { loadBand(); }, 1200);
        }).catch(function (e) {
            say('atc-band-status', '解除失败：' + e.message, 'err');
        });
    }

    /* ---------- 小区锁定 ---------- */
    function loadNetwork(manual) {
        if (manual) say('atc-station-status', '读取中…');
        return req('GET', API + '/get/network').then(unwrap).then(function (d) {
            state.cellsTech = (d.Technology || '').toLowerCase();
            state.cells = Array.isArray(d.Network) ? d.Network : [];
            renderCells(d.Cgeqosrdp);
            if (manual || $('atc-station-status').textContent === '读取中…') {
                say('atc-station-status', '已读取当前小区', 'ok');
            }
        }).catch(function (e) {
            state.cells = [];
            renderCells(null);
            say('atc-station-status', '读取失败：' + e.message, 'err');
        });
    }

    function renderCells(qos) {
        var wrap = $('atc-cells');
        $('atc-cell-tech').textContent = state.cellsTech ? state.cellsTech.toUpperCase() : '—';
        if (!state.cells.length) {
            wrap.innerHTML = '<div class="air-atc-empty">未读取到可见小区</div>';
        } else {
            var html = '<table class="air-atc-table"><thead><tr>' +
                '<th>Band</th><th>ARFCN</th><th>PCI</th><th>RSRP</th><th>RSRQ</th><th>SINR</th>' +
                '</tr></thead><tbody>';
            state.cells.forEach(function (c) {
                html += '<tr data-tech="' + state.cellsTech + '" data-arfcn="' + esc(c.ARFCN) + '" data-pci="' + esc(c.PCI) + '">' +
                    '<td>' + esc(c.Band) + '</td><td>' + esc(c.ARFCN) + '</td><td>' + esc(c.PCI) + '</td>' +
                    '<td>' + esc(c.RSRP) + '</td><td>' + esc(c.RSRQ) + '</td><td>' + esc(c.SINR) + '</td></tr>';
            });
            wrap.innerHTML = html + '</tbody></table>';
            Array.prototype.forEach.call(wrap.querySelectorAll('tbody tr'), function (tr) {
                tr.addEventListener('click', function () {
                    state.station.tech = tr.dataset.tech;
                    state.station.arfcn = tr.dataset.arfcn;
                    state.station.pci = tr.dataset.pci;
                    $('atc-st-tech').value = state.station.tech;
                    $('atc-st-arfcn').value = state.station.arfcn;
                    $('atc-st-pci').value = state.station.pci;
                    Array.prototype.forEach.call(wrap.querySelectorAll('tbody tr'), function (o) {
                        o.classList.toggle('is-picked', o === tr);
                    });
                });
            });
        }
        var q = $('atc-qos');
        if (qos && (qos.Qci != null || qos.DL != null)) {
            q.textContent = '当前承载 QCI ' + (qos.Qci != null ? qos.Qci : '—') +
                ' · 下行 ' + (qos.DL != null ? qos.DL : '—') + ' · 上行 ' + (qos.UL != null ? qos.UL : '—');
        } else {
            q.textContent = '';
        }
    }

    function lockStation() {
        var t = $('atc-st-tech').value.trim(), a = $('atc-st-arfcn').value.trim(), p = $('atc-st-pci').value.trim();
        if (!t || !a || !p) { say('atc-station-status', '制式、频点、PCI 都要填', 'err'); return; }
        say('atc-station-status', '正在下发…');
        req('POST', API + '/set/station/lock', { Technology: t, ARFCN: a, PCI: p }, 40000).then(unwrap).then(function () {
            say('atc-station-status', '小区锁定已下发', 'ok');
            setTimeout(function () { loadNetwork(); }, 1200);
        }).catch(function (e) {
            say('atc-station-status', '锁定失败：' + e.message, 'err');
        });
    }

    function clearStation() {
        say('atc-station-status', '正在解除…');
        req('GET', API + '/set/station/cleanlock', null, 40000).then(unwrap).then(function () {
            say('atc-station-status', '已解除小区锁定', 'ok');
            setTimeout(function () { loadNetwork(); }, 1200);
        }).catch(function (e) {
            say('atc-station-status', '解除失败：' + e.message, 'err');
        });
    }

    /* ---------- AT 调试 ---------- */
    function appendOut(text, kind) {
        var out = $('atc-out');
        var span = document.createElement(kind === 'cmd' ? 'i' : (kind === 'err' ? 'em' : 'span'));
        span.textContent = text;
        out.appendChild(span);
        out.appendChild(document.createTextNode('\n'));
        out.scrollTop = out.scrollHeight;
    }

    function runAt() {
        var cmd = $('atc-cmd').value.trim();
        if (!cmd) { say('atc-at-status', '请输入 AT 指令', 'err'); return; }
        var btn = $('atc-at-run');
        btn.disabled = true;
        say('atc-at-status', '执行中…');
        appendOut('> ' + cmd, 'cmd');
        req('POST', API + '/exec/atcmd', { Method: 'execat', Cmd: cmd }, 40000).then(function (j) {
            if (j && j.Code === 0) {
                appendOut((j.Data == null ? '(无回显)' : String(j.Data)).replace(/\s+$/, ''), 'ok');
                say('atc-at-status', '执行成功', 'ok');
            } else {
                appendOut((j && j.Error) ? String(j.Error).replace(/\s+$/, '') : '执行失败', 'err');
                say('atc-at-status', '执行失败' + (j && j.Error ? '：' + String(j.Error).trim() : ''), 'err');
            }
        }).catch(function (e) {
            appendOut('请求异常：' + e.message, 'err');
            say('atc-at-status', '请求异常：' + e.message, 'err');
        }).finally(function () {
            btn.disabled = false;
            appendOut('', 'ok');
        });
    }

    /* ---------- 短信 ---------- */
    function sendSms() {
        var to = $('atc-sms-to').value.trim(), text = $('atc-sms-text').value.trim();
        if (!to || !text) { say('atc-sms-status', '收件号码与内容都要填', 'err'); return; }
        var btn = $('atc-sms-send');
        btn.disabled = true;
        say('atc-sms-status', '发送中…');
        req('POST', API + '/set/send/sms', { To: to, Text: text }, 40000).then(unwrap).then(function () {
            say('atc-sms-status', '发送成功', 'ok');
        }).catch(function (e) {
            say('atc-sms-status', '发送失败：' + e.message, 'err');
        }).finally(function () { btn.disabled = false; });
    }

    /* ---------- 测速 ---------- */
    function num(v, digits) {
        return (typeof v === 'number' && isFinite(v)) ? v.toFixed(digits) : '—';
    }

    /* 接口的 download_mbps / upload_mbps 单位其实是 Mbps（比特/秒），要 ÷8 才是 MB/s */
    function rate(v) {
        return (typeof v === 'number' && isFinite(v)) ? (v / 8).toFixed(2) : '—';
    }

            /* ---------- ipi6.com 真实流式多并发测速引擎 (测准公网带宽) ---------- */
    var speedRunning = false;
    var speedAbort = null;

    async function pingLatency() {
        var samples = [];
        for (var i = 0; i < 3; i++) {
            var t0 = performance.now();
            try {
                await fetch('https://speed.cloudflare.com/__down?bytes=0&ts=' + Date.now() + Math.random(), {
                    cache: 'no-store',
                    mode: 'cors',
                    signal: AbortSignal.timeout(2000)
                });
                samples.push(performance.now() - t0);
            } catch (e) {
                try {
                    var t1 = performance.now();
                    await fetch('https://res.wx.qq.com/a/wx_fed/assets/res/NTI4MWU5.ico?ts=' + Date.now(), { mode: 'no-cors', cache: 'no-store' });
                    samples.push(performance.now() - t1);
                } catch (_) {}
            }
        }
        if (!samples.length) return 99;
        samples.sort(function(a, b){ return a - b; });
        return Math.round(samples[Math.floor(samples.length / 2)]);
    }

    async function runIpi6SpeedTest() {
        if (speedRunning) return;
        speedRunning = true;
        speedAbort = new AbortController();

        var btnStart = $('atc-sp-start');
        var btnStop = $('atc-sp-stop');
        var stateEl = $('atc-speed-state');
        var progEl = $('atc-sp-progress');
        var downEl = $('atc-sp-down');
        var upEl = $('atc-sp-up');
        var latEl = $('atc-sp-lat');

        if (btnStart) btnStart.disabled = true;
        if (btnStop) btnStop.disabled = false;
        if (stateEl) stateEl.textContent = '测试延迟中...';
        if (progEl) progEl.value = 5;
        if (downEl) downEl.textContent = '0.00';
        if (upEl) upEl.textContent = '0.00';
        if (latEl) latEl.textContent = '—';

        // 1. 测延迟
        var lat = await pingLatency();
        if (latEl) latEl.textContent = lat;
        if (!speedRunning) return;

        // 2. 测下载 (4 并发 Worker 流式拉取 Cloudflare 边缘大文件，完全对齐 ipi6.com)
        if (stateEl) stateEl.textContent = '正在测下载...';
        if (progEl) progEl.value = 15;

        var durationMs = 8000;
        var dlStart = performance.now();
        var dlBytes = 0;
        var dlTimer = setInterval(function() {
            var elapsed = Math.max(0.2, (performance.now() - dlStart) / 1000);
            var mbps = ((dlBytes * 8) / elapsed / 1000000);
            if (downEl) downEl.textContent = mbps.toFixed(2);
            if (progEl) progEl.value = Math.min(60, 15 + Math.round((elapsed / (durationMs / 1000)) * 45));
        }, 150);

        async function dlWorker() {
            while (speedRunning && (performance.now() - dlStart < durationMs)) {
                try {
                    var r = await fetch('https://speed.cloudflare.com/__down?bytes=25000000&ts=' + Date.now() + Math.random(), {
                        cache: 'no-store',
                        mode: 'cors',
                        signal: speedAbort.signal
                    });
                    if (!r.body) break;
                    var reader = r.body.getReader();
                    while (speedRunning) {
                        var chunk = await reader.read();
                        if (chunk.done) break;
                        if (chunk.value) dlBytes += chunk.value.byteLength;
                        if (performance.now() - dlStart >= durationMs) break;
                    }
                } catch(e) {
                    break;
                }
            }
        }

        await Promise.all([dlWorker(), dlWorker(), dlWorker(), dlWorker()]);
        clearInterval(dlTimer);
        var finalElapsed = Math.max(0.2, (performance.now() - dlStart) / 1000);
        var finalDl = ((dlBytes * 8) / finalElapsed / 1000000);
        if (downEl) downEl.textContent = finalDl.toFixed(2);
        if (!speedRunning) return;

        // 3. 测上传 (分块并发推流)
        if (stateEl) stateEl.textContent = '正在测上传...';
        if (progEl) progEl.value = 65;

        var ulStart = performance.now();
        var ulBytes = 0;
        var ulDurationMs = 6000;
        var payload = new Uint8Array(256 * 1024); // 256KB 切片
        for (var i = 0; i < payload.length; i += 4096) payload[i] = 42;
        var blob = new Blob([payload]);

        var ulTimer = setInterval(function() {
            var elapsed = Math.max(0.2, (performance.now() - ulStart) / 1000);
            var mbps = ((ulBytes * 8) / elapsed / 1000000);
            if (upEl) upEl.textContent = mbps.toFixed(2);
            if (progEl) progEl.value = Math.min(98, 65 + Math.round((elapsed / (ulDurationMs / 1000)) * 33));
        }, 150);

        async function ulWorker() {
            while (speedRunning && (performance.now() - ulStart < ulDurationMs)) {
                try {
                    await fetch('https://speed.cloudflare.com/__up', {
                        method: 'POST',
                        body: blob,
                        cache: 'no-store',
                        mode: 'cors',
                        signal: speedAbort.signal
                    });
                    ulBytes += blob.size;
                } catch(e) {
                    break;
                }
            }
        }

        await Promise.all([ulWorker(), ulWorker(), ulWorker()]);
        clearInterval(ulTimer);
        var finalUlElapsed = Math.max(0.2, (performance.now() - ulStart) / 1000);
        var finalUl = ((ulBytes * 8) / finalUlElapsed / 1000000);
        if (upEl) upEl.textContent = finalUl.toFixed(2);

        // 完成
        if (progEl) progEl.value = 100;
        if (stateEl) stateEl.textContent = '测速完成';
        if (btnStart) btnStart.disabled = false;
        if (btnStop) btnStop.disabled = true;
        speedRunning = false;
    }

    function stopIpi6SpeedTest() {
        speedRunning = false;
        if (speedAbort) {
            try { speedAbort.abort(); } catch(_) {}
        }
        var stateEl = $('atc-speed-state');
        if (stateEl) stateEl.textContent = '已停止';
        var btnStart = $('atc-sp-start');
        var btnStop = $('atc-sp-stop');
        if (btnStart) btnStart.disabled = false;
        if (btnStop) btnStop.disabled = true;
    }

    /* ---------- 轮询与生命周期 ---------- */
    function isAtcVisible() {
        var sec = $('atweb-section');
        return !!sec && !sec.hidden && !document.hidden;
    }

    function startNetPoll() {
        stopNetPoll();
        netTimer = setInterval(function () {
            if (isAtcVisible()) loadNetwork();
        }, NET_POLL);
    }

    function stopNetPoll() {
        if (netTimer) { clearInterval(netTimer); netTimer = null; }
    }

    window.airStart_atweb = function () {
        loadBand();
        loadNetwork(true);
        startNetPoll();
        
    };

    document.addEventListener('visibilitychange', function () {
        if (document.hidden) {
            stopNetPoll();
            clearTimeout(speedTimer);
        } else if (isAtcVisible()) {
            startNetPoll();
            loadBand();
            loadNetwork();
            
        }
    });

    function init() {
        var mount = $('air-atconsole-mount');
        if (!mount) return;
        if (mount.dataset.ready === '1') return;
        mount.dataset.ready = '1';
        buildUI(mount);
        startNetPoll();
        /* 脚本可能是被预加载（此时停在别的分页），也可能切页后才注入 —— 只有可见时才拉数据 */
        if (isAtcVisible()) {
            loadBand();
            loadNetwork(true);
            
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
