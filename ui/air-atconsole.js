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

            /* —— 测速 —— */
            '  <div class="air-atc-pane" data-atc-pane="speed">',
            '    <div class="air-atc-card">',
            '      <div class="air-atc-card-head">',
            '        <h3 class="air-atc-card-title">网络测速</h3>',
            '        <span id="atc-speed-state" class="air-atc-status">未开始</span>',
            '      </div>',
            '      <div class="air-atc-speed-grid">',
            '        <div class="air-atc-speed-item"><span>下载速度</span><strong id="atc-sp-down">—</strong><small>MB/s</small></div>',
            '        <div class="air-atc-speed-item"><span>上传速度</span><strong id="atc-sp-up">—</strong><small>MB/s</small></div>',
            '        <div class="air-atc-speed-item"><span>HTTP 延迟</span><strong id="atc-sp-lat">—</strong><small>ms</small></div>',
            '      </div>',
            '      <progress id="atc-sp-progress" class="air-atc-progress" value="0" max="109051904"></progress>',
            '      <p id="atc-sp-note" class="air-atc-hint">测速在设备侧发起，量的是随身 WiFi 到公网的链路能力，不含设备再转发给电脑那一段。节点 南航·南京 · 4 连接并发 · 单次约 124 MiB</p>',
            '      <div class="air-atc-actions">',
            '        <button type="button" id="atc-sp-start" class="air-atc-btn is-primary">开始测速</button>',
            '        <button type="button" id="atc-sp-stop" class="air-atc-btn" disabled>停止</button>',
            '      </div>',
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
        $('atc-sp-start').addEventListener('click', function () { speedRequest('POST'); });
        $('atc-sp-stop').addEventListener('click', function () { speedRequest('DELETE'); });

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
        if (tab === 'speed') { speedRequest('GET'); }
        if (tab === 'station') { loadNetwork(); }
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

    function renderSpeed(s) {
        speedState = s.state || 'idle';
        $('atc-sp-down').textContent = rate(s.download_mbps);
        $('atc-sp-up').textContent = rate(s.upload_mbps);
        $('atc-sp-lat').textContent = num(s.latency_ms, 1);
        var running = speedState === 'running';
        $('atc-sp-start').disabled = running;
        $('atc-sp-stop').disabled = !running;
        var budget = s.budget_bytes || 109051904;
        $('atc-sp-progress').max = budget;
        $('atc-sp-progress').value = speedState === 'done' ? budget : (s.bytes || 0);
        var names = { idle: '未开始', done: '完成', cancelled: '已停止', failed: s.error || '测速失败' };
        var phases = { latency: '测量延迟', warmup: '预热下载连接', download: '测量下载', upload: '测量上传' };
        var label = running ? (phases[s.phase] || '测速中') : (names[speedState] || speedState);
        var extra = ((s.bytes || s.node) ?
            ' · ' + ((s.bytes || 0) / 1048576).toFixed(1) + ' MiB' +
            (s.node ? ' · ' + s.node : '') +
            (s.download_limited ? ' · 数据量已测满' : '') : '');
        say('atc-speed-state', label + extra, running ? '' : (speedState === 'failed' ? 'err' : (speedState === 'done' ? 'ok' : '')));
    }

    function speedRequest(method) {
        if (speedBusy) return;
        speedBusy = true;
        clearTimeout(speedTimer);
        var ctrl = new AbortController();
        var to = setTimeout(function () { ctrl.abort(); }, 12000);
        var opt = { method: method, cache: 'no-store', signal: ctrl.signal };
        if (method === 'POST') {
            opt.headers = { 'Content-Type': 'application/json' };
            opt.body = JSON.stringify({ confirm: true });
        }
        fetch('/air-api/speedtest', opt).then(function (r) {
            return r.json().then(function (d) {
                if (!r.ok) throw new Error(d.error || ('请求失败（' + r.status + '）'));
                return d;
            });
        }).then(function (d) {
            renderSpeed(d);
        }).catch(function (e) {
            say('atc-speed-state', e.name === 'AbortError' ? '请求超时' : e.message, 'err');
            $('atc-sp-start').disabled = speedState === 'running';
        }).finally(function () {
            clearTimeout(to);
            speedBusy = false;
            if (isAtcVisible()) {
                speedTimer = setTimeout(function () { speedRequest('GET'); }, speedState === 'running' ? 1000 : 5000);
            }
        });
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
        speedRequest('GET');
    };

    document.addEventListener('visibilitychange', function () {
        if (document.hidden) {
            stopNetPoll();
            clearTimeout(speedTimer);
        } else if (isAtcVisible()) {
            startNetPoll();
            loadBand();
            loadNetwork();
            speedRequest('GET');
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
            speedRequest('GET');
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
