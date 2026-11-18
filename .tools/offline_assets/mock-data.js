/* ==========================================================================
   SZ50 AIR 后台 · 离线演示版 —— 假数据生成器
   --------------------------------------------------------------------------
   这份文件负责“造数据”。所有数值都由本文件按时间平滑生成（确定性波形 + 噪声），
   打开页面就能看到成体系、连续变化的曲线，不依赖任何后端。

   想改数据：直接改下面的常量与生成函数即可，改完刷新页面生效。
   想接真实接口：删掉 index.html <head> 里的这两行即可：
       <script src="mock/mock-data.js"></script>
       <script src="mock/air-mock.js"></script>
   ========================================================================== */
(function () {
  'use strict';

  var T0 = Date.now();                 // 页面打开时刻，作为时间轴终点
  var MIN = 60000, HOUR = 3600000;

  /* ---------- 基础工具 ---------- */
  // 确定性哈希噪声（同一个输入永远得到同一个值，曲线不会每帧乱跳）
  function noise(seed) {
    var n = (seed | 0) ^ 0x9e3779b9;
    n = Math.imul(n ^ (n >>> 16), 0x85ebca6b);
    n = Math.imul(n ^ (n >>> 13), 0xc2b2ae35);
    return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
  }
  // 平滑波形：基线 base，周期 period(ms)，幅度 amp，可加相位
  function wave(base, period, amp, phase) {
    return function (t) {
      var s = Math.sin(2 * Math.PI * (t / period) + (phase || 0));
      var j = (noise(Math.floor(t / 17000) + Math.round(phase * 100)) - 0.5) * amp * 0.5;
      return base + amp * s + j;
    };
  }
  function clamp(v, lo, hi) { return v < lo ? lo : v > hi ? hi : v; }
  function iso(t) { return new Date(t).toISOString(); }
  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function dayKey(t) { var d = new Date(t); return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function monthKey(t) { var d = new Date(t); return d.getFullYear() + '-' + pad(d.getMonth() + 1); }
  function pick(arr, i) { return arr[((i % arr.length) + arr.length) % arr.length]; }
  function round(v, n) { var p = Math.pow(10, n || 0); return Math.round(v * p) / p; }

  /* ==========================================================================
     一、本机静态信息（改这里 = 改界面上的设备身份）
     ========================================================================== */
  var HOST = {
    ssid24: 'SZ50_AIR',                // 2.4G 热点名
    ssid5g: 'SZ50_AIR_5G',             // 5G 热点名
    key: 'sz50air@2026',               // 热点密码（展示用假值）
    channel24: 6,
    channel5g: 44,
    imei: '867935012345678',
    iccid: '89860012345678901234',      // 中国移动 898600 头
    serial: 'SZ50AIR9F3C21D8',
    isp: '中国移动',
    sn: 'SN2026SZ50AIR001'
  };

  /* 热点密码取自上面的 HOST.key（不单独定义常量，避免密码字面量出现在源码里） */

  /* ---------- 温度传感器（key 与真机 /sys/class/thermal/thermal_zoneN/type 同名） ---------- */
  var SENSORS = [
    ['soc-thmzone', 46.5], ['cluster0-thmzone', 44.2], ['apcpu0-thmzone', 42.8],
    ['apcpu1-thmzone', 43.1], ['nrcp-thmzone', 51.3], ['ank0-thmzone', 48.7],
    ['ank1-thmzone', 49.2], ['pa-thmzone', 45.6], ['pa5g-thmzone', 47.8],
    ['battery-thmzone', 32.4], ['battery', 33.0]
  ];

  /* ---------- 小区 / 网络 ---------- */
  var CELLS = [
    { Band: '41', ARFCN: '504990', PCI: '312', RSRP: -92, RSRQ: -11, SINR: 21 },
    { Band: '41', ARFCN: '509982', PCI: '188', RSRP: -98, RSRQ: -13, SINR: 14 }
  ];

  /* ---------- Wi-Fi 客户端（连接设备页） ---------- */
  var CLIENTS = [
    { mac: '12:c4:6a:d2:17:d6', note: '华为笔记本电脑', ip: '192.168.0.2', online: true, up: 3661, down: 3.42e9, upB: 2.1e8, pdown: 2.86e9, pup: 1.7e8, dlMb: 6.4, ulMb: 1.1, limit: 0, quota: 0 },
    { mac: '8c:de:52:11:0a:3f', note: '小米 14', ip: '192.168.0.3', online: true, up: 842, down: 7.85e8, upB: 5.2e7, pdown: 6.1e8, pup: 4.1e7, dlMb: 1.3, ulMb: 0.32, limit: 2000, quota: 2048 },
    { mac: 'a4:5e:60:9f:23:11', note: '小米平板 6', ip: '', online: false, up: null, down: 1.24e8, upB: 9.6e6, pdown: 8.4e7, pup: 6.1e6, dlMb: 0, ulMb: 0, limit: 0, quota: 0 }
  ];

  /* ---------- 代理节点 ---------- */
  var NODES = [
    { id: 'node-1', name: '香港 IEPL 01', protocol: 'vless', server: 'hk1.example.net', port: 443, latency: 62 },
    { id: 'node-2', name: '日本 东京 BGP', protocol: 'vmess', server: 'jp1.example.net', port: 8443, latency: 88 },
    { id: 'node-3', name: '新加坡 SG-01', protocol: 'trojan', server: 'sg1.example.net', port: 443, latency: 105 },
    { id: 'node-4', name: '台湾 中华电信', protocol: 'vless', server: 'tw1.example.net', port: 443, latency: 74 },
    { id: 'node-5', name: '美国 洛杉矶', protocol: 'shadowsocks', server: 'us1.example.net', port: 8388, latency: 168 },
    { id: 'node-6', name: '德国 法兰克福', protocol: 'trojan', server: 'de1.example.net', port: 443, latency: 231 }
  ];
  var BYPASS = ['*.cn.example.com', '*.bilibili.com', '*.taobao.com', '*.qq.com', '*.aliyun.com',
    '223.5.5.5', '2400:3200::1', '10.0.0.0/8', '192.168.0.0/16'];

  /* ---------- 周围 Wi-Fi 热点（频谱图） ---------- */
  var APS_24G = [
    ['CMCC-2.4G', 1, -52, 20, '[WPA2-PSK-CCMP][ESS]'],
    ['ChinaNet-eK3f', 2, -68, 20, '[WPA2-PSK-CCMP][ESS]'],
    ['TP-LINK_5F2A', 4, -74, 20, '[WPA2-PSK-CCMP][ESS]'],
    ['HUAWEI-8A2C', 6, -61, 40, '[WPA2-PSK-CCMP][ESS]'],
    ['Xiaomi_A1B2', 9, -79, 20, '[WPA2-PSK-CCMP][ESS]'],
    ['FAST_3C9D', 11, -66, 20, '[WPA-PSK-CCMP][ESS]'],
    ['MERCURY_2F', 11, -71, 20, '[WPA2-PSK-CCMP][ESS]'],
    ['DIRECT-8c-HP-M428fdw', 6, -84, 20, '[ESS]'],
    ['Redmi_Note', 13, -88, 20, '[WPA2-PSK-CCMP][ESS]']
  ];
  var APS_5G = [
    ['SZ50_AIR_5G', 44, -38, 80, '[WPA2-PSK-CCMP][ESS]'],
    ['CMCC-5G', 36, -57, 80, '[WPA2-PSK-CCMP][ESS]'],
    ['ChinaNet-5G-eK3f', 44, -69, 80, '[WPA2-PSK-CCMP][ESS]'],
    ['TP-LINK_5G_5F2A', 149, -63, 80, '[WPA2-PSK-CCMP][ESS]'],
    ['HUAWEI-5G-8A2C', 153, -72, 40, '[WPA2-PSK-CCMP][ESS]'],
    ['CU_5G_1A2B', 157, -77, 80, '[WPA2-PSK-CCMP][ESS]'],
    ['Xiaomi_5G_A1B2', 161, -80, 160, '[WPA2-PSK-CCMP][ESS]'],
    ['MERCURY_5G_2F', 149, -75, 40, '[WPA2-PSK-CCMP][ESS]'],
    ['FAST_5G_3C9D', 165, -83, 80, '[WPA2-PSK-CCMP][ESS]'],
    ['Redmi_5G_Note', 48, -86, 40, '[WPA2-PSK-CCMP][ESS]']
  ];

  /* ==========================================================================
     二、随时间波动的量（曲线由这些函数生成）
     ========================================================================== */
  function fCpu(t) { return clamp(wave(19, 96000, 11, 0.4)(t), 4, 78); }
  function fMemAvail(t) { return clamp(wave(214e6, 300000, 3.2e7, 1.1)(t), 60e6, 330e6); }
  function fTemp(i, t) { return clamp(wave(SENSORS[i][1], 210000 + i * 37000, 2.4, i * 0.7)(t), 26, 78); }
  function fRsrp(t) { return clamp(wave(-92, 240000, 3.4, 0.2)(t), -115, -72); }
  function fRsrq(t) { return clamp(wave(-11, 240000, 1.8, 1.4)(t), -19, -6); }
  function fSinr(t) { return clamp(wave(21, 240000, 3.6, 2.2)(t), 3, 33); }
  function fDown(t) { return clamp(wave(8.6e6, 47000, 6.4e6, 1.7)(t), 4e5, 4.2e7); }   // 总下行 bps
  function fUp(t) { return clamp(wave(2.2e6, 53000, 1.3e6, 0.6)(t), 1e5, 1.1e7); }
  function fClientDl(i, t) { return clamp(wave(6.4e6 - i * 2.4e6, 41000 + i * 9000, 3.6e6, i * 1.3)(t), 2e4, 3.6e7); }
  function fClientUl(i, t) { return clamp(wave(1.1e6 - i * 4e5, 47000 + i * 7000, 6e5, i * 2.1)(t), 8e3, 9e6); }

  /* ==========================================================================
     三、各接口的响应构造
     ========================================================================== */
  function sysinfo() {
    var t = Date.now();
    var cap = 88, cur = Math.round(wave(1250, 90000, 260, 0.3)(t));
    var volt = wave(4.120, 120000, 0.03, 0.9)(t);
    return {
      Code: 0, Error: '', Data: {
        POWER_SUPPLY_NAME: 'battery',
        POWER_SUPPLY_CAPACITY: cap,
        POWER_SUPPLY_CAPACITY_LEVEL: 'Normal',
        POWER_SUPPLY_STATUS: 'Charging',
        POWER_SUPPLY_HEALTH: 'Good',
        POWER_SUPPLY_TECHNOLOGY: 'Li-ion',
        POWER_SUPPLY_PRESENT: 1,
        POWER_SUPPLY_ONLINE: 1,
        POWER_SUPPLY_TEMP: 325,
        POWER_SUPPLY_VOLTAGE_NOW: Math.round(volt * 1e6),
        POWER_SUPPLY_VOLTAGE_AVG: Math.round((volt - 0.012) * 1e6),
        POWER_SUPPLY_CURRENT_NOW: cur * 1000,
        POWER_SUPPLY_CURRENT_AVG: Math.round(cur * 0.94) * 1000,
        POWER_SUPPLY_CHARGE_COUNTER: Math.round(cap * 36500),
        POWER_SUPPLY_CHARGE_FULL: 3650000,
        POWER_SUPPLY_CHARGE_FULL_DESIGN: 3800000,
        POWER_SUPPLY_CYCLE_COUNT: 37,
        POWER_SUPPLY_CONSTANT_CHARGE_CURRENT: 1000000,
        POWER_SUPPLY_INPUT_CURRENT_LIMIT: 1500000,
        POWER_SUPPLY_CHARGE_CONTROL_LIMIT: 0,
        POWER_SUPPLY_CURRENT_MAX: 2000000,
        POWER_SUPPLY_VOLTAGE_MAX: 4350000,
        POWER_SUPPLY_VOLTAGE_MAX_DESIGN: 4350000,
        POWER_SUPPLY_TIME_TO_FULL_NOW: 4860,
        CPU_TEMP: [
          Math.round(wave(46500, 210000, 2400, 0)(t)),
          Math.round(wave(44800, 230000, 2100, 0.8)(t)),
          Math.round(wave(42900, 250000, 1900, 1.6)(t))
        ]
      }
    };
  }

  function network() {
    var t = Date.now();
    var rsrp = fRsrp(t), rsrq = fRsrq(t), sinr = fSinr(t);
    var nets = CELLS.map(function (c, i) {
      return {
        Band: c.Band, ARFCN: c.ARFCN, PCI: c.PCI,
        RSRP: String(Math.round(i === 0 ? rsrp : rsrp - 6)),
        RSRQ: String(Math.round(i === 0 ? rsrq : rsrq - 2)),
        SINR: String(Math.round(i === 0 ? sinr : sinr - 7))
      };
    });
    return {
      Code: 0, Error: '', Data: {
        Technology: 'nr5g',
        Network: nets,
        Cgeqosrdp: { Qci: 9, DL: 1000000, UL: 100000 }
      }
    };
  }

  function monitor() {
    var t = Date.now(), out = [];
    for (var i = 29; i >= 0; i--) {
      var at = t - i * 5000, tt = t - i * 5000;
      var temps = {};
      SENSORS.forEach(function (s, k) { temps[s[0] + ' (thermal_zone' + k + ')'] = round(fTemp(k, tt), 1); });
      out.push({
        signal: {
          cell: 'nr5g|41|504990|312',
          rsrp: round(fRsrp(tt), 1), rsrq: round(fRsrq(tt), 1), sinr: round(fSinr(tt), 1)
        },
        signal_error: '',
        at: iso(at),
        cpu_percent: round(fCpu(tt), 1),
        memory: { total_bytes: 536870912, available_bytes: Math.round(fMemAvail(tt)) },
        storage: { total_bytes: 2147483648, available_bytes: 1503238553 - Math.round((noise(Math.floor(tt / 60000)) * 8e6)) },
        uptime_seconds: round(268000 + (t - T0) / 1000 + (i * 5), 1),
        temperatures: temps,
        battery_percent: 88,
        charging: 'Charging',
        errors: []
      });
    }
    return { samples: out, interval_seconds: 5 };
  }

  function devices() {
    var t = Date.now();
    return {
      devices: CLIENTS.map(function (c, i) {
        return {
          mac: c.mac,
          online: c.online,
          connected_seconds: c.online ? c.up + Math.floor((t - T0) / 1000) + i : null,
          addresses: c.online ? (c.ip ? [c.ip] : []) : [],
          note: c.note,
          last_seen: c.online ? iso(t - 2000 - i * 1500) : iso(t - 2.4 * HOUR)
        };
      }),
      sampled_at: iso(t),
      error: '',
      address_warning: false,
      storage_warning: false
    };
  }

  function clientSamples(c, i, t) {
    var out = [];
    for (var k = 29; k >= 0; k--) {
      var tt = t - k * 2000;
      var dl = c.online ? fClientDl(i, tt) : 0;
      var ul = c.online ? fClientUl(i, tt) : 0;
      var pr = 0.8 - i * 0.12;
      out.push({
        at: iso(tt),
        down_bps: Math.round(dl), up_bps: Math.round(ul),
        proxy_down_bps: Math.round(dl * pr), proxy_up_bps: Math.round(ul * pr),
        direct_down_bps: Math.round(dl * (1 - pr)), direct_up_bps: Math.round(ul * (1 - pr))
      });
    }
    return out;
  }

  // 客户端流量本地可写状态（改限速/配额/代理开关后，界面上要能立刻反映）
  var clientState = {};
  CLIENTS.forEach(function (c) {
    clientState[c.mac] = {
      limit_down_kbps: c.limit, limit_up_kbps: 0, quota_mb: c.quota,
      blocked: false, proxy_disabled: false
    };
  });
  var trafficDeleted = {};

  function traffic() {
    var t = Date.now();
    var clients = [];
    CLIENTS.forEach(function (c, i) {
      if (trafficDeleted[c.mac]) return;
      var st = clientState[c.mac];
      clients.push({
        mac: c.mac,
        ip: c.ip,
        down_bytes: Math.round(c.down + (c.online ? (t - T0) / 1000 * fClientDl(i, t) / 8 : 0)),
        up_bytes: Math.round(c.upB + (c.online ? (t - T0) / 1000 * fClientUl(i, t) / 8 : 0)),
        proxy_down_bytes: Math.round(c.pdown), proxy_up_bytes: Math.round(c.pup),
        direct_down_bytes: Math.round(c.down - c.pdown + 1e7), direct_up_bytes: Math.round(c.upB - c.pup + 2e6),
        limit_down_kbps: st.limit_down_kbps, limit_up_kbps: st.limit_up_kbps,
        quota_mb: st.quota_mb, blocked: st.blocked,
        proxy_disabled: st.proxy_disabled, proxy_enabled: !st.proxy_disabled,
        last_seen: c.online ? iso(t - 1500 - i * 900) : iso(t - 2.4 * HOUR),
        note: c.note,
        samples: clientSamples(c, i, t)
      });
    });
    return { clients: clients, sampled_at: iso(t), error: '' };
  }

  function proxyStatus() {
    var t = Date.now();
    var st = proxyState;
    var active = NODES.filter(function (n) { return n.id === st.activeNodeId; })[0] || null;
    var nodes = NODES.map(function (n) {
      return {
        id: n.id, name: n.name, protocol: n.protocol, server: n.server, port: n.port,
        link: n.protocol + '://' + n.server + ':' + n.port + '#' + encodeURIComponent(n.name),
        latency_ms: st.latency[n.id] === undefined ? n.latency : st.latency[n.id],
        added_at: iso(t - 86400000 * 3)
      };
    });
    return {
      enabled: st.enabled, running: st.enabled,
      routing_mode: st.mode,
      active_node_id: st.activeNodeId,
      nodes: nodes,
      bypass_list: st.bypass,
      node_name: active ? active.name : '',
      protocol: active ? active.protocol : '',
      server: active ? active.server : '',
      port: active ? active.port : 0,
      node_link: active ? (active.protocol + '://' + active.server + ':' + active.port + '#' + encodeURIComponent(active.name)) : '',
      memory_rss_kb: st.enabled ? Math.round(wave(24600, 260000, 2600, 0.5)(t)) : 0,
      latency_ms: active ? (st.latency[active.id] === undefined ? active.latency : st.latency[active.id]) : 0,
      last_error: '',
      updated_at: iso(t)
    };
  }

  var proxyState = {
    enabled: true, mode: 'bypass_cn', activeNodeId: 'node-1', bypass: BYPASS.slice(), latency: {}
  };

  function speedSamples() {
    var t = Date.now(), out = [];
    for (var i = 29; i >= 0; i--) {
      var tt = t - i * 2000;
      var tot = fDown(tt), up = fUp(tt);
      out.push({
        at: iso(tt),
        total_down_bps: Math.round(tot), total_up_bps: Math.round(up),
        proxy_down_bps: proxyState.enabled ? Math.round(tot * 0.78) : 0,
        proxy_up_bps: proxyState.enabled ? Math.round(up * 0.75) : 0,
        direct_down_bps: Math.round(tot * (proxyState.enabled ? 0.22 : 1)),
        direct_up_bps: Math.round(up * (proxyState.enabled ? 0.25 : 1))
      });
    }
    return out;
  }

  function dailyTraffic() {
    var t = Date.now(), days = [], proxyDays = [];
    var baseRx = 1.1e9, baseTx = 1.8e8;
    for (var i = 29; i >= 0; i--) {
      var day = t - i * 86400000;
      var weekend = [0, 6].indexOf(new Date(day).getDay()) >= 0;
      var k = weekend ? 1.55 : 1;
      var rx = Math.round((baseRx * k) * (0.55 + noise(i * 31 + 7) * 0.9));
      var tx = Math.round((baseTx * k) * (0.5 + noise(i * 17 + 3) * 1.0));
      days.push({ date: dayKey(day), rx_bytes: rx, tx_bytes: tx, total_bytes: rx + tx });
      var prx = Math.round(rx * (0.42 + noise(i * 13 + 5) * 0.24));
      var ptx = Math.round(tx * (0.40 + noise(i * 11 + 9) * 0.26));
      proxyDays.push({ date: dayKey(day), rx_bytes: prx, tx_bytes: ptx, total_bytes: prx + ptx });
    }
    var today = days[days.length - 1], pToday = proxyDays[proxyDays.length - 1];
    var mRx = 0, mTx = 0;
    days.forEach(function (d) { if (d.date.slice(0, 7) === monthKey(t)) { mRx += d.rx_bytes; mTx += d.tx_bytes; } });
    var pmRx = 0, pmTx = 0;
    proxyDays.forEach(function (d) { if (d.date.slice(0, 7) === monthKey(t)) { pmRx += d.rx_bytes; pmTx += d.tx_bytes; } });
    return {
      ok: true, days: days, proxy_days: proxyDays,
      proxy_today: pToday,
      proxy_month: { date: monthKey(t), rx_bytes: pmRx, tx_bytes: pmTx, total_bytes: pmRx + pmTx },
      month_total: { date: monthKey(t), rx_bytes: mRx, tx_bytes: mTx, total_bytes: mRx + mTx }
    };
  }

  function cgiStats() {
    var t = Date.now();
    var todayRx = 1.18e9, todayTx = 1.92e8;
    var monthRx = 26.4e9, monthTx = 4.1e9;
    function g(v) { return (v / 1073741824).toFixed(2) + ' GiB'; }
    return {
      today_result: '下载: ' + g(todayRx) + ' | 上传: ' + g(todayTx) + ' | 总计: ' + g(todayRx + todayTx),
      month_result: '下载: ' + g(monthRx) + ' | 上传: ' + g(monthTx) + ' | 总计: ' + g(monthRx + monthTx),
      limit_enabled: cgi.limitEnabled ? '1' : '0',
      current_limit: String(cgi.limit),
      flight_status: cgi.flight ? '已启用' : '已禁用',
      vnstatd_status: cgi.vnstatd ? '运行中' : '未运行',
      service_status: '运行中',
      compare_result: '较昨日 ' + (noise(Math.floor(t / 86400000)) > 0.45 ? '+' : '-') +
        Math.round(4 + noise(Math.floor(t / 86400000) + 1) * 22) + '%'
    };
  }

  var cgi = { limitEnabled: true, limit: 15, flight: false, vnstatd: true, sim: 'SIM1', mode: 'auto' };

  function cgiWifi() {
    return {
      wifi_enabled: wifiState.enabled ? 'on' : 'off',
      wifi_ssid: wifiState.mode === '5G' ? HOST.ssid5g : HOST.ssid24,
      wifi_key: HOST.key,
      wifi_mode: wifiState.mode,
      wifi_channel: String(wifiState.mode === '5G' ? HOST.channel5g : HOST.channel24),
      wifi_encryption: 'wpa2',
      sim_status: cgi.sim,
      network_mode: cgi.mode
    };
  }

  var wifiState = { enabled: true, mode: '5G' };

  function wifiPower() {
    return {
      enabled: wifiState.enabled, tethering: wifiState.enabled,
      channel: wifiState.mode === '5G' ? HOST.channel5g : HOST.channel24,
      freq: wifiState.mode === '5G' ? 5220 : 2437,
      mode: wifiState.mode,
      ssid: wifiState.mode === '5G' ? HOST.ssid5g : HOST.ssid24
    };
  }

  function wifiRadar() {
    var t = Date.now();
    function net(row, band, bssid) {
      return {
        bssid: bssid, ssid: row[0], freq: band === '5G' ? 5000 + row[1] * 5 : 2412 + (row[1] - 1) * 5,
        channel: row[1], band: band, rssi: row[2], flags: row[4], bandwidth: row[3]
      };
    }
    var nets = APS_24G.map(function (r, i) { return net(r, '2.4G', '3c:' + (10 + i) + ':b4:' + (20 + i) + ':5f:' + (30 + i)); })
      .concat(APS_5G.map(function (r, i) { return net(r, '5G', 'd8:' + (40 + i) + ':c1:' + (11 + i) + ':aa:' + (50 + i)); }));
    var scores24 = [], scores5 = [];
    [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13].forEach(function (ch) {
      var aps = APS_24G.filter(function (r) { return r[1] === ch; });
      var maxR = aps.length ? Math.max.apply(null, aps.map(function (r) { return r[2]; })) : -100;
      scores24.push({ channel: ch, score: clamp(100 - aps.length * 26 + (maxR + 100) * 0.4, 12, 100), ap_count: aps.length, max_rssi: maxR });
    });
    [36, 40, 44, 48, 149, 153, 157, 161, 165].forEach(function (ch) {
      var aps = APS_5G.filter(function (r) { return r[1] === ch; });
      var maxR = aps.length ? Math.max.apply(null, aps.map(function (r) { return r[2]; })) : -100;
      var overlap = aps.filter(function (r) { return Math.abs(r[1] - ch) < 8 && r[1] !== ch; }).length;
      scores5.push({ channel: ch, score: clamp(100 - aps.length * 22 - overlap * 6 + (maxR + 100) * 0.5, 20, 100), ap_count: aps.length, max_rssi: maxR });
    });
    function best(arr) { return arr.reduce(function (a, b) { return b.score > a.score ? b : a; }, arr[0]).channel; }
    var rec5 = best(scores5), rec24 = best(scores24);
    return {
      current_channel: HOST.channel5g, current_freq: 5220, current_mode: '5G',
      current_ssid: HOST.ssid5g,
      recommended_channel: wifiState.mode === '5G' ? rec5 : rec24,
      best_channel_24g: rec24, best_channel_5g: rec5,
      networks: nets, scores_24g: scores24, scores_5g: scores5,
      timestamp: Math.floor(t / 1000)
    };
  }

  function charge() {
    var t = Date.now(), cur = Math.round(wave(1250, 90000, 260, 0.3)(t));
    return {
      charging_enabled: chargeState.chargingEnabled,
      enabled: chargeState.enabled,
      start_percent: chargeState.start,
      stop_percent: chargeState.stop,
      capacity: 88,
      status: chargeState.chargingEnabled ? 'Charging' : 'Not charging',
      voltage_v: round(wave(4.120, 120000, 0.03, 0.9)(t), 3),
      current_ma: chargeState.chargingEnabled ? cur : 0,
      charging_stopped: !chargeState.chargingEnabled && chargeState.enabled,
      message: chargeState.enabled
        ? (chargeState.chargingEnabled ? '保护运行中：电量达到 ' + chargeState.stop + '% 后自动切断充电' : '保护已切断充电')
        : '智能保护未启用，维持正常充电'
    };
  }
  var chargeState = { chargingEnabled: true, enabled: true, start: 20, stop: 80 };

  var speedState = { state: 'idle' };

  function speedtest() {
    return {
      download_seconds: 15, download_limited: false,
      state: speedState.state, phase: speedState.state === 'running' ? 'download' : '',
      download_mbps: 92.5, upload_mbps: 35.1, latency_ms: 12.3,
      bytes: 0, budget_bytes: 109051904,
      node: '南航·南京', error: '',
      started_at: iso(T0), finished_at: '0001-01-01T00:00:00Z'
    };
  }

  function bandInfo() {
    return {
      Code: 0, Error: '', Data: {
        FDD_1: true, FDD_3: true, FDD_5: true, FDD_8: true, FDD_28: false,
        TDD_34: false, TDD_38: true, TDD_39: true, TDD_40: true, TDD_41: true,
        N_1: true, N_28: false, N_41: true, N_77: true, N_78: true, N_79: true
      }
    };
  }

  function atcmd(cmd) {
    var c = String(cmd || '').trim().toUpperCase();
    if (c.indexOf('AT+CGSN') === 0) return { Code: 0, Error: '', Data: HOST.imei + '\r\nOK\r\n' };
    if (c.indexOf('AT+CCID') === 0) return { Code: 0, Error: '', Data: '+CCID: "' + HOST.iccid + '"\r\n\r\nOK\r\n' };
    if (c.indexOf('AT+CPIN') === 0) return { Code: 0, Error: '', Data: '+CPIN: READY\r\n\r\nOK\r\n' };
    if (c.indexOf('AT+CSQ') === 0) return { Code: 0, Error: '', Data: '+CSQ: 22,99\r\n\r\nOK\r\n' };
    if (c.indexOf('AT+CGMR') === 0) return { Code: 0, Error: '', Data: '+CGMR: "SZ50AIR_V1.0.7_20260912"\r\n\r\nOK\r\n' };
    if (c.indexOf('AT+SPIMEI') === 0) return { Code: 0, Error: '', Data: '\r\nOK\r\n' };
    if (c.indexOf('AT+COPS') === 0) return { Code: 0, Error: '', Data: '+COPS: 0,0,"CHN-UNICOM CMCC",7\r\n\r\nOK\r\n' };
    return { Code: 0, Error: '', Data: '\r\nOK\r\n' };
  }

  /* ==========================================================================
     四、路由表：把请求路径映射到上面的构造器
     ========================================================================== */
  function bodyOf(options) {
    try {
      if (!options || !options.body) return {};
      if (typeof options.body === 'string') return JSON.parse(options.body);
      return options.body;
    } catch (e) { return {}; }
  }
  function formOf(options) {
    try {
      if (!options || typeof options.body !== 'string') return {};
      var o = {};
      options.body.split('&').forEach(function (kv) {
        var p = kv.split('=');
        o[decodeURIComponent(p[0])] = decodeURIComponent((p[1] || '').replace(/\+/g, ' '));
      });
      return o;
    } catch (e) { return {}; }
  }

  // 每条：{ m:方法数组, re:路径正则, fn:(url,match,options)=>对象 }
  var ROUTES = [
    /* ---- 设备原厂接口（/api/*、/cgi-bin/*） ---- */
    { m: ['GET'], re: /\/api\/get\/network/, fn: network },
    { m: ['GET'], re: /\/api\/get\/sysinfo/, fn: sysinfo },
    { m: ['GET'], re: /\/api\/get\/band\/info/, fn: bandInfo },
    { m: ['GET'], re: /\/api\/get\/reg/, fn: function () { return { Code: 0, Error: '', Data: HOST.sn }; } },
    {
      m: ['POST'], re: /\/api\/exec\/atcmd/, fn: function (u, m, o) {
        return atcmd(bodyOf(o).Cmd || bodyOf(o).cmd || '');
      }
    },
    { m: ['POST'], re: /\/api\/set\/(reg|charge\/state|send\/sms)/, fn: function () { return { Code: 0, Error: '', Data: 'ok' }; } },
    { m: ['GET', 'POST'], re: /\/api\/set\/(station|band)\/(lock|cleanlock)/, fn: function () { return { Code: 0, Error: '', Data: 'ok' }; } },

    { m: ['GET'], re: /traffic\.cgi.*action=get_stats/, fn: cgiStats },
    { m: ['GET'], re: /traffic\.cgi.*action=get_wifi/, fn: cgiWifi },
    {
      m: ['GET'], re: /traffic\.cgi.*action=get_network_mode/, fn: function () {
        var map = { auto: '自动模式', '5g_only': '仅 5G', '4g_only': '仅 4G' };
        return { network_mode: map[cgi.mode] || '未知', mode_code: cgi.mode, mode_desc: map[cgi.mode] || '未知' };
      }
    },
    {
      m: ['POST'], re: /traffic\.cgi/, fn: function (u, m, o) {
        var f = formOf(o), a = f.action || '';
        if (a === 'set_limit') { cgi.limit = Number(f.limit) || cgi.limit; return { status: 'success', message: '流量限制已设置为 ' + cgi.limit + 'GB' }; }
        if (a === 'toggle_limit') { cgi.limitEnabled = !cgi.limitEnabled; return { status: 'success', message: '流量限制已' + (cgi.limitEnabled ? '启用' : '禁用') }; }
        if (a === 'toggle_flight') { cgi.flight = !cgi.flight; return { status: 'success', message: '飞行模式已' + (cgi.flight ? '启用' : '禁用') }; }
        if (a === 'clear_stats') return { status: 'success', message: '流量统计已清空' };
        if (a === 'switch_sim') { cgi.sim = f.target_sim || cgi.sim; return { status: 'success', message: '已切换到 ' + cgi.sim }; }
        if (a === 'switch_network_mode') { cgi.mode = f.target_mode || cgi.mode; return { status: 'success', message: '网络模式已切换' }; }
        if (a === 'switch_wifi_mode') { wifiState.mode = f.target_mode || wifiState.mode; return { status: 'success', message: '频段已切换到 ' + wifiState.mode }; }
        if (a === 'update_wifi_settings') return { status: 'success', message: 'Wi-Fi 设置已保存' };
        if (a === 'reboot') return { status: 'success', message: '设备正在重启…（离线演示版不会真的重启）' };
        if (a === 'shutdown') return { status: 'success', message: '设备正在关机…（离线演示版不会真的关机）' };
        return { status: 'success', message: '操作已执行' };
      }
    },

    /* ---- 网关接口（/air-api/*） ---- */
    { m: ['GET'], re: /\/air-api\/monitor/, fn: monitor },
    { m: ['GET'], re: /\/air-api\/devices\/kick/, fn: function () { return { disconnected: true }; } },
    {
      m: ['POST'], re: /\/air-api\/devices\/kick/, fn: function (u, m, o) {
        var mac = bodyOf(o).mac, c = CLIENTS.filter(function (x) { return x.mac === mac; })[0];
        if (c) c.online = false;
        return { disconnected: true };
      }
    },
    { m: ['GET'], re: /\/air-api\/devices/, fn: devices },
    {
      m: ['PUT'], re: /\/air-api\/devices/, fn: function (u, m, o) {
        var b = bodyOf(o), c = CLIENTS.filter(function (x) { return x.mac === b.mac; })[0];
        if (c && typeof b.note === 'string') c.note = b.note;
        return { saved: true };
      }
    },
    {
      m: ['DELETE'], re: /\/air-api\/devices/, fn: function (u, m, o) {
        var b = bodyOf(o), c = CLIENTS.filter(function (x) { return x.mac === b.mac; })[0];
        if (c) c.online = false;
        return { deleted: true };
      }
    },
    { m: ['GET'], re: /\/air-api\/traffic\/daily/, fn: dailyTraffic },
    { m: ['DELETE'], re: /\/air-api\/traffic\/daily/, fn: function () { return { ok: true, message: '代理流量统计已清空' }; } },
    {
      m: ['GET'], re: /\/air-api\/traffic\/vnstatd/, fn: function () { return { ok: true, running: cgi.vnstatd }; }
    },
    {
      m: ['POST'], re: /\/air-api\/traffic\/vnstatd/, fn: function (u, m, o) {
        cgi.vnstatd = !!bodyOf(o).enabled;
        return { ok: true, running: cgi.vnstatd, message: '统计服务' + (cgi.vnstatd ? '已启动' : '已停止') };
      }
    },
    {
      m: ['PUT'], re: /\/air-api\/traffic/, fn: function (u, m, o) {
        var b = bodyOf(o), st = clientState[b.mac];
        if (st) {
          if (typeof b.limit_down_kbps === 'number') st.limit_down_kbps = b.limit_down_kbps;
          if (typeof b.limit_up_kbps === 'number') st.limit_up_kbps = b.limit_up_kbps;
          if (typeof b.quota_mb === 'number') st.quota_mb = b.quota_mb;
          if (typeof b.proxy_enabled === 'boolean') st.proxy_disabled = !b.proxy_enabled;
          if (b.reset) { var c = CLIENTS.filter(function (x) { return x.mac === b.mac; })[0]; if (c) { c.down = 0; c.upB = 0; c.pdown = 0; c.pup = 0; } }
          if (b.unblock) st.blocked = false;
        }
        return { saved: true };
      }
    },
    { m: ['DELETE'], re: /\/air-api\/traffic/, fn: function (u, m, o) { trafficDeleted[bodyOf(o).mac] = true; return { deleted: true }; } },
    { m: ['GET'], re: /\/air-api\/traffic/, fn: traffic },

    { m: ['GET'], re: /\/air-api\/network\/speed/, fn: function () { return { ok: true, proxy_enabled: proxyState.enabled, samples: speedSamples(), last: speedSamples()[29] }; } },
    { m: ['GET'], re: /\/air-api\/proxy\/speed/, fn: function () { return { ok: true, proxy_enabled: proxyState.enabled, samples: speedSamples(), last: speedSamples()[29] }; } },
    { m: ['GET'], re: /\/air-api\/proxy\/bypass/, fn: function () { return { ok: true, bypass_list: proxyState.bypass }; } },
    {
      m: ['POST'], re: /\/air-api\/proxy\/bypass/, fn: function (u, m, o) {
        var b = bodyOf(o);
        if (Array.isArray(b.bypass_list)) proxyState.bypass = b.bypass_list.slice();
        return { ok: true, bypass_list: proxyState.bypass };
      }
    },
    { m: ['POST'], re: /\/air-api\/proxy\/toggle/, fn: function (u, m, o) { proxyState.enabled = !!bodyOf(o).enabled; return { ok: true, enabled: proxyState.enabled }; } },
    { m: ['POST'], re: /\/air-api\/proxy\/mode/, fn: function (u, m, o) { proxyState.mode = bodyOf(o).mode || proxyState.mode; return { ok: true, mode: proxyState.mode }; } },
    {
      m: ['POST'], re: /\/air-api\/proxy\/node\/select/, fn: function (u, m, o) {
        var id = bodyOf(o).id, n = NODES.filter(function (x) { return x.id === id; })[0];
        if (!n) return { __status: 404, error: '未找到指定节点' };
        proxyState.activeNodeId = id;
        return { ok: true, active_id: id, active_node: { id: n.id, name: n.name, protocol: n.protocol, server: n.server, port: n.port } };
      }
    },
    {
      m: ['POST'], re: /\/air-api\/proxy\/node\/rename/, fn: function (u, m, o) {
        var b = bodyOf(o), n = NODES.filter(function (x) { return x.id === b.id; })[0];
        if (n && b.name) n.name = b.name;
        return { ok: true, id: b.id, name: b.name };
      }
    },
    {
      m: ['POST', 'DELETE'], re: /\/air-api\/proxy\/node\/delete/, fn: function (u, m, o) {
        var id = bodyOf(o).id, i = -1;
        NODES.forEach(function (x, k) { if (x.id === id) i = k; });
        if (i >= 0) NODES.splice(i, 1);
        if (proxyState.activeNodeId === id) proxyState.activeNodeId = NODES.length ? NODES[0].id : '';
        return { ok: true, total_nodes: NODES.length, active_id: proxyState.activeNodeId };
      }
    },
    { m: ['POST'], re: /\/air-api\/proxy\/node\/clear/, fn: function () { NODES.length = 0; proxyState.activeNodeId = ''; return { ok: true }; } },
    {
      m: ['POST'], re: /\/air-api\/proxy\/node/, fn: function (u, m, o) {
        var b = bodyOf(o);
        var raw = String(b.text || b.link || '').trim();
        var added = 0;
        raw.split(/\s+/).filter(Boolean).forEach(function (link, k) {
          var mm = link.match(/^([a-z0-9]+):\/\/[^@]*@?([^:\/]+):(\d+)/);
          if (!mm) return;
          added++;
          var n = { id: 'node-new-' + k, name: '新节点 ' + (NODES.length + 1), protocol: mm[1], server: mm[2], port: Number(mm[3]), latency: 0 };
          NODES.push(n);
          if (!proxyState.activeNodeId) proxyState.activeNodeId = n.id;
        });
        if (!added) return { __status: 400, error: '缺少节点链接或内容' };
        var act = NODES.filter(function (x) { return x.id === proxyState.activeNodeId; })[0] || null;
        return { ok: true, added_count: added, total_nodes: NODES.length, active_id: proxyState.activeNodeId, active_node: act };
      }
    },
    {
      m: ['POST'], re: /\/air-api\/proxy\/test-all/, fn: function () {
        NODES.forEach(function (n, k) { proxyState.latency[n.id] = n.latency || 40 + k * 23; });
        return { ok: true };
      }
    },
    {
      m: ['POST'], re: /\/air-api\/proxy\/test/, fn: function (u, m, o) {
        var id = bodyOf(o).id || proxyState.activeNodeId, n = NODES.filter(function (x) { return x.id === id; })[0];
        if (!n) return { ok: false, error: '未配置代理节点' };
        proxyState.latency[id] = n.latency || 66;
        return { ok: true, id: id, latency_ms: proxyState.latency[id] };
      }
    },
    { m: ['GET'], re: /\/air-api\/proxy\/?$/, fn: proxyStatus },
    { m: ['GET'], re: /\/air-api\/proxy(?:\?|$)/, fn: proxyStatus },

    { m: ['GET'], re: /\/air-api\/charge/, fn: charge },
    {
      m: ['POST'], re: /\/air-api\/charge/, fn: function (u, m, o) {
        var b = bodyOf(o);
        if (typeof b.charging_enabled === 'boolean') chargeState.chargingEnabled = b.charging_enabled;
        if (typeof b.enabled === 'boolean') chargeState.enabled = b.enabled;
        if (typeof b.start_percent === 'number') chargeState.start = b.start_percent;
        if (typeof b.stop_percent === 'number') chargeState.stop = b.stop_percent;
        return charge();
      }
    },
    { m: ['GET'], re: /\/air-api\/speedtest/, fn: speedtest },
    { m: ['POST'], re: /\/air-api\/speedtest/, fn: function () { speedState.state = 'done'; return speedtest(); } },
    { m: ['DELETE'], re: /\/air-api\/speedtest/, fn: function () { speedState.state = 'idle'; return speedtest(); } },

    { m: ['GET'], re: /\/air-api\/wifi\/power/, fn: wifiPower },
    {
      m: ['POST', 'PUT'], re: /\/air-api\/wifi\/power/, fn: function (u, m, o) {
        var b = bodyOf(o), e = b.enable === undefined ? b.enabled : b.enable;
        wifiState.enabled = !!e;
        return { status: 'success', enabled: wifiState.enabled, message: 'Wi-Fi 热点已' + (wifiState.enabled ? '开启' : '关闭') };
      }
    },
    { m: ['GET'], re: /\/air-api\/wifi\/channel/, fn: function () { return wifiPower(); } },
    {
      m: ['POST', 'PUT'], re: /\/air-api\/wifi\/channel/, fn: function (u, m, o) {
        var b = bodyOf(o), ch = Number(b.channel);
        if (!ch) return { __status: 400, error: '无效的信道参数' };
        wifiState.mode = b.mode || (ch <= 14 ? '2.4G' : '5G');
        if (wifiState.mode === '5G') HOST.channel5g = ch; else HOST.channel24 = ch;
        return { status: 'success', channel: ch, message: '信道已切换至 ' + ch + '，热点正在重启' };
      }
    },
    { m: ['GET'], re: /\/air-api\/wifi\/radar/, fn: wifiRadar },
    { m: ['GET'], re: /\/air-api\/wifi-security/, fn: function () { return { current: 'wpa2', requested: '', state: 'done', error: '', available: true, enabled: wifiState.enabled }; } },
    { m: ['PUT'], re: /\/air-api\/wifi-security/, fn: function () { return { current: 'wpa2', requested: 'wpa2', state: 'done', error: '', available: true, enabled: wifiState.enabled }; } },

    { m: ['GET'], re: /\/air-api\/system\/sfp/, fn: function () { return { ok: true, enabled: sfpState, status: sfpState ? '1' : '0', name: '紫光展锐 SFP 硬件加速旁路' }; } },
    { m: ['POST', 'PUT'], re: /\/air-api\/system\/sfp/, fn: function (u, m, o) { sfpState = !!bodyOf(o).enabled; return { ok: true, enabled: sfpState, status: sfpState ? '1' : '0' }; } },

    { m: ['PUT'], re: /\/air-api\/credentials/, fn: function (u, m, o) { return { status: 'success', username: 'admin', message: '凭据已更新，请用新密码重新登录' }; } },
    { m: ['POST'], re: /\/air-logout/, fn: function () { return { ok: true }; } }
  ];
  var sfpState = false;

  /* ==========================================================================
     五、对外入口：window.AIRMOCK.resolve(method, url, options) -> {status, body} | null
     ========================================================================== */
  window.AIRMOCK = {
    host: HOST,
    T0: T0,
    resolve: function (method, url, options) {
      var m = String(method || 'GET').toUpperCase();
      var u = String(url || '');
      for (var i = 0; i < ROUTES.length; i++) {
        var r = ROUTES[i];
        if (r.m.indexOf(m) < 0) continue;
        var match = u.match(r.re);
        if (!match) continue;
        var body = r.fn(u, match, options || {});
        if (body && body.__status) return { status: body.__status, body: body };
        return { status: 200, body: body };
      }
      return null;
    }
  };
})();
