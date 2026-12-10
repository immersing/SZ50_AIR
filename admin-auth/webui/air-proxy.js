// Single-Page Dual-Engine Proxy Workbench for SZ50 AIR (Xray & sing-box)

(function() {
  if (window.__airProxyControllerInit) return;
  window.__airProxyControllerInit = true;

  const PROTO_DISPLAY_MAP = {
    anytls: 'AnyTLS',
    hysteria2: 'Hy2',
    vless: 'VLESS',
    vmess: 'VMess',
    trojan: 'Trojan',
    shadowsocks: 'SS'
  };
  const XRAY_SUPPORTED_PROTOS = new Set(['vless', 'vmess', 'trojan', 'shadowsocks']);

  function formatProtoLabel(proto) {
    const p = (proto || '').toLowerCase();
    return PROTO_DISPLAY_MAP[p] || (p ? p.toUpperCase() : '--');
  }

  function escapeHtml(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  async function parseResponseJSON(res) {
    const text = await res.text();
    try {
      return text ? JSON.parse(text) : {};
    } catch (_) {
      const cleanText = text.replace(/<[^>]+>/g, '').trim();
      throw new Error(cleanText ? cleanText.slice(0, 120) : `HTTP ${res.status}`);
    }
  }

  function showAlert(msg, forcedType) {
    let toast = document.getElementById('proxy-toast');
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'proxy-toast';
      toast.className = 'proxy-toast';
      toast.innerHTML = '<span id="proxy-toast-text"></span>';
      document.body.appendChild(toast);
    }
    if (toast.parentElement !== document.body) {
      document.body.appendChild(toast);
    }
    if (!msg) {
      toast.className = 'proxy-toast';
      return;
    }
    const toastText = document.getElementById('proxy-toast-text') || toast;
    toastText.textContent = msg;
    const isError = (forcedType === 'error') || /失败|错误|异常|超时|缺少|拒绝|请先|不能|无效|阻断|不支持/.test(msg);
    toast.style.backgroundColor = '';
    toast.style.transform = '';
    toast.className = 'proxy-toast show ' + (isError ? 'error' : 'success');
    if (toast.timeoutId) clearTimeout(toast.timeoutId);
    toast.timeoutId = setTimeout(function() {
      toast.classList.remove('show');
    }, 3200);
  }

  async function copyText(text, successMsg) {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
      } else {
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
      }
      showAlert(successMsg || '已复制');
    } catch (_) {
      showAlert('复制失败: ' + text, 'error');
    }
  }

  // DOM 引用
  const engineToggleEl = document.getElementById('engine-switch-toggle');
  const lblEngXray = document.getElementById('lbl-engine-xray');
  const lblEngSingbox = document.getElementById('lbl-engine-singbox');
  const coreBadgeEl = document.getElementById('proxy-core-badge');
  const cockpitSubEl = document.getElementById('cockpit-card-subtitle');

  const toggleEl = document.getElementById('proxy-toggle');
  const statusTextEl = document.getElementById('proxy-status-text');
  const metricNode = document.getElementById('metric-node');
  const metricProto = document.getElementById('metric-proto');
  const metricEndpointSub = document.getElementById('metric-endpoint-sub');
  const metricMode = document.getElementById('metric-mode');
  const metricModeSub = document.getElementById('metric-mode-sub');
  const metricServer = document.getElementById('metric-server');
  const metricPort = document.getElementById('metric-port');
  const metricLatency = document.getElementById('metric-latency');
  const metricLatencyStatus = document.getElementById('metric-latency-status');
  const metricMemory = document.getElementById('metric-memory');
  const metricMemoryFill = document.getElementById('metric-memory-fill');
  const metricMemorySub = document.getElementById('metric-memory-sub');

  const modeCardBypass = document.getElementById('mode-card-bypass');
  const modeCardGlobal = document.getElementById('mode-card-global');
  const radioBypass = document.getElementById('radio-mode-bypass');
  const radioGlobal = document.getElementById('radio-mode-global');
  const rowAutoFailover = document.getElementById('row-auto-failover');
  const autoFailoverEl = document.getElementById('proxy-auto-failover');
  const failoverBadgePill = document.getElementById('failover-badge-pill');
  const lanProxyEl = document.getElementById('proxy-lan-proxy');
  const lanBadgePill = document.getElementById('lan-badge-pill');
  const lanProxyCardInfo = document.getElementById('lan-proxy-card-info');
  const lanSocksVal = document.getElementById('lan-proxy-socks-val');
  const lanHttpVal = document.getElementById('lan-proxy-http-val');
  const btnCopyLanSocks = document.getElementById('btn-copy-lan-socks');
  const btnCopyLanHttp = document.getElementById('btn-copy-lan-http');

  const tabBtnLink = document.getElementById('tab-btn-link');
  const tabBtnSub = document.getElementById('tab-btn-sub');
  const paneLink = document.getElementById('import-pane-link');
  const paneSub = document.getElementById('import-pane-sub');

  const nodeInput = document.getElementById('node-link-input');
  const subUrlInput = document.getElementById('sub-url-input');
  const saveBtn = document.getElementById('btn-save-node');
  const clearBtn = document.getElementById('btn-clear-node');
  const fetchSubBtn = document.getElementById('btn-fetch-sub');
  const checkRealBtn = document.getElementById('btn-check-real');
  const testTcpBtn = document.getElementById('btn-test-tcp');
  const testRealBtn = document.getElementById('btn-test-latency');

  const nodeCountEl = document.getElementById('node-count');
  const nodesContainer = document.getElementById('nodes-container');
  const catTabSub = document.getElementById('cat-tab-sub');
  const catTabCustom = document.getElementById('cat-tab-custom');
  const catTabAll = document.getElementById('cat-tab-all');
  const subGroupBlock = document.getElementById('sub-group-block');
  const customGroupBlock = document.getElementById('custom-group-block');
  const subNodesContainer = document.getElementById('sub-nodes-container');
  const customNodesContainer = document.getElementById('custom-nodes-container');
  const subNodeCountEl = document.getElementById('sub-node-count');
  const customNodeCountEl = document.getElementById('custom-node-count');
  const protoFilterChipsEl = document.getElementById('proto-filter-chips');
  const nodeSearchInput = document.getElementById('node-search-input');
  const btnClearSearch = document.getElementById('btn-clear-node-search');
  const filterHealthyOnlyEl = document.getElementById('filter-healthy-only');

  const btnSubPingTCP = document.getElementById('btn-sub-ping-tcp');
  const btnSubPingAll = document.getElementById('btn-sub-ping-all');
  const btnSubUpdate = document.getElementById('btn-sub-update');
  const subFoldersContainer = document.getElementById('sub-folders-container');
  const subsCountEl = document.getElementById('subs-count');
  const subsSummaryMeta = document.getElementById('subs-summary-meta');

  const parsedDetails = document.getElementById('parsed-details');
  const dtProto = document.getElementById('dt-proto');
  const dtName = document.getElementById('dt-name');
  const dtHost = document.getElementById('dt-host');
  const dtPort = document.getElementById('dt-port');

  const bypassTextarea = document.getElementById('bypass-textarea');
  const saveBypassBtn = document.getElementById('btn-save-bypass');
  const clearBypassBtn = document.getElementById('btn-clear-bypass');
  const bypassCountEl = document.getElementById('bypass-count');
  const bypassTagsContainer = document.getElementById('bypass-tags-container');
  const bypassEnabledEl = document.getElementById('bypass-enabled');

  const ipv6RejectEl = document.getElementById('proxy-ipv6-reject');
  const quicBlockEl = document.getElementById('proxy-quic-block');
  const ipv6UDPBlockEl = document.getElementById('proxy-ipv6-udp-block');
  const udpRowIpv6UDP = document.getElementById('udp-row-ipv6-udp-block');
  const udpStrictEl = document.getElementById('proxy-udp-strict');
  const udpStrictRow = document.getElementById('udp-row-udp-strict');
  const dnsTunnelEl = document.getElementById('proxy-dns-tunnel');
  const udpPolicyStatusEl = document.getElementById('udp-policy-status');

  const chainToggleEl = document.getElementById('proxy-chain-toggle');
  const chainNodeSelect = document.getElementById('proxy-chain-node');
  const chainSaveBtn = document.getElementById('btn-save-chain');
  const chainStatusEl = document.getElementById('proxy-chain-status');
  const chainExitNameEl = document.getElementById('chain-exit-name');

  let currentCategory = localStorage.getItem('air-proxy-category') || 'sub';
  let currentSubURL = '';
  let currentSubscriptions = [];
  let foldedSubIds = new Set(JSON.parse(localStorage.getItem('air-proxy-folded-subs') || '[]'));
  let currentProtoFilter = 'all';
  let currentSearchQuery = '';
  let healthyOnlyFilter = false;

  let isUpdating = false;
  let currentEngine = 'xray';
  let currentNodes = [];
  let activeNodeId = '';
  let currentBypassList = [];
  let bypassInputDirty = false;
  let lastStatusSnapshot = null;
  let isDraggingSub = false;
  let draggedCard = null;

  function formatSubTime(updatedAt) {
    if (!updatedAt) return '未更新';
    try {
      const d = new Date(updatedAt);
      if (isNaN(d.getTime())) return '未更新';
      return `${d.getMonth() + 1}-${d.getDate()} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
    } catch (_) {
      return '已更新';
    }
  }

  function saveFoldedSubs() {
    try {
      localStorage.setItem('air-proxy-folded-subs', JSON.stringify(Array.from(foldedSubIds)));
    } catch (_) {}
  }

  const SUBS_ORDER_KEY = 'sz50_proxy_subs_order';
  function getSavedSubsOrder() {
    try {
      const raw = localStorage.getItem(SUBS_ORDER_KEY);
      if (raw) {
        const arr = JSON.parse(raw);
        if (Array.isArray(arr)) return arr;
      }
    } catch (_) {}
    return null;
  }
  function saveSubsOrderLocal(ids) {
    try {
      localStorage.setItem(SUBS_ORDER_KEY, JSON.stringify(ids));
    } catch (_) {}
  }

  async function loadStatus(quiet) {
    try {
      const res = await fetch('/air-api/proxy', { cache: 'no-store' });
      if (!res.ok) throw new Error('读取状态失败: ' + res.status);
      const data = await parseResponseJSON(res);
      lastStatusSnapshot = data;
      renderStatus(data);
    } catch (e) {
      if (!quiet) showAlert('接口连接异常: ' + e.message, 'error');
    }
  }

  window.__airProxyRefresh = function() {
    loadStatus(true);
  };

  function setTopoNode(nodeId, pillId, metaId, stateClass, pillText, pillTone, metaText) {
    const nodeEl = document.getElementById(nodeId);
    const pillEl = document.getElementById(pillId);
    const metaEl = metaId ? document.getElementById(metaId) : null;
    if (nodeEl) {
      nodeEl.classList.remove('is-active', 'is-warn', 'is-off');
      if (stateClass) nodeEl.classList.add(stateClass);
    }
    if (pillEl) {
      pillEl.textContent = pillText;
      pillEl.classList.remove('is-on', 'is-warn');
      if (pillTone === 'on') pillEl.classList.add('is-on');
      else if (pillTone === 'warn') pillEl.classList.add('is-warn');
    }
    if (metaEl && typeof metaText === 'string') {
      metaEl.textContent = metaText;
    }
  }

  function renderPipeline(data, activeNodeObj, memLimitMB) {
    const overallRunning = !!(data.enabled && data.running);
    const isSingBox = ((data.engine === 'singbox') ? 'singbox' : 'xray') === 'singbox';
    const overallBadge = document.getElementById('pipeline-overall-badge');
    const trackEl = document.getElementById('pipeline-track');

    if (overallBadge) {
      if (data.enabled) {
        overallBadge.textContent = data.running ? '运行中' : '异常中断';
        overallBadge.className = 'status-pill ' + (data.running ? 'status-on' : 'status-transition');
      } else {
        overallBadge.textContent = '已停用';
        overallBadge.className = 'status-pill status-off';
      }
    }
    if (trackEl) trackEl.classList.toggle('is-live', overallRunning);

    // 阶段 1：接入层
    if (overallRunning) {
      setTopoNode('topo-entry-power', 'topo-pill-power', 'topo-meta-power', 'is-active', 'ON', 'on', '透明代理已启用，全局流量接管中');
      setTopoNode('topo-entry-tproxy', 'topo-pill-tproxy', 'topo-meta-tproxy', 'is-active', 'ACTIVE', 'on', '-i tether → :12345 (MSS 1360)');
    } else if (data.enabled) {
      setTopoNode('topo-entry-power', 'topo-pill-power', 'topo-meta-power', 'is-warn', 'FAULT', 'warn', '总控已开但核心进程未运行');
      setTopoNode('topo-entry-tproxy', 'topo-pill-tproxy', 'topo-meta-tproxy', 'is-warn', 'INACTIVE', 'warn', '核心未就绪，劫持已回退直连');
    } else {
      setTopoNode('topo-entry-power', 'topo-pill-power', 'topo-meta-power', 'is-off', 'OFF', '', '已停用，流量直连蜂窝网卡');
      setTopoNode('topo-entry-tproxy', 'topo-pill-tproxy', 'topo-meta-tproxy', 'is-off', 'OFF', '', 'PREROUTING :12345 未挂载');
    }

    if (data.lan_proxy && overallRunning) {
      setTopoNode('topo-entry-lan', 'topo-pill-lan', 'topo-meta-lan', 'is-active', '0.0.0.0', 'on', '0.0.0.0:10808 (SOCKS5 / HTTP)');
    } else if (data.lan_proxy) {
      setTopoNode('topo-entry-lan', 'topo-pill-lan', 'topo-meta-lan', 'is-warn', 'READY', 'warn', '0.0.0.0:10808 (等待总控启动)');
    } else {
      setTopoNode('topo-entry-lan', 'topo-pill-lan', 'topo-meta-lan', 'is-off', '127.0.0.1', '', '127.0.0.1:10808 (仅本机监听)');
    }

    // 阶段 2A：DNS 解析路径
    const dnsTunnel = data.dns_tunnel !== false;
    setTopoNode('topo-sw-dnstunnel', 'topo-pill-dnstunnel', null, dnsTunnel ? (overallRunning ? 'is-active' : 'is-warn') : 'is-off', dnsTunnel ? 'ON' : 'OFF', dnsTunnel ? (overallRunning ? 'on' : 'warn') : '');
    const dnsCnEl = document.getElementById('topo-dns-cn');
    const dnsOvEl = document.getElementById('topo-dns-overseas');
    if (dnsCnEl) dnsCnEl.textContent = '223.5.5.5 (UDP 53 直连)';
    if (dnsOvEl) {
      dnsOvEl.textContent = dnsTunnel
        ? '8.8.8.8 (TCP via 代理隧道)'
        : '223.5.5.5 (本地解析 · 境外易受污染)';
    }

    // 阶段 2B：L3 / L4 协议栈
    setTopoNode('topo-ip-v4', 'topo-pill-v4', 'topo-meta-v4', overallRunning ? 'is-active' : 'is-off', overallRunning ? 'REDIRECT' : 'DIRECT', overallRunning ? 'on' : '', overallRunning ? 'REDIRECT :12345 → 路由裁决' : '直连蜂窝路由');

    const ipv6Reject = data.ipv6_reject !== false;
    const ipv6UdpBlock = data.ipv6_udp_block !== false;
    setTopoNode(
      'topo-sw-v6reject', 'topo-pill-v6reject', 'topo-meta-v6reject',
      ipv6Reject ? (overallRunning ? 'is-active' : 'is-warn') : 'is-off',
      ipv6Reject ? 'REJECT' : 'ACCEPT',
      ipv6Reject ? (overallRunning ? 'on' : 'warn') : '',
      ipv6Reject ? 'FORWARD REJECT → 回退 IPv4' : 'FORWARD ACCEPT (IPv6 直通)'
    );
    const v6UdpEff = ipv6Reject && ipv6UdpBlock;
    setTopoNode(
      'topo-sw-v6udp', 'topo-pill-v6udp', 'topo-meta-v6udp',
      v6UdpEff ? (overallRunning ? 'is-active' : 'is-warn') : 'is-off',
      v6UdpEff ? 'REJECT' : (ipv6UdpBlock ? 'INACTIVE' : 'ACCEPT'),
      v6UdpEff ? (overallRunning ? 'on' : 'warn') : '',
      v6UdpEff ? 'icmp6-port-unreach' : (ipv6UdpBlock ? '依赖 IPv6 拒止开关' : 'IPv6 UDP 放行')
    );

    setTopoNode('topo-proto-tcp', 'topo-pill-tcp', 'topo-meta-tcp', overallRunning ? 'is-active' : 'is-off', overallRunning ? 'TPROXY' : 'DIRECT', overallRunning ? 'on' : '', overallRunning ? 'TPROXY → 核心转发' : 'TCP 直连');

    const quicBlock = !!data.quic_block;
    const udpStrict = !!data.udp_strict;
    setTopoNode(
      'topo-sw-quic', 'topo-pill-quic', 'topo-meta-quic',
      quicBlock ? (overallRunning ? 'is-active' : 'is-warn') : 'is-off',
      quicBlock ? 'REJECT' : 'ACCEPT',
      quicBlock ? (overallRunning ? 'on' : 'warn') : '',
      quicBlock ? 'UDP 443 REJECT → 回退 TCP' : 'UDP 443 FORWARD ACCEPT'
    );
    const udpStrictEff = quicBlock && udpStrict;
    setTopoNode(
      'topo-sw-udpstrict', 'topo-pill-udpstrict', 'topo-meta-udpstrict',
      udpStrictEff ? 'is-warn' : 'is-off',
      udpStrictEff ? 'REJECT' : (udpStrict ? 'INACTIVE' : 'ACCEPT'),
      udpStrictEff ? 'warn' : '',
      udpStrictEff ? '全量 UDP 拦截 → 回退 TCP' : (udpStrict ? '依赖 QUIC 收口开关' : '常规 UDP 放行')
    );

    // 阶段 3：路由裁决
    const bypassOn = data.bypass_enabled !== false;
    const bList = data.bypass_list || [];
    if (bypassOn && bList.length > 0) {
      const preview = bList.slice(0, 2).join(', ') + (bList.length > 2 ? ` +${bList.length - 2}` : '');
      setTopoNode('topo-bypass-custom', 'topo-pill-bypass', 'topo-meta-bypass', overallRunning ? 'is-active' : 'is-warn', `ON · ${bList.length}`, overallRunning ? 'on' : 'warn', `${preview} → DIRECT`);
    } else if (bypassOn) {
      setTopoNode('topo-bypass-custom', 'topo-pill-bypass', 'topo-meta-bypass', 'is-off', 'ON · 0', '', '0 条规则');
    } else {
      setTopoNode('topo-bypass-custom', 'topo-pill-bypass', 'topo-meta-bypass', 'is-off', 'OFF', '', `已停用 (${bList.length} 条保留)`);
    }

    const isBypassCn = (data.routing_mode || 'bypass_cn') === 'bypass_cn';
    setTopoNode(
      'topo-route-mode', 'topo-pill-routemode', 'topo-meta-routemode',
      overallRunning ? 'is-active' : 'is-warn',
      isBypassCn ? '智能分流' : '全局代理',
      overallRunning ? 'on' : 'warn',
      isBypassCn ? 'GeoIP/GeoSite:CN → direct' : '0.0.0.0/0 → proxy'
    );

    // 阶段 4：内核与出站
    const rssStr = data.memory_rss_kb > 0 ? `RSS ${(data.memory_rss_kb / 1024).toFixed(1)}/${memLimitMB} MB` : `Limit ${memLimitMB} MB`;
    setTopoNode(
      'topo-core-active', 'topo-pill-core', 'topo-meta-core',
      overallRunning ? 'is-active' : (data.enabled ? 'is-warn' : 'is-off'),
      isSingBox ? 'sing-box 1.13.21' : 'Xray-core',
      overallRunning ? 'on' : (data.enabled ? 'warn' : ''),
      isSingBox ? `${rssStr} · TCP 223.5.5.5` : `${rssStr} · 多IP防漂移`
    );

    if (data.chain_enabled && data.chain_node_name) {
      setTopoNode('topo-sched-path', 'topo-pill-sched', 'topo-meta-sched', overallRunning ? 'is-active' : 'is-warn', '链式中转', overallRunning ? 'on' : 'warn', `local → ${data.chain_node_name} → ${data.node_name || '--'}`);
    } else if (isSingBox && data.auto_failover) {
      setTopoNode('topo-sched-path', 'topo-pill-sched', 'topo-meta-sched', overallRunning ? 'is-active' : 'is-warn', 'URLTest', overallRunning ? 'on' : 'warn', '自动延迟探测容灾切换');
    } else {
      setTopoNode('topo-sched-path', 'topo-pill-sched', 'topo-meta-sched', overallRunning ? 'is-active' : 'is-off', '单跳直出', overallRunning ? 'on' : '', 'local → outbound');
    }

    const okCount = currentNodes.filter(n => n.latency_ms > 0 && n.delay_type !== 'fail').length;
    const delayType = activeNodeObj ? activeNodeObj.delay_type : '';
    const tcpMs = activeNodeObj ? (activeNodeObj.tcp_ms || 0) : 0;
    let delayDesc = '未测';
    if (delayType === 'http' && data.latency_ms > 0) delayDesc = `HTTP ${data.latency_ms}ms`;
    else if (delayType === 'fail' && tcpMs > 0) delayDesc = `穿透失败(TCP ${tcpMs}ms)`;
    else if (data.latency_ms > 0) delayDesc = `TCP ${data.latency_ms}ms`;
    else if (data.latency_ms === -1) delayDesc = 'TIMEOUT';

    const hasNode = !!data.node_name;
    setTopoNode(
      'topo-out-endpoint', 'topo-pill-outproto', 'topo-meta-outbound',
      hasNode && overallRunning ? 'is-active' : (hasNode ? 'is-off' : 'is-warn'),
      hasNode ? formatProtoLabel(data.protocol) : 'NONE',
      hasNode && overallRunning ? 'on' : (hasNode ? '' : 'warn'),
      hasNode ? `${data.node_name} (${data.server || '--'}:${data.port || ''}) · ${delayDesc} · ${okCount}/${currentNodes.length}` : `未选节点 · 可用 ${okCount}/${currentNodes.length}`
    );
  }

  function renderStatus(data) {
    currentEngine = (data.engine === 'singbox') ? 'singbox' : 'xray';
    const isSingBox = (currentEngine === 'singbox');
    const memLimitMB = data.memory_limit_mb || (isSingBox ? 70 : 60);

    isUpdating = true;
    if (toggleEl) toggleEl.checked = !!data.enabled;
    if (engineToggleEl) engineToggleEl.checked = isSingBox;
    isUpdating = false;

    if (lblEngXray) lblEngXray.classList.toggle('is-active', !isSingBox);
    if (lblEngSingbox) lblEngSingbox.classList.toggle('is-active', isSingBox);
    const btnEngXray = document.getElementById('btn-eng-xray');
    const btnEngSingbox = document.getElementById('btn-eng-singbox');
    const engLive = !!(data.enabled && data.running);
    if (btnEngXray) {
      btnEngXray.classList.toggle('is-active', !isSingBox);
      btnEngXray.classList.toggle('is-running', !isSingBox && engLive);
    }
    if (btnEngSingbox) {
      btnEngSingbox.classList.toggle('is-active', isSingBox);
      btnEngSingbox.classList.toggle('is-running', isSingBox && engLive);
    }

    if (coreBadgeEl) {
      coreBadgeEl.textContent = isSingBox ? 'sing-box 1.13.21' : 'Xray-core';
      coreBadgeEl.classList.toggle('is-online', !!(data.enabled && data.running));
    }
    if (cockpitSubEl) {
      cockpitSubEl.textContent = '控制全机流量转发状态';
    }

    if (statusTextEl) {
      if (data.enabled) {
        statusTextEl.textContent = data.running ? '运行中' : '异常中断';
        statusTextEl.className = 'status-pill ' + (data.running ? 'status-on' : 'status-transition');
      } else {
        statusTextEl.textContent = '已停用';
        statusTextEl.className = 'status-pill status-off';
      }
    }

    const mode = data.routing_mode || 'bypass_cn';
    if (mode === 'bypass_cn') {
      if (radioBypass) radioBypass.checked = true;
      if (modeCardBypass) modeCardBypass.classList.add('active');
      if (modeCardGlobal) modeCardGlobal.classList.remove('active');
      if (metricMode) metricMode.textContent = '智能分流';
      if (metricModeSub) metricModeSub.textContent = '绕过大陆 IP 与域名';
    } else {
      if (radioGlobal) radioGlobal.checked = true;
      if (modeCardGlobal) modeCardGlobal.classList.add('active');
      if (modeCardBypass) modeCardBypass.classList.remove('active');
      if (metricMode) metricMode.textContent = '全局代理';
      if (metricModeSub) metricModeSub.textContent = '全部外网流量代理';
    }

    const ipv6Reject = data.ipv6_reject !== false;
    if (ipv6RejectEl) ipv6RejectEl.checked = ipv6Reject;
    if (quicBlockEl) quicBlockEl.checked = !!data.quic_block;
    if (ipv6UDPBlockEl) ipv6UDPBlockEl.checked = data.ipv6_udp_block !== false;
    if (bypassEnabledEl) bypassEnabledEl.checked = data.bypass_enabled !== false;
    if (udpStrictEl) udpStrictEl.checked = !!data.udp_strict;
    if (dnsTunnelEl) dnsTunnelEl.checked = data.dns_tunnel !== false;

    if (udpRowIpv6UDP) udpRowIpv6UDP.classList.toggle('is-disabled', !ipv6Reject);
    if (udpStrictRow) udpStrictRow.classList.toggle('is-disabled', !data.quic_block);

    if (udpPolicyStatusEl) {
      const policyActive = !!data.enabled && !!data.running;
      udpPolicyStatusEl.textContent = policyActive ? '已生效' : '未激活';
      udpPolicyStatusEl.className = 'status-pill ' + (policyActive ? 'status-on' : 'status-off');
    }

    if (rowAutoFailover) rowAutoFailover.classList.toggle('is-disabled', !isSingBox);
    if (autoFailoverEl) {
      autoFailoverEl.disabled = !isSingBox;
      autoFailoverEl.checked = !!data.auto_failover;
    }
    if (failoverBadgePill) {
      if (!isSingBox) {
        failoverBadgePill.textContent = '仅 sing-box';
        failoverBadgePill.className = 'mini-status-tag';
      } else if (data.auto_failover && data.chain_enabled) {
        failoverBadgePill.textContent = '链式互斥';
        failoverBadgePill.className = 'mini-status-tag';
      } else if (data.auto_failover) {
        failoverBadgePill.textContent = '已启用';
        failoverBadgePill.className = 'mini-status-tag is-on';
      } else {
        failoverBadgePill.textContent = '关闭';
        failoverBadgePill.className = 'mini-status-tag';
      }
    }

    if (lanProxyEl) lanProxyEl.checked = !!data.lan_proxy;
    if (lanBadgePill) {
      lanBadgePill.textContent = data.lan_proxy ? '已开放 :10808' : '仅本机';
      lanBadgePill.className = 'mini-status-tag' + (data.lan_proxy ? ' is-on' : '');
    }
    if (lanProxyCardInfo) {
      lanProxyCardInfo.hidden = !data.lan_proxy;
      if (data.lan_proxy) {
        const lanHost = (window.location && window.location.hostname && window.location.hostname !== 'localhost')
          ? window.location.hostname : '192.168.0.1';
        if (lanSocksVal) lanSocksVal.textContent = `${lanHost}:10808`;
        if (lanHttpVal) lanHttpVal.textContent = `http://${lanHost}:10808`;
      }
    }

    currentSubscriptions = data.subscriptions || [];
    currentNodes = data.nodes || [];
    activeNodeId = data.active_node_id || '';
    currentSubURL = data.sub_url || '';

    const activeNodeObj = currentNodes.find(n => n.id === activeNodeId) || null;
    if (metricNode) metricNode.textContent = data.node_name || '未配置';
    if (metricProto) {
      const pLower = (data.protocol || '').toLowerCase();
      metricProto.textContent = formatProtoLabel(pLower);
      metricProto.className = 'proto-badge metric-proto-pill' + (pLower ? (' badge-' + pLower) : '');
    }
    if (metricEndpointSub) {
      metricEndpointSub.textContent = data.server ? `${data.server}:${data.port || ''}` : '--';
    }
    if (metricServer) metricServer.textContent = data.server || '--';
    if (metricPort) metricPort.textContent = data.port ? `端口 ${data.port}` : '--';

    if (data.memory_rss_kb > 0) {
      const mb = data.memory_rss_kb / 1024;
      if (metricMemory) metricMemory.textContent = mb.toFixed(1) + ' MB';
      const pct = Math.min(100, Math.round((mb / memLimitMB) * 100));
      if (metricMemoryFill) {
        metricMemoryFill.style.width = pct + '%';
        metricMemoryFill.className = 'mem-progress-fill' + (pct >= 78 ? ' mem-high' : pct >= 50 ? ' mem-mid' : '');
      }
      if (metricMemorySub) metricMemorySub.textContent = `${pct}% / ${memLimitMB} MB`;
    } else {
      if (metricMemory) metricMemory.textContent = data.running ? '< 30 MB' : '--';
      if (metricMemoryFill) {
        metricMemoryFill.style.width = data.running ? '22%' : '0%';
        metricMemoryFill.className = 'mem-progress-fill';
      }
      if (metricMemorySub) metricMemorySub.textContent = data.running ? '运行中' : `0 / ${memLimitMB} MB`;
    }

    if (metricLatency && metricLatencyStatus) {
      const delayType = activeNodeObj ? activeNodeObj.delay_type : '';
      const tcpMs = activeNodeObj ? (activeNodeObj.tcp_ms || 0) : 0;
      if (delayType === 'http' && data.latency_ms > 0) {
        metricLatency.textContent = data.latency_ms + ' ms';
        metricLatencyStatus.textContent = 'HTTP 204 穿透';
      } else if (delayType === 'fail' && tcpMs > 0) {
        metricLatency.textContent = '穿透失败';
        metricLatencyStatus.textContent = `TCP ${tcpMs}ms · 不可用`;
      } else if (data.latency_ms > 0) {
        metricLatency.textContent = data.latency_ms + ' ms';
        metricLatencyStatus.textContent = delayType === 'tcp' ? 'TCP 握手' : '连接正常';
      } else if (data.latency_ms === -1) {
        metricLatency.textContent = '超时';
        metricLatencyStatus.textContent = '节点不可达';
      } else {
        metricLatency.textContent = '--';
        metricLatencyStatus.textContent = '未测试';
      }
    }

    if (data.last_error) {
      showAlert('异常: ' + data.last_error, 'error');
    }

    renderProtoFilterBar(currentNodes);
    renderNodeList(currentNodes, activeNodeId, currentSubURL, data.sub_updated_at, currentSubscriptions);

    if (data.node_link) {
      if (nodeInput && !nodeInput.value && currentNodes.length <= 1) {
        nodeInput.value = data.node_link;
      }
      if (parsedDetails) parsedDetails.hidden = false;
      if (dtProto) dtProto.textContent = formatProtoLabel(data.protocol);
      if (dtName) dtName.textContent = data.node_name || '';
      if (dtHost) dtHost.textContent = data.server || '';
      if (dtPort) dtPort.textContent = data.port || '';
    } else if (parsedDetails) {
      parsedDetails.hidden = true;
    }

    currentBypassList = data.bypass_list || [];
    renderBypassTags(currentBypassList);
    if (bypassTextarea && !bypassInputDirty && document.activeElement !== bypassTextarea) {
      bypassTextarea.value = currentBypassList.join('\n');
    }

    renderChainState(data);
    const nodesFoldBadge = document.getElementById('nodes-fold-badge');
    if (nodesFoldBadge) {
      nodesFoldBadge.textContent = `${currentNodes.length} 节点`;
      nodesFoldBadge.className = 'status-pill ' + (currentNodes.length > 0 ? 'status-on' : 'status-off');
    }
    renderPipeline(data, activeNodeObj, memLimitMB);
  }

  function renderChainState(data) {
    if (chainExitNameEl) chainExitNameEl.textContent = data.node_name || '未选择';
    if (chainToggleEl) chainToggleEl.checked = !!data.chain_enabled;
    if (chainStatusEl) {
      if (data.chain_enabled && data.chain_node_name) {
        chainStatusEl.textContent = '已启用 · ' + data.chain_node_name;
        chainStatusEl.className = 'status-pill status-on';
      } else if (data.chain_enabled) {
        chainStatusEl.textContent = '已启用';
        chainStatusEl.className = 'status-pill status-on';
      } else {
        chainStatusEl.textContent = '未启用';
        chainStatusEl.className = 'status-pill status-off';
      }
    }
    if (chainNodeSelect && document.activeElement !== chainNodeSelect) {
      const nodes = (data.nodes || []).filter(n => n.id !== data.active_node_id && (currentEngine !== 'xray' || XRAY_SUPPORTED_PROTOS.has((n.protocol || '').toLowerCase())));
      const prevVal = data.chain_node_id || chainNodeSelect.value;
      chainNodeSelect.innerHTML = '';
      if (nodes.length === 0) {
        const opt = document.createElement('option');
        opt.value = '';
        opt.textContent = '暂无可用前置节点';
        chainNodeSelect.appendChild(opt);
      } else {
        const placeholder = document.createElement('option');
        placeholder.value = '';
        placeholder.textContent = '选择前置节点…';
        chainNodeSelect.appendChild(placeholder);
        nodes.forEach(n => {
          const opt = document.createElement('option');
          opt.value = n.id;
          opt.textContent = `[${formatProtoLabel(n.protocol)}] ${n.name || n.server}`;
          chainNodeSelect.appendChild(opt);
        });
        if (prevVal && nodes.some(n => n.id === prevVal)) chainNodeSelect.value = prevVal;
      }
    }
  }

  function renderProtoFilterBar(nodes) {
    if (!protoFilterChipsEl) return;
    const counts = { all: (nodes || []).length };
    (nodes || []).forEach(n => {
      const p = (n.protocol || '').toLowerCase();
      if (p) counts[p] = (counts[p] || 0) + 1;
    });
    if (currentProtoFilter !== 'all' && !counts[currentProtoFilter]) currentProtoFilter = 'all';

    const order = ['anytls', 'hysteria2', 'vless', 'vmess', 'trojan', 'shadowsocks'];
    const items = [{ key: 'all', label: `全部 (${counts.all})` }];
    order.forEach(k => {
      if (counts[k]) items.push({ key: k, label: `${formatProtoLabel(k)} (${counts[k]})` });
    });
    Object.keys(counts).forEach(k => {
      if (k !== 'all' && !order.includes(k) && counts[k] > 0) {
        items.push({ key: k, label: `${formatProtoLabel(k)} (${counts[k]})` });
      }
    });

    const protoFilterSig = currentProtoFilter + '|' + items.map(it => it.key + ':' + it.label).join(',');
    if (protoFilterChipsEl.dataset.sig === protoFilterSig) return;
    protoFilterChipsEl.dataset.sig = protoFilterSig;

    const frag = document.createDocumentFragment();
    items.forEach(it => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'proto-chip' + (currentProtoFilter === it.key ? ' is-active' : '');
      btn.textContent = it.label;
      btn.addEventListener('click', () => {
        currentProtoFilter = it.key;
        renderProtoFilterBar(currentNodes);
        renderNodeList(currentNodes, activeNodeId, currentSubURL, lastStatusSnapshot ? lastStatusSnapshot.sub_updated_at : '', currentSubscriptions);
      });
      frag.appendChild(btn);
    });
    if (typeof protoFilterChipsEl.replaceChildren === 'function') {
      protoFilterChipsEl.replaceChildren(frag);
    } else {
      protoFilterChipsEl.innerHTML = '';
      protoFilterChipsEl.appendChild(frag);
    }
  }

  function nodeMatchesFilters(node) {
    const proto = (node.protocol || '').toLowerCase();
    if (currentProtoFilter !== 'all' && proto !== currentProtoFilter) return false;
    if (healthyOnlyFilter) {
      if (currentEngine === 'xray' && !XRAY_SUPPORTED_PROTOS.has(proto)) return false;
      const lat = node.latency_ms !== undefined ? node.latency_ms : 0;
      if (!(lat > 0)) return false;
    }
    if (currentSearchQuery) {
      const qStr = currentSearchQuery.toLowerCase();
      const hay = `${node.name || ''} ${node.server || ''} ${proto}`.toLowerCase();
      if (!hay.includes(qStr)) return false;
    }
    return true;
  }

  function hasActiveFilter() {
    return currentProtoFilter !== 'all' || !!currentSearchQuery || healthyOnlyFilter;
  }

  function buildNodeLatencyHTML(node) {
    const proto = (node.protocol || node.Protocol || '').toLowerCase();
    if (currentEngine === 'xray' && !XRAY_SUPPORTED_PROTOS.has(proto)) {
      return '<span class="latency-tag latency-unsupported" title="需切换至 sing-box 内核">仅 sing-box</span>';
    }
    const lat = node.latency_ms !== undefined ? node.latency_ms : (node.LatencyMS !== undefined ? node.LatencyMS : 0);
    const tcpMS = node.tcp_ms !== undefined ? node.tcp_ms : (node.TCPMS !== undefined ? node.TCPMS : 0);
    const delayType = node.delay_type || node.DelayType || '';

    if (delayType === 'unsupported') return '<span class="latency-tag latency-unsupported">需 sing-box</span>';
    if (delayType === 'http' && lat > 0) {
      const cls = lat < 250 ? 'latency-good' : lat < 600 ? 'latency-fair' : 'latency-bad';
      return `<span class="latency-tag ${cls}">穿透 ${lat} ms</span>`;
    }
    if (delayType === 'fail' && tcpMS > 0) {
      return `<span class="latency-tag latency-tcp-warn" title="TCP 可通但真实 HTTP 204 穿透失败">TCP ${tcpMS}ms · 失败</span>`;
    }
    if (lat > 0) {
      if (delayType === 'tcp') {
        return `<span class="latency-tag latency-tcp-only">TCP ${lat} ms</span>`;
      }
      const cls = lat < 250 ? 'latency-good' : lat < 600 ? 'latency-fair' : 'latency-bad';
      return `<span class="latency-tag ${cls}">${lat} ms</span>`;
    }
    if (lat === -1) return '<span class="latency-tag latency-bad">超时</span>';
    return '<span class="latency-tag">未测</span>';
  }

  function createNodeItem(node, activeId, showTag) {
    const nodeId = node.id || node.ID || '';
    const nodeName = node.name || node.Name || '未命名';
    const nodeProto = (node.protocol || node.Protocol || 'vless').toLowerCase();
    const nodeServer = node.server || node.Server || '';
    const nodePort = node.port || node.Port || 0;
    const isSub = (node.source === 'subscription');
    const unsupportedOnXray = (currentEngine === 'xray' && !XRAY_SUPPORTED_PROTOS.has(nodeProto));

    const item = document.createElement('div');
    const isActive = nodeId && nodeId === activeId;
    item.className = 'node-item' + (isActive ? ' is-active' : '') + (unsupportedOnXray ? ' is-engine-unsupported' : '');
    item.dataset.id = nodeId;

    const protoClass = 'badge-' + nodeProto;
    const latencyHtml = buildNodeLatencyHTML(node);
    const tagHtml = showTag ? (isSub ? '<span class="node-source-tag tag-sub">订阅</span>' : '<span class="node-source-tag tag-custom">自定义</span>') : '';

    item.innerHTML = `
      <div class="node-left">
        <div class="active-radio" title="${unsupportedOnXray ? 'Xray 不支持此协议' : (isActive ? '当前使用中' : '选择节点')}" data-id="${escapeHtml(nodeId)}"></div>
        <span class="proto-badge ${escapeHtml(protoClass)}">${escapeHtml(formatProtoLabel(nodeProto))}</span>
        <div class="node-info-text">
          <span class="node-name-text" title="点击重命名">${escapeHtml(nodeName)}${tagHtml}</span>
          <span class="node-endpoint-text">${escapeHtml(nodeServer)}:${nodePort}</span>
        </div>
      </div>
      <div class="node-right">
        ${latencyHtml}
        ${isActive ? '<span class="in-use-tag">使用中</span>' : `<button type="button" class="node-btn btn-select" ${unsupportedOnXray ? 'disabled' : ''} data-id="${escapeHtml(nodeId)}">使用</button>`}
        <button type="button" class="node-btn btn-tcp" data-id="${escapeHtml(nodeId)}" title="TCP 握手测速">TCP</button>
        <button type="button" class="node-btn btn-real" data-id="${escapeHtml(nodeId)}" title="真实 HTTP 204 穿透测速">穿透</button>
        <button type="button" class="node-btn btn-rename" data-id="${escapeHtml(nodeId)}" data-name="${escapeHtml(nodeName)}" title="重命名"><svg class="ui-ico"><use href="#i-edit"/></svg></button>
        <button type="button" class="node-btn node-del-btn btn-del" data-id="${escapeHtml(nodeId)}" title="删除"><svg class="ui-ico"><use href="#i-trash"/></svg></button>
      </div>
    `;

    item.querySelector('.active-radio')?.addEventListener('click', (e) => {
      e.stopPropagation();
      if (unsupportedOnXray) {
        showAlert('当前内核为 Xray，不支持该协议，请先将上方滑块切换至 sing-box', 'error');
        return;
      }
      if (!isActive && nodeId) selectNode(nodeId);
    });
    item.querySelector('.node-name-text')?.addEventListener('click', (e) => {
      e.stopPropagation();
      renameNode(nodeId, nodeName);
    });
    item.querySelector('.btn-select')?.addEventListener('click', (e) => {
      e.stopPropagation();
      selectNode(nodeId);
    });
    item.querySelector('.btn-tcp')?.addEventListener('click', (e) => {
      e.stopPropagation();
      pingNode(nodeId, 'tcp');
    });
    item.querySelector('.btn-real')?.addEventListener('click', (e) => {
      e.stopPropagation();
      pingNode(nodeId, 'real');
    });
    item.querySelector('.btn-rename')?.addEventListener('click', (e) => {
      e.stopPropagation();
      renameNode(nodeId, nodeName);
    });
    item.querySelector('.btn-del')?.addEventListener('click', (e) => {
      e.stopPropagation();
      deleteNode(nodeId);
    });

    return item;
  }

  function buildSubProtoPills(sub, subNodes) {
    const pMap = sub.protocols && Object.keys(sub.protocols).length > 0 ? sub.protocols : {};
    if (Object.keys(pMap).length === 0 && subNodes && subNodes.length > 0) {
      subNodes.forEach(n => {
        const p = (n.protocol || '').toLowerCase();
        if (p) pMap[p] = (pMap[p] || 0) + 1;
      });
    }
    const order = ['anytls', 'hysteria2', 'vless', 'vmess', 'trojan', 'shadowsocks'];
    const entries = [];
    order.forEach(k => {
      if (pMap[k]) entries.push(`<span class="sub-proto-pill">${escapeHtml(formatProtoLabel(k))} ×${pMap[k]}</span>`);
    });
    if (entries.length === 0) return '';
    return `<div class="sub-proto-pills">${entries.slice(0, 4).join('')}</div>`;
  }

  async function commitSubscriptionsOrderFromDOM() {
    const targetSubContainer = subFoldersContainer || subNodesContainer;
    if (!targetSubContainer) return;
    const cards = Array.from(targetSubContainer.querySelectorAll('.sub-folder-card'));
    const newOrderIds = cards.map(c => c.dataset.subId).filter(Boolean);
    const subMap = new Map();
    currentSubscriptions.forEach(s => subMap.set(s.id, s));
    const newSubs = [];
    newOrderIds.forEach(id => {
      if (subMap.has(id)) {
        newSubs.push(subMap.get(id));
        subMap.delete(id);
      }
    });
    subMap.forEach(s => newSubs.push(s));
    currentSubscriptions = newSubs;
    saveSubsOrderLocal(newOrderIds);

    try {
      const res = await fetch('/air-api/proxy/sub/reorder', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sub_ids: newOrderIds })
      });
      const data = await parseResponseJSON(res);
      if (data && data.ok) showAlert('已保存订阅顺序');
    } catch (_) {}
  }

  function renderSubFolderCard(sub, subNodes, allSubNodesCount, activeId, forceExpand) {
    const card = document.createElement('div');
    card.className = 'sub-folder-card';
    card.dataset.subId = sub.id;

    const hasActiveNode = subNodes.some(n => n.id === activeId);
    if (hasActiveNode) card.classList.add('has-active');

    const isFolded = !forceExpand && foldedSubIds.has(sub.id);
    if (isFolded) card.classList.add('is-folded');

    let domain = '';
    try {
      domain = (new URL(sub.url)).hostname;
    } catch (_) {
      domain = sub.url ? (sub.url.slice(0, 32) + '…') : '订阅';
    }

    const timeStr = formatSubTime(sub.updated_at);
    const protoPillsHtml = buildSubProtoPills(sub, subNodes);
    const countLabel = forceExpand && subNodes.length !== allSubNodesCount
      ? `${subNodes.length}/${allSubNodesCount}`
      : `${subNodes.length} 个`;

    const header = document.createElement('div');
    header.className = 'sub-folder-header';
    header.innerHTML = `
      <div class="sub-folder-left">
        <span class="sub-drag-handle" title="拖拽排序">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor"><circle cx="8" cy="6" r="1.5"/><circle cx="16" cy="6" r="1.5"/><circle cx="8" cy="12" r="1.5"/><circle cx="16" cy="12" r="1.5"/><circle cx="8" cy="18" r="1.5"/><circle cx="16" cy="18" r="1.5"/></svg>
        </span>
        <span class="sub-folder-toggle-icon">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"></polyline></svg>
        </span>
        <div class="sub-folder-info">
          <div class="sub-folder-title-row">
            <span class="sub-folder-title" title="点击重命名">${escapeHtml(sub.name || '未命名订阅')}</span>
            <button type="button" class="btn-sub-inline-action btn-sub-rename" title="重命名">
              <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path></svg>
            </button>
            ${hasActiveNode ? '<span class="sub-active-badge">使用中</span>' : ''}
            ${protoPillsHtml}
          </div>
          <div class="sub-folder-domain" title="${escapeHtml(sub.url || '')}">${escapeHtml(domain)}</div>
        </div>
      </div>
      <div class="sub-folder-right">
        <div class="sub-folder-meta">
          <span class="sub-folder-badge">${countLabel}</span>
          <span class="sub-folder-time">${escapeHtml(timeStr)}</span>
        </div>
        <div class="sub-folder-actions">
          <button type="button" class="btn-sub-inline-action btn-sub-ping-tcp" title="TCP 握手测速">TCP</button>
          <button type="button" class="btn-sub-inline-action btn-sub-ping" title="真实 HTTP 204 穿透测速">穿透</button>
          <button type="button" class="btn-sub-inline-action btn-sub-refresh" title="更新订阅">更新</button>
          <button type="button" class="btn-sub-inline-action btn-sub-del" title="删除订阅">删除</button>
        </div>
      </div>
    `;

    header.addEventListener('click', (e) => {
      if (e.target.closest('button, .btn-sub-inline-action, .sub-drag-handle')) return;
      card.classList.toggle('is-folded');
      if (card.classList.contains('is-folded')) foldedSubIds.add(sub.id);
      else foldedSubIds.delete(sub.id);
      saveFoldedSubs();
    });

    card.addEventListener('dragstart', (e) => {
      if (!e.target.closest('.sub-drag-handle')) {
        e.preventDefault();
        return false;
      }
    });

    const dragHandle = header.querySelector('.sub-drag-handle');
    if (dragHandle) {
      dragHandle.setAttribute('draggable', 'true');
      dragHandle.addEventListener('dragstart', (e) => {
        isDraggingSub = true;
        draggedCard = card;
        card.classList.add('is-dragging');
        if (e.dataTransfer) {
          e.dataTransfer.effectAllowed = 'move';
          e.dataTransfer.setData('text/plain', sub.id);
        }
        e.stopPropagation();
      });
      dragHandle.addEventListener('dragend', (e) => {
        isDraggingSub = false;
        draggedCard = null;
        document.querySelectorAll('.sub-folder-card').forEach(c => {
          c.classList.remove('is-dragging', 'drag-over-top', 'drag-over-bottom');
        });
        e.stopPropagation();
      });

      let touchTargetCard = null;
      let isTouchMoving = false;
      dragHandle.addEventListener('touchstart', (e) => {
        if (e.touches.length !== 1) return;
        draggedCard = card;
        isDraggingSub = true;
        card.classList.add('is-dragging');
        isTouchMoving = false;
      }, { passive: false });
      dragHandle.addEventListener('touchmove', (e) => {
        if (!draggedCard) return;
        e.preventDefault();
        isTouchMoving = true;
        const touch = e.touches[0];
        const el = document.elementFromPoint(touch.clientX, touch.clientY);
        const targetCard = el ? el.closest('.sub-folder-card') : null;
        document.querySelectorAll('.sub-folder-card').forEach(c => c.classList.remove('drag-over-top', 'drag-over-bottom'));
        if (targetCard && targetCard !== draggedCard) {
          touchTargetCard = targetCard;
          const rect = targetCard.getBoundingClientRect();
          const midY = rect.top + rect.height / 2;
          targetCard.classList.toggle('drag-over-top', touch.clientY < midY);
          targetCard.classList.toggle('drag-over-bottom', touch.clientY >= midY);
        } else {
          touchTargetCard = null;
        }
      }, { passive: false });
      const finishTouch = async () => {
        if (!draggedCard) return;
        if (isTouchMoving && touchTargetCard && touchTargetCard !== draggedCard) {
          const parent = touchTargetCard.parentNode;
          if (parent) {
            parent.insertBefore(draggedCard, touchTargetCard.classList.contains('drag-over-top') ? touchTargetCard : touchTargetCard.nextSibling);
            await commitSubscriptionsOrderFromDOM();
          }
        }
        document.querySelectorAll('.sub-folder-card').forEach(c => c.classList.remove('is-dragging', 'drag-over-top', 'drag-over-bottom'));
        draggedCard = null;
        touchTargetCard = null;
        isDraggingSub = false;
        isTouchMoving = false;
      };
      dragHandle.addEventListener('touchend', finishTouch);
      dragHandle.addEventListener('touchcancel', finishTouch);
    }

    card.addEventListener('dragover', (e) => {
      e.preventDefault();
      if (!draggedCard || draggedCard === card) return;
      if (e.dataTransfer) e.dataTransfer.dropEffect = 'move';
      const rect = card.getBoundingClientRect();
      const midY = rect.top + rect.height / 2;
      card.classList.toggle('drag-over-top', e.clientY < midY);
      card.classList.toggle('drag-over-bottom', e.clientY >= midY);
    });
    card.addEventListener('dragleave', () => card.classList.remove('drag-over-top', 'drag-over-bottom'));
    card.addEventListener('drop', async (e) => {
      e.preventDefault();
      card.classList.remove('drag-over-top', 'drag-over-bottom');
      if (!draggedCard || draggedCard === card) return;
      const rect = card.getBoundingClientRect();
      const midY = rect.top + rect.height / 2;
      if (card.parentNode) {
        card.parentNode.insertBefore(draggedCard, e.clientY < midY ? card : card.nextSibling);
        await commitSubscriptionsOrderFromDOM();
      }
    });

    header.querySelector('.btn-sub-rename')?.addEventListener('click', (e) => { e.stopPropagation(); renameSubscription(sub.id, sub.name); });
    header.querySelector('.sub-folder-title')?.addEventListener('click', (e) => { e.stopPropagation(); renameSubscription(sub.id, sub.name); });
    header.querySelector('.btn-sub-ping-tcp')?.addEventListener('click', async (e) => { e.stopPropagation(); await pingSubscription(sub.id, sub.name, 'tcp', e.currentTarget); });
    header.querySelector('.btn-sub-ping')?.addEventListener('click', async (e) => { e.stopPropagation(); await pingSubscription(sub.id, sub.name, 'real', e.currentTarget); });
    header.querySelector('.btn-sub-refresh')?.addEventListener('click', async (e) => { e.stopPropagation(); await updateSingleSubscription(sub.id, sub.name, sub.url, e.currentTarget); });
    header.querySelector('.btn-sub-del')?.addEventListener('click', async (e) => { e.stopPropagation(); await deleteSubscription(sub.id, sub.name, allSubNodesCount); });

    const body = document.createElement('div');
    body.className = 'sub-folder-body';
    if (subNodes.length === 0) {
      body.innerHTML = '<div class="empty-nodes">暂无匹配节点</div>';
    } else {
      subNodes.forEach(node => body.appendChild(createNodeItem(node, activeId, false)));
    }

    const collapseWrap = document.createElement('div');
    collapseWrap.className = 'sub-folder-collapse';
    collapseWrap.appendChild(body);
    card.appendChild(header);
    card.appendChild(collapseWrap);
    return card;
  }

  let lastNodeListStructureSig = '';

  function buildNodeListStructureSig(nodes, subsList, filtering, subURL, subUpdatedAt) {
    const subsSig = (subsList || []).map(s => `${s.id}:${s.name || ''}:${s.url || ''}:${s.updated_at || ''}`).join('|');
    const nodesSig = (nodes || []).map(n => {
      const id = n.id || n.ID || '';
      const name = n.name || n.Name || '';
      const proto = (n.protocol || n.Protocol || '').toLowerCase();
      const srv = n.server || n.Server || '';
      const port = n.port || n.Port || 0;
      const src = n.source || '';
      const subId = n.sub_id || '';
      const healthyBit = healthyOnlyFilter ? ((n.latency_ms > 0) ? '1' : '0') : '';
      return `${id}~${name}~${proto}~${srv}:${port}~${src}~${subId}~${healthyBit}`;
    }).join(';');
    return `${currentEngine}|${currentCategory}|${currentProtoFilter}|${healthyOnlyFilter ? 1 : 0}|${currentSearchQuery}|${filtering ? 1 : 0}|${subURL || ''}|${subUpdatedAt || ''}|${subsSig}||${nodesSig}`;
  }

  function replaceContainerWithFrag(container, frag) {
    if (!container) return;
    if (typeof container.replaceChildren === 'function') {
      container.replaceChildren(frag);
    } else {
      container.innerHTML = '';
      container.appendChild(frag);
    }
  }

  function patchRenderedNodesInPlace(nodes, activeId) {
    const nodeMap = new Map();
    (nodes || []).forEach(n => {
      const id = n.id || n.ID || '';
      if (id) nodeMap.set(id, n);
    });

    document.querySelectorAll('.node-item[data-id]').forEach(item => {
      const id = item.dataset.id || '';
      const node = nodeMap.get(id);
      if (!node) return;
      const nodeProto = (node.protocol || node.Protocol || 'vless').toLowerCase();
      const unsupportedOnXray = (currentEngine === 'xray' && !XRAY_SUPPORTED_PROTOS.has(nodeProto));
      const isActive = !!(id && id === activeId);

      item.classList.toggle('is-active', isActive);
      item.classList.toggle('is-engine-unsupported', unsupportedOnXray);

      const radio = item.querySelector('.active-radio');
      if (radio) {
        radio.title = unsupportedOnXray ? 'Xray 不支持此协议' : (isActive ? '当前使用中' : '选择节点');
      }

      const right = item.querySelector('.node-right');
      if (!right) return;

      const oldTag = right.querySelector('.latency-tag');
      if (oldTag) {
        const tmp = document.createElement('div');
        tmp.innerHTML = buildNodeLatencyHTML(node);
        const newTag = tmp.firstElementChild;
        if (newTag && (oldTag.className !== newTag.className || oldTag.textContent !== newTag.textContent || oldTag.title !== newTag.title)) {
          oldTag.replaceWith(newTag);
        }
      }

      const inUseEl = right.querySelector('.in-use-tag');
      const selectBtn = right.querySelector('.btn-select');
      if (isActive) {
        if (selectBtn) {
          const span = document.createElement('span');
          span.className = 'in-use-tag';
          span.textContent = '使用中';
          selectBtn.replaceWith(span);
        }
      } else {
        if (inUseEl) {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'node-btn btn-select';
          btn.dataset.id = id;
          btn.textContent = '使用';
          if (unsupportedOnXray) btn.disabled = true;
          btn.addEventListener('click', (e) => {
            e.stopPropagation();
            selectNode(id);
          });
          inUseEl.replaceWith(btn);
        } else if (selectBtn) {
          selectBtn.disabled = unsupportedOnXray;
        }
      }
    });

    document.querySelectorAll('.sub-folder-card[data-sub-id]').forEach(card => {
      const hasActive = !!card.querySelector('.node-item.is-active');
      card.classList.toggle('has-active', hasActive);
      const titleRow = card.querySelector('.sub-folder-title-row');
      if (!titleRow) return;
      const badge = titleRow.querySelector('.sub-active-badge');
      if (hasActive && !badge) {
        const span = document.createElement('span');
        span.className = 'sub-active-badge';
        span.textContent = '使用中';
        const renameBtn = titleRow.querySelector('.btn-sub-rename');
        if (renameBtn && renameBtn.nextSibling) {
          titleRow.insertBefore(span, renameBtn.nextSibling);
        } else {
          titleRow.appendChild(span);
        }
      } else if (!hasActive && badge) {
        badge.remove();
      }
    });
  }

  function renderNodeList(nodes, activeId, subURL, subUpdatedAt, subscriptions) {
    if (nodeCountEl) nodeCountEl.textContent = String((nodes || []).length);
    const subNodes = (nodes || []).filter(n => n.source === 'subscription');
    const customNodes = (nodes || []).filter(n => n.source !== 'subscription');

    if (subNodeCountEl) subNodeCountEl.textContent = String(subNodes.length);
    if (customNodeCountEl) customNodeCountEl.textContent = String(customNodes.length);

    let subsList = (subscriptions && subscriptions.length > 0) ? subscriptions : currentSubscriptions;
    const savedOrder = getSavedSubsOrder();
    if (savedOrder && savedOrder.length > 0 && subsList.length > 1) {
      const orderMap = new Map();
      subsList.forEach(s => orderMap.set(s.id, s));
      const sorted = [];
      savedOrder.forEach(id => {
        if (orderMap.has(id)) {
          sorted.push(orderMap.get(id));
          orderMap.delete(id);
        }
      });
      orderMap.forEach(s => sorted.push(s));
      subsList = sorted;
      currentSubscriptions = sorted;
    }

    if (subsCountEl) subsCountEl.textContent = String(subsList.length);
    if (subsSummaryMeta) subsSummaryMeta.textContent = `${subsList.length} 个订阅 · ${subNodes.length} 节点`;

    if (subNodes.length === 0 && customNodes.length > 0 && currentCategory === 'sub') {
      setCategory('custom');
    } else if (customNodes.length === 0 && subNodes.length > 0 && currentCategory === 'custom') {
      setCategory('sub');
    } else {
      setCategory(currentCategory);
    }

    const filtering = hasActiveFilter();
    const targetSubContainer = subFoldersContainer || subNodesContainer;
    const nextStructureSig = buildNodeListStructureSig(nodes, subsList, filtering, subURL, subUpdatedAt);
    if (lastNodeListStructureSig && nextStructureSig === lastNodeListStructureSig && !isDraggingSub) {
      patchRenderedNodesInPlace(nodes, activeId);
      return;
    }
    lastNodeListStructureSig = nextStructureSig;

    // 发生结构变化需要重建时，记录页面与各滚动容器的滚动条位置，并在原子替换后精确恢复
    const savedWinX = window.scrollX;
    const savedWinY = window.scrollY;
    const savedFolderScroll = new Map();
    if (targetSubContainer) {
      targetSubContainer.querySelectorAll('.sub-folder-card[data-sub-id]').forEach(card => {
        const body = card.querySelector('.sub-folder-body');
        if (body && body.scrollTop > 0) {
          savedFolderScroll.set(card.dataset.subId, body.scrollTop);
        }
      });
    }
    const savedCustomScroll = customNodesContainer ? customNodesContainer.scrollTop : 0;
    const savedNodesScroll = nodesContainer ? nodesContainer.scrollTop : 0;

    if (targetSubContainer && !isDraggingSub) {
      const subFrag = document.createDocumentFragment();
      if (subsList.length === 0 && subNodes.length === 0) {
        const empty = document.createElement('div');
        empty.className = 'empty-nodes';
        empty.textContent = '暂无订阅';
        subFrag.appendChild(empty);
      } else if (subsList.length > 0) {
        let renderedCount = 0;
        subsList.forEach(sub => {
          const rawSubNodes = subNodes.filter(n => n.sub_id === sub.id || (!n.sub_id && subsList.length === 1));
          const filtered = filtering ? rawSubNodes.filter(nodeMatchesFilters) : rawSubNodes;
          if (filtering && filtered.length === 0) return;
          renderedCount++;
          subFrag.appendChild(renderSubFolderCard(sub, filtered, rawSubNodes.length, activeId, filtering));
        });
        const orphanNodes = subNodes.filter(n => n.sub_id && !subsList.some(s => s.id === n.sub_id));
        if (orphanNodes.length > 0) {
          const filteredOrphans = filtering ? orphanNodes.filter(nodeMatchesFilters) : orphanNodes;
          if (!filtering || filteredOrphans.length > 0) {
            renderedCount++;
            subFrag.appendChild(renderSubFolderCard({ id: 'orphan', name: '其他订阅', url: '', updated_at: '' }, filteredOrphans, orphanNodes.length, activeId, filtering));
          }
        }
        if (filtering && renderedCount === 0) {
          const empty = document.createElement('div');
          empty.className = 'empty-nodes';
          empty.textContent = '无匹配节点';
          subFrag.appendChild(empty);
        }
      } else {
        const filteredLegacy = filtering ? subNodes.filter(nodeMatchesFilters) : subNodes;
        if (filtering && filteredLegacy.length === 0) {
          const empty = document.createElement('div');
          empty.className = 'empty-nodes';
          empty.textContent = '无匹配节点';
          subFrag.appendChild(empty);
        } else {
          subFrag.appendChild(renderSubFolderCard({ id: 'legacy-sub', name: '默认订阅', url: subURL || '', updated_at: subUpdatedAt || '' }, filteredLegacy, subNodes.length, activeId, filtering));
        }
      }
      replaceContainerWithFrag(targetSubContainer, subFrag);
      if (savedFolderScroll.size > 0) {
        targetSubContainer.querySelectorAll('.sub-folder-card[data-sub-id]').forEach(card => {
          const st = savedFolderScroll.get(card.dataset.subId);
          if (st > 0) {
            const body = card.querySelector('.sub-folder-body');
            if (body) body.scrollTop = st;
          }
        });
      }
    }

    if (customNodesContainer) {
      const customFrag = document.createDocumentFragment();
      const filteredCustom = filtering ? customNodes.filter(nodeMatchesFilters) : customNodes;
      if (customNodes.length === 0) {
        const empty = document.createElement('div');
        empty.className = 'empty-nodes';
        empty.textContent = '暂无自定义节点';
        customFrag.appendChild(empty);
      } else if (filteredCustom.length === 0) {
        const empty = document.createElement('div');
        empty.className = 'empty-nodes';
        empty.textContent = '无匹配节点';
        customFrag.appendChild(empty);
      } else {
        filteredCustom.forEach(node => customFrag.appendChild(createNodeItem(node, activeId, currentCategory === 'all')));
      }
      replaceContainerWithFrag(customNodesContainer, customFrag);
      if (savedCustomScroll > 0) customNodesContainer.scrollTop = savedCustomScroll;
    }

    if (nodesContainer) {
      const nodesFrag = document.createDocumentFragment();
      (nodes || []).forEach(node => nodesFrag.appendChild(createNodeItem(node, activeId, true)));
      replaceContainerWithFrag(nodesContainer, nodesFrag);
      if (savedNodesScroll > 0) nodesContainer.scrollTop = savedNodesScroll;
    }

    if (window.scrollX !== savedWinX || window.scrollY !== savedWinY) {
      window.scrollTo(savedWinX, savedWinY);
    }
  }

  function renderBypassTags(list) {
    if (!bypassCountEl || !bypassTagsContainer) return;
    bypassCountEl.textContent = String(list.length);
    if (!list || list.length === 0) {
      bypassTagsContainer.innerHTML = '<span class="empty-hint">暂无排除项</span>';
      return;
    }
    bypassTagsContainer.innerHTML = '';
    list.forEach(item => {
      const tag = document.createElement('span');
      const isIP = /^[\d\.\/]+$/.test(item) || item.includes(':');
      tag.className = 'bypass-tag' + (isIP ? ' bypass-tag-ip' : '');
      tag.innerHTML = `<span>${escapeHtml(item)}</span><button type="button" class="bypass-tag-del" data-item="${escapeHtml(item)}" title="移除">×</button>`;
      tag.querySelector('.bypass-tag-del').addEventListener('click', async (e) => {
        e.stopPropagation();
        const updated = currentBypassList.filter(it => it !== item);
        if (bypassTextarea) bypassTextarea.value = updated.join('\n');
        await saveBypassList(updated);
      });
      bypassTagsContainer.appendChild(tag);
    });
  }

  function setCategory(cat) {
    currentCategory = cat;
    try { localStorage.setItem('air-proxy-category', cat); } catch (_) {}
    if (catTabSub) catTabSub.classList.toggle('active', cat === 'sub');
    if (catTabCustom) catTabCustom.classList.toggle('active', cat === 'custom');
    if (catTabAll) catTabAll.classList.toggle('active', cat === 'all');
    if (subGroupBlock) subGroupBlock.style.display = (cat === 'sub' || cat === 'all') ? 'block' : 'none';
    if (customGroupBlock) customGroupBlock.style.display = (cat === 'custom' || cat === 'all') ? 'block' : 'none';
  }

  if (catTabSub) catTabSub.addEventListener('click', () => setCategory('sub'));
  if (catTabCustom) catTabCustom.addEventListener('click', () => setCategory('custom'));
  if (catTabAll) catTabAll.addEventListener('click', () => setCategory('all'));

  async function switchEngine(targetEngine) {
    const label = targetEngine === 'singbox' ? 'sing-box' : 'Xray';
    showAlert(`正在切换内核为 ${label}…`);
    try {
      const res = await fetch('/air-api/proxy/engine', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ engine: targetEngine })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok || !data.ok) throw new Error(data.error || '切换失败');
      await loadStatus(false);
      showAlert(`已切换至 ${label}`);
    } catch (e) {
      showAlert('切换失败: ' + e.message, 'error');
      await loadStatus(true);
    }
  }

  if (engineToggleEl) {
    engineToggleEl.addEventListener('change', () => {
      if (isUpdating) return;
      switchEngine(engineToggleEl.checked ? 'singbox' : 'xray');
    });
  }
  const btnEngXrayEl = document.getElementById('btn-eng-xray');
  const btnEngSingboxEl = document.getElementById('btn-eng-singbox');
  if (btnEngXrayEl) btnEngXrayEl.addEventListener('click', () => { if (currentEngine !== 'xray') switchEngine('xray'); });
  if (btnEngSingboxEl) btnEngSingboxEl.addEventListener('click', () => { if (currentEngine !== 'singbox') switchEngine('singbox'); });

  async function selectNode(id) {
    if (!id) return;
    try {
      const res = await fetch('/air-api/proxy/node/select', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok) throw new Error(data.error || '切换失败');
      await loadStatus(false);
      showAlert('已切换节点');
    } catch (e) {
      showAlert('切换失败: ' + e.message, 'error');
    }
  }

  async function renameNode(id, currentName) {
    if (!id) return;
    const newName = await airPrompt({ title: '节点名称：', defaultValue: currentName || '', confirmText: '保存' });
    if (!newName || newName.trim() === '' || newName.trim() === currentName) return;
    try {
      const res = await fetch('/air-api/proxy/node/rename', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id, name: newName.trim() })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok) throw new Error(data.error || '重命名失败');
      await loadStatus(false);
      showAlert('已重命名');
    } catch (e) {
      showAlert('重命名失败: ' + e.message, 'error');
    }
  }

  async function deleteNode(id) {
    if (!id) return;
    if (!await airConfirm({ title: '确定删除该节点？', confirmText: '删除' })) return;
    try {
      const res = await fetch('/air-api/proxy/node/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok) throw new Error(data.error || '删除失败');
      await loadStatus(false);
    } catch (e) {
      showAlert('删除失败: ' + e.message, 'error');
    }
  }

  async function pingNode(id, mode) {
    document.querySelectorAll(`[data-id="${id}"]`).forEach(el => {
      const tag = el.querySelector('.latency-tag');
      if (tag) tag.textContent = mode === 'tcp' ? 'TCP…' : '穿透…';
    });
    try {
      const res = await fetch('/air-api/proxy/test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id, mode, engine: currentEngine })
      });
      const data = await parseResponseJSON(res);
      await loadStatus(false);
      if (data && !data.ok) {
        showAlert(data.error || '测速失败', 'error');
      } else if (data && data.ok) {
        showAlert(`${mode === 'tcp' ? 'TCP' : '穿透'}延迟: ${data.latency_ms} ms`);
      }
    } catch (e) {
      showAlert('测速失败: ' + e.message, 'error');
    }
  }

  async function pingSubscription(subId, subName, mode, btn) {
    const orig = btn ? btn.textContent : '';
    if (btn) {
      btn.disabled = true;
      btn.textContent = '测速中';
    }
    showAlert(`正在对【${subName || '订阅'}】执行 ${mode === 'tcp' ? 'TCP' : 'HTTP 204 穿透'} 测速…`);
    try {
      const res = await fetch('/air-api/proxy/sub/auto-best', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sub_id: subId, select_best: false, mode, engine: currentEngine })
      });
      const data = await parseResponseJSON(res);
      await loadStatus(false);
      if (!res.ok || !data.ok) throw new Error(data.error || '测速未通过');
      showAlert(`【${subName}】测速完成，最优 ${data.best_name || ''} (${data.latency_ms} ms)`);
    } catch (e) {
      showAlert('测速提示: ' + e.message, 'error');
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = orig;
      }
    }
  }

  async function updateSingleSubscription(subId, subName, subUrl, btn) {
    if (btn) { btn.disabled = true; btn.textContent = '更新中'; }
    try {
      const res = await fetch('/air-api/proxy/sub/update', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sub_id: subId, sub_url: subUrl })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok || !data.ok) throw new Error(data.error || '更新失败');
      await loadStatus(false);
      setCategory('sub');
      showAlert(`【${subName}】已更新 ${data.added_count || 0} 个节点`);
    } catch (e) {
      showAlert('更新失败: ' + e.message, 'error');
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = '更新'; }
    }
  }

  async function renameSubscription(subId, currentName) {
    const newName = await airPrompt({ title: '订阅名称：', defaultValue: currentName || '', confirmText: '保存' });
    if (!newName || newName.trim() === '' || newName.trim() === currentName) return;
    try {
      const res = await fetch('/air-api/proxy/sub/rename', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sub_id: subId, name: newName.trim() })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok || !data.ok) throw new Error(data.error || '重命名失败');
      await loadStatus(false);
    } catch (e) {
      showAlert('重命名失败: ' + e.message, 'error');
    }
  }

  async function deleteSubscription(subId, subName, nodeCount) {
    if (!await airConfirm({ title: `删除订阅【${subName}】？`, message: `将移除该订阅下 ${nodeCount} 个节点。`, confirmText: '删除' })) return;
    try {
      const res = await fetch('/air-api/proxy/sub/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sub_id: subId })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok || !data.ok) throw new Error(data.error || '删除失败');
      await loadStatus(false);
      showAlert(`已删除订阅【${subName}】`);
    } catch (e) {
      showAlert('删除失败: ' + e.message, 'error');
    }
  }

  async function switchRoutingMode(mode) {
    try {
      const res = await fetch('/air-api/proxy/mode', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok) throw new Error(data.error || '设置失败');
      await loadStatus(false);
      showAlert('分流模式已更新');
    } catch (e) {
      showAlert('切换失败: ' + e.message, 'error');
    }
  }

  async function updateProxyPolicy(payload, fallback) {
    try {
      const res = await fetch('/air-api/proxy/policy', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await parseResponseJSON(res);
      if (!res.ok) throw new Error(data.error || '设置失败');
      await loadStatus(false);
      showAlert('策略已更新');
    } catch (e) {
      showAlert('应用失败: ' + e.message, 'error');
      if (fallback) fallback();
    }
  }

  async function saveBypassList(list) {
    if (saveBypassBtn) { saveBypassBtn.disabled = true; saveBypassBtn.textContent = '保存中…'; }
    try {
      const res = await fetch('/air-api/proxy/bypass', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ bypass_list: list })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok) throw new Error(data.error || '保存失败');
      bypassInputDirty = false;
      await loadStatus(false);
      showAlert('排除名单已保存');
    } catch (e) {
      showAlert('保存失败: ' + e.message, 'error');
    } finally {
      if (saveBypassBtn) {
        saveBypassBtn.disabled = false;
        saveBypassBtn.innerHTML = '<svg class="ui-ico"><use href="#i-save"/></svg> 保存';
      }
    }
  }

  async function saveChainConfig(enabled) {
    const nodeId = chainNodeSelect ? chainNodeSelect.value : '';
    if (enabled && !nodeId) {
      showAlert('请先选择前置节点', 'error');
      if (chainToggleEl) chainToggleEl.checked = false;
      return;
    }
    if (chainSaveBtn) { chainSaveBtn.disabled = true; chainSaveBtn.textContent = '应用中…'; }
    try {
      const res = await fetch('/air-api/proxy/chain', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: !!enabled, node_id: nodeId })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok || !data.ok) throw new Error(data.error || ('HTTP ' + res.status));
      showAlert(enabled ? '链式代理已开启' : '链式代理已关闭');
      await loadStatus(false);
    } catch (e) {
      showAlert('配置失败: ' + e.message, 'error');
      await loadStatus(true);
    } finally {
      if (chainSaveBtn) { chainSaveBtn.disabled = false; chainSaveBtn.textContent = '应用'; }
    }
  }

  // 事件绑定
  if (nodeSearchInput) {
    nodeSearchInput.addEventListener('input', () => {
      currentSearchQuery = nodeSearchInput.value.trim();
      if (btnClearSearch) btnClearSearch.hidden = !currentSearchQuery;
      renderNodeList(currentNodes, activeNodeId, currentSubURL, lastStatusSnapshot ? lastStatusSnapshot.sub_updated_at : '', currentSubscriptions);
    });
  }
  if (btnClearSearch) {
    btnClearSearch.addEventListener('click', () => {
      if (nodeSearchInput) nodeSearchInput.value = '';
      currentSearchQuery = '';
      btnClearSearch.hidden = true;
      renderNodeList(currentNodes, activeNodeId, currentSubURL, lastStatusSnapshot ? lastStatusSnapshot.sub_updated_at : '', currentSubscriptions);
    });
  }
  if (filterHealthyOnlyEl) {
    filterHealthyOnlyEl.addEventListener('change', () => {
      healthyOnlyFilter = !!filterHealthyOnlyEl.checked;
      renderNodeList(currentNodes, activeNodeId, currentSubURL, lastStatusSnapshot ? lastStatusSnapshot.sub_updated_at : '', currentSubscriptions);
    });
  }

  if (autoFailoverEl) {
    autoFailoverEl.addEventListener('change', () => {
      const target = autoFailoverEl.checked;
      updateProxyPolicy({ auto_failover: target }, () => { autoFailoverEl.checked = !target; });
    });
  }
  if (lanProxyEl) {
    lanProxyEl.addEventListener('change', () => {
      const target = lanProxyEl.checked;
      updateProxyPolicy({ lan_proxy: target }, () => { lanProxyEl.checked = !target; });
    });
  }
  if (btnCopyLanSocks) btnCopyLanSocks.addEventListener('click', () => { if (lanSocksVal) copyText(lanSocksVal.textContent.trim(), '已复制 SOCKS5 地址'); });
  if (btnCopyLanHttp) btnCopyLanHttp.addEventListener('click', () => { if (lanHttpVal) copyText(lanHttpVal.textContent.trim(), '已复制 HTTP 地址'); });

  if (ipv6RejectEl) {
    ipv6RejectEl.addEventListener('change', () => {
      const target = ipv6RejectEl.checked;
      updateProxyPolicy({ ipv6_reject: target, ipv6_mode: target ? 'reject' : 'direct' }, () => { ipv6RejectEl.checked = !target; });
    });
  }
  if (dnsTunnelEl) dnsTunnelEl.addEventListener('change', () => { const t = dnsTunnelEl.checked; updateProxyPolicy({ dns_tunnel: t }, () => { dnsTunnelEl.checked = !t; }); });
  if (ipv6UDPBlockEl) ipv6UDPBlockEl.addEventListener('change', () => { const t = ipv6UDPBlockEl.checked; updateProxyPolicy({ ipv6_udp_block: t }, () => { ipv6UDPBlockEl.checked = !t; }); });
  if (quicBlockEl) quicBlockEl.addEventListener('change', () => { const t = quicBlockEl.checked; updateProxyPolicy({ quic_block: t }, () => { quicBlockEl.checked = !t; }); });
  if (udpStrictEl) udpStrictEl.addEventListener('change', () => { const t = udpStrictEl.checked; updateProxyPolicy({ udp_strict: t }, () => { udpStrictEl.checked = !t; }); });

  if (bypassEnabledEl) {
    bypassEnabledEl.addEventListener('change', async () => {
      const target = bypassEnabledEl.checked;
      try {
        const res = await fetch('/air-api/proxy/bypass', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ bypass_enabled: target })
        });
        const data = await parseResponseJSON(res);
        if (!res.ok) throw new Error(data.error || '设置失败');
        await loadStatus(false);
        showAlert('已保存');
      } catch (e) {
        showAlert('切换失败: ' + e.message, 'error');
        bypassEnabledEl.checked = !target;
      }
    });
  }

  if (modeCardBypass) modeCardBypass.addEventListener('click', () => switchRoutingMode('bypass_cn'));
  if (modeCardGlobal) modeCardGlobal.addEventListener('click', () => switchRoutingMode('global'));

  if (toggleEl) {
    toggleEl.addEventListener('change', async () => {
      if (isUpdating) return;
      const targetState = toggleEl.checked;
      if (statusTextEl) {
        statusTextEl.textContent = targetState ? '启动中...' : '停止中...';
        statusTextEl.className = 'status-pill status-transition';
      }
      try {
        const res = await fetch('/air-api/proxy/toggle', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ enabled: targetState })
        });
        const data = await parseResponseJSON(res);
        if (!res.ok) throw new Error(data.error || '操作失败');
        await loadStatus(false);
        showAlert(targetState ? '透明代理已开启' : '透明代理已关闭');
      } catch (e) {
        showAlert('操作失败: ' + e.message, 'error');
        toggleEl.checked = !targetState;
        await loadStatus(true);
      }
    });
  }

  if (tabBtnLink && tabBtnSub) {
    tabBtnLink.addEventListener('click', () => {
      tabBtnLink.classList.add('active');
      tabBtnSub.classList.remove('active');
      if (paneLink) paneLink.style.display = 'block';
      if (paneSub) paneSub.style.display = 'none';
    });
    tabBtnSub.addEventListener('click', () => {
      tabBtnSub.classList.add('active');
      tabBtnLink.classList.remove('active');
      if (paneSub) paneSub.style.display = 'block';
      if (paneLink) paneLink.style.display = 'none';
    });
  }

  if (saveBtn) {
    saveBtn.addEventListener('click', async () => {
      const raw = nodeInput ? nodeInput.value.trim() : '';
      if (!raw) { showAlert('请粘贴节点内容', 'error'); return; }
      saveBtn.disabled = true;
      saveBtn.textContent = '导入中…';
      try {
        const res = await fetch('/air-api/proxy/node', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text: raw })
        });
        const data = await parseResponseJSON(res);
        if (!res.ok) throw new Error(data.error || '导入失败');
        await loadStatus(false);
        setCategory('custom');
        showAlert(`已导入 ${data.added_count || 1} 个节点`);
      } catch (e) {
        showAlert('导入失败: ' + e.message, 'error');
      } finally {
        saveBtn.disabled = false;
        saveBtn.textContent = '导入节点';
      }
    });
  }

  if (fetchSubBtn) {
    fetchSubBtn.addEventListener('click', async () => {
      const subUrl = subUrlInput ? subUrlInput.value.trim() : '';
      if (!subUrl) { showAlert('请输入订阅 URL', 'error'); return; }
      fetchSubBtn.disabled = true;
      fetchSubBtn.textContent = '拉取中…';
      try {
        const res = await fetch('/air-api/proxy/node', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ sub_url: subUrl })
        });
        const data = await parseResponseJSON(res);
        if (!res.ok) throw new Error(data.error || '拉取失败');
        if (subUrlInput) subUrlInput.value = '';
        await loadStatus(false);
        setCategory('sub');
        showAlert(`已同步 ${data.added_count || 0} 个节点`);
      } catch (e) {
        showAlert('拉取失败: ' + e.message, 'error');
      } finally {
        fetchSubBtn.disabled = false;
        fetchSubBtn.textContent = '拉取';
      }
    });
  }

  async function batchPingSubs(mode, btn, origHtml) {
    if (btn) { btn.disabled = true; btn.textContent = '测速中…'; }
    showAlert(`正在批量执行 ${mode === 'tcp' ? 'TCP' : 'HTTP 204 穿透'} 测速…`);
    try {
      const res = await fetch('/air-api/proxy/sub/auto-best', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ select_best: false, mode, engine: currentEngine })
      });
      const data = await parseResponseJSON(res);
      await loadStatus(false);
      if (!res.ok || !data.ok) throw new Error(data.error || '测速未通过');
      showAlert(`测速完成 (${data.tested_count || 0} 个)，最优 ${data.best_name || ''} (${data.latency_ms} ms)`);
    } catch (e) {
      showAlert('测速提示: ' + e.message, 'error');
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = origHtml;
      }
    }
  }

  if (btnSubPingTCP) {
    btnSubPingTCP.addEventListener('click', () => batchPingSubs('tcp', btnSubPingTCP, '<svg class="ui-ico"><use href="#i-bolt"/></svg> TCP 测速'));
  }
  if (btnSubPingAll) {
    btnSubPingAll.addEventListener('click', () => batchPingSubs('real', btnSubPingAll, '<svg class="ui-ico"><use href="#i-target"/></svg> 穿透测速'));
  }

  if (btnSubUpdate) {
    btnSubUpdate.addEventListener('click', async () => {
      if (currentSubscriptions.length === 0) { showAlert('暂无订阅', 'error'); return; }
      btnSubUpdate.disabled = true;
      btnSubUpdate.textContent = '更新中…';
      try {
        const res = await fetch('/air-api/proxy/sub/update-all', { method: 'POST', headers: { 'Content-Type': 'application/json' } });
        const data = await parseResponseJSON(res);
        if (!res.ok || !data.ok) throw new Error(data.error || data.first_error || '更新失败');
        await loadStatus(false);
        setCategory('sub');
        showAlert(`已更新 ${data.total_updated_subs || 0} 个订阅共 ${data.total_nodes || 0} 个节点`);
      } catch (e) {
        showAlert('更新失败: ' + e.message, 'error');
      } finally {
        btnSubUpdate.disabled = false;
        btnSubUpdate.innerHTML = '<svg class="ui-ico"><use href="#i-refresh"/></svg> 更新订阅';
      }
    });
  }

  if (clearBtn && nodeInput) clearBtn.addEventListener('click', () => { nodeInput.value = ''; });

  if (checkRealBtn) {
    checkRealBtn.addEventListener('click', async () => {
      checkRealBtn.disabled = true;
      const origHtml = checkRealBtn.innerHTML;
      checkRealBtn.textContent = '验真中…';
      try {
        const res = await fetch('/air-api/proxy/check', { cache: 'no-store' });
        const data = await parseResponseJSON(res);
        if (data && data.ok && data.reachable) {
          showAlert(`隧道验真通过 (${data.core_name || ''}) · ${data.latency_ms} ms`);
        } else {
          showAlert((data && data.error) ? data.error : '外网不可达', 'error');
        }
      } catch (e) {
        showAlert('请求异常: ' + e.message, 'error');
      } finally {
        checkRealBtn.disabled = false;
        checkRealBtn.innerHTML = origHtml;
      }
    });
  }

  async function testActiveNodeWithMode(mode, btn) {
    if (btn) btn.disabled = true;
    if (metricLatency) metricLatency.textContent = '测速中...';
    if (metricLatencyStatus) metricLatencyStatus.textContent = mode === 'tcp' ? 'TCP 握手...' : '204 穿透...';
    try {
      const res = await fetch('/air-api/proxy/test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode, engine: currentEngine })
      });
      const data = await parseResponseJSON(res);
      await loadStatus(false);
      if (!data.ok) showAlert(data.error || '测速未通过', 'error');
      else showAlert(`${mode === 'tcp' ? 'TCP' : '穿透'}延迟: ${data.latency_ms} ms`);
    } catch (e) {
      showAlert('测速异常: ' + e.message, 'error');
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  if (testTcpBtn) testTcpBtn.addEventListener('click', () => testActiveNodeWithMode('tcp', testTcpBtn));
  if (testRealBtn) testRealBtn.addEventListener('click', () => testActiveNodeWithMode('real', testRealBtn));

  if (bypassTextarea) bypassTextarea.addEventListener('input', () => { bypassInputDirty = true; });
  if (saveBypassBtn) {
    saveBypassBtn.addEventListener('click', async () => {
      const raw = bypassTextarea ? bypassTextarea.value : '';
      const items = raw.split(/[\r\n,]+/).map(s => s.trim()).filter(Boolean);
      await saveBypassList(items);
    });
  }
  if (clearBypassBtn) clearBypassBtn.addEventListener('click', () => { if (bypassTextarea) bypassTextarea.value = ''; bypassInputDirty = true; });

  if (chainToggleEl) chainToggleEl.addEventListener('change', () => saveChainConfig(chainToggleEl.checked));
  if (chainSaveBtn) chainSaveBtn.addEventListener('click', () => saveChainConfig(chainToggleEl ? chainToggleEl.checked : true));

  const btnRunDiag = document.getElementById('btn-run-diag');
  const diagOverallPill = document.getElementById('diag-overall-pill');
  const diagSummaryText = document.getElementById('diag-summary-text');
  const diagChecksGrid = document.getElementById('diag-checks-grid');
  const diagSnapMem = document.getElementById('diag-snap-mem');
  const diagSnapCt = document.getElementById('diag-snap-ct');
  const diagSnapDisk = document.getElementById('diag-snap-disk');
  const diagSnapCore = document.getElementById('diag-snap-core');
  const diagSnapTemp = document.getElementById('diag-snap-temp');
  const diagSnapTime = document.getElementById('diag-snap-time');
  const diagLogMeta = document.getElementById('diag-log-meta');
  const diagLogLinesSel = document.getElementById('diag-log-lines');
  const diagLogFilter = document.getElementById('diag-log-filter');
  const diagLogAuto = document.getElementById('diag-log-auto');
  const btnDiagLogRefresh = document.getElementById('btn-diag-log-refresh');
  const btnDiagLogCopy = document.getElementById('btn-diag-log-copy');
  const diagLogViewer = document.getElementById('diag-log-viewer');

  let diagInitDone = false;
  let diagCurrentSource = 'gateway';
  let diagRawLogLines = [];
  let diagLogTimer = null;
  const diagChecksMap = new Map();

  const DIAG_STAGES = [
    { key: 'entry', tag: '01 · 接入与防火墙', cls: '', title: '蜂窝网卡 · 监听入口 · 双栈防护边界' },
    { key: 'dns', tag: '02 · DNS 解析层', cls: 'is-dns', title: '直连 DNS · 分流国内 (:1054) · 境外代理 DNS (:1054)' },
    { key: 'egress', tag: '03 · 链路出站对比', cls: 'is-egress', title: '蜂窝直连 204 · 节点握手 · 代理出口 204' },
    { key: 'core', tag: '04 · 内核与系统资源', cls: 'is-core', title: '内存 / Swap / 闪存 / 连接跟踪 / 核心负载' }
  ];

  function applyDiagSnapshot(snap, checkedAt) {
    const s = snap || {};
    if (diagSnapMem) diagSnapMem.textContent = `${Number(s.mem_avail_mb || 0).toFixed(1)} MB (Swap ${Number(s.swap_used_mb || 0).toFixed(1)} MB)`;
    if (diagSnapCt) diagSnapCt.textContent = `${s.conntrack_count || 0} / ${s.conntrack_max || 0}`;
    if (diagSnapDisk) diagSnapDisk.textContent = `${Number(s.userdata_free_mb || 0).toFixed(1)} MB`;
    if (diagSnapCore) diagSnapCore.textContent = `${(Number(s.core_rss_kb || 0) / 1024).toFixed(1)} MB · ${s.core_fd_count || 0} FD`;
    if (diagSnapTemp) diagSnapTemp.textContent = `${Number(s.soc_temp_c || 0).toFixed(1)}°C / ${Number(s.bat_temp_c || 0).toFixed(1)}°C`;
    if (diagSnapTime && checkedAt) diagSnapTime.textContent = checkedAt;
  }

  function updateDiagOverallBanner() {
    const items = Array.from(diagChecksMap.values());
    if (!items.length) return;
    let okCnt = 0, warnCnt = 0, failCnt = 0;
    items.forEach(c => {
      if (c.status === 'fail') failCnt++;
      else if (c.status === 'warn') warnCnt++;
      else okCnt++;
    });
    const overall = failCnt > 0 ? 'fail' : (warnCnt > 0 ? 'warn' : 'ok');
    if (diagOverallPill) {
      diagOverallPill.className = 'status-pill ' + (overall === 'ok' ? 'status-on' : (overall === 'fail' ? 'status-off' : ''));
      diagOverallPill.textContent = overall === 'ok' ? '全链路健康' : (overall === 'fail' ? '发现异常' : '存在提醒');
    }
    if (diagSummaryText) {
      diagSummaryText.textContent = `共 ${items.length} 项：${okCnt} 正常 · ${warnCnt} 警告 · ${failCnt} 异常`;
    }
  }

  function renderDiagChecks() {
    if (!diagChecksGrid) return;
    const allItems = Array.from(diagChecksMap.values());
    if (!allItems.length) return;

    const html = DIAG_STAGES.map(st => {
      const stageItems = allItems.filter(c => (c.stage || 'entry') === st.key);
      if (!stageItems.length) return '';
      const singleCls = stageItems.length === 1 ? ' is-single' : '';
      const cardsHtml = stageItems.map(c => {
        const statusCls = c.status === 'ok' || c.status === 'fail' ? c.status : 'warn';
        const label = statusCls === 'ok' ? '正常' : (statusCls === 'fail' ? '异常' : '提醒');
        const msText = (c.kind === 'net' && c.ms > 0) ? ` · ${c.ms}ms` : '';
        return `
          <div class="diag-item-card is-${statusCls}" data-diag-card="${escapeHtml(c.id)}">
            <div class="diag-item-top">
              <span class="diag-item-name">${escapeHtml(c.name)}</span>
              <div class="diag-item-actions">
                <span class="diag-badge is-${statusCls}">${label}${msText}</span>
                <button type="button" class="diag-retest-btn" data-diag-node="${escapeHtml(c.id)}" title="单独重测此节点">测</button>
              </div>
            </div>
            <div class="diag-item-val">${escapeHtml(c.value || '--')}</div>
            <div class="diag-item-detail">${escapeHtml(c.detail || '')}</div>
          </div>`;
      }).join('');
      return `
        <div class="diag-stage-group">
          <div class="diag-stage-head">
            <span class="diag-stage-tag ${st.cls}">${escapeHtml(st.tag)}</span>
            <span class="diag-stage-title">${escapeHtml(st.title)}</span>
          </div>
          <div class="diag-stage-cards${singleCls}">${cardsHtml}</div>
        </div>`;
    }).join('');
    diagChecksGrid.innerHTML = html;
  }

  async function runSingleDiagNode(nodeId, btn) {
    if (!nodeId) return;
    if (btn) {
      btn.disabled = true;
      btn.textContent = '…';
    }
    try {
      const res = await fetch(`/air-api/proxy/diag?node=${encodeURIComponent(nodeId)}`, { cache: 'no-store' });
      const data = await parseResponseJSON(res);
      if (!data || !data.ok || !data.item) {
        throw new Error((data && data.error) || '节点诊断返回异常');
      }
      diagChecksMap.set(data.item.id, data.item);
      applyDiagSnapshot(data.snapshot, data.checked_at);
      renderDiagChecks();
      updateDiagOverallBanner();
    } catch (e) {
      showAlert('单节点测速失败: ' + e.message, 'error');
      if (btn) {
        btn.disabled = false;
        btn.textContent = '测';
      }
    }
  }

  function renderDiagLogLines() {
    if (!diagLogViewer) return;
    const kw = (diagLogFilter && diagLogFilter.value || '').trim().toLowerCase();
    const filtered = kw
      ? diagRawLogLines.filter(l => String(l).toLowerCase().includes(kw))
      : diagRawLogLines;
    if (!filtered.length) {
      diagLogViewer.textContent = kw ? `未找到匹配 "${kw}" 的日志行` : '当前日志源暂无日志输出';
      return;
    }
    diagLogViewer.textContent = filtered.join('\n');
    diagLogViewer.scrollTop = diagLogViewer.scrollHeight;
  }

  async function runProxyDiag() {
    if (!btnRunDiag || !diagChecksGrid) return;
    btnRunDiag.disabled = true;
    const origText = btnRunDiag.textContent;
    btnRunDiag.textContent = '体检中…';
    try {
      const res = await fetch('/air-api/proxy/diag', { cache: 'no-store' });
      const data = await parseResponseJSON(res);
      if (!data || !data.ok) {
        throw new Error((data && data.error) || '诊断接口返回异常');
      }
      applyDiagSnapshot(data.snapshot, data.checked_at);
      const checks = Array.isArray(data.checks) ? data.checks : [];
      diagChecksMap.clear();
      checks.forEach(c => { if (c && c.id) diagChecksMap.set(c.id, c); });
      renderDiagChecks();
      if (diagOverallPill) {
        const st = data.overall || 'warn';
        diagOverallPill.className = 'status-pill ' + (st === 'ok' ? 'status-on' : (st === 'fail' ? 'status-off' : ''));
        diagOverallPill.textContent = st === 'ok' ? '全链路健康' : (st === 'fail' ? '发现异常' : '存在提醒');
      }
      if (diagSummaryText && data.summary) {
        diagSummaryText.textContent = data.summary;
      }
    } catch (e) {
      showAlert('体检失败: ' + e.message, 'error');
    } finally {
      btnRunDiag.disabled = false;
      btnRunDiag.textContent = origText;
    }
  }

  if (diagChecksGrid) {
    diagChecksGrid.addEventListener('click', (ev) => {
      const btn = ev.target && ev.target.closest ? ev.target.closest('.diag-retest-btn[data-diag-node]') : null;
      if (!btn) return;
      runSingleDiagNode(btn.getAttribute('data-diag-node'), btn);
    });
  }

  async function loadProxyLogs(silent) {
    if (!diagLogViewer) return;
    const lines = diagLogLinesSel ? diagLogLinesSel.value : '100';
    try {
      const res = await fetch(`/air-api/proxy/logs?source=${encodeURIComponent(diagCurrentSource)}&lines=${encodeURIComponent(lines)}`, { cache: 'no-store' });
      const data = await parseResponseJSON(res);
      if (!data || !data.ok) {
        throw new Error((data && data.error) || '日志读取失败');
      }
      diagRawLogLines = Array.isArray(data.lines) ? data.lines : [];
      if (diagLogMeta) {
        const kb = (Number(data.size || 0) / 1024).toFixed(1);
        diagLogMeta.textContent = `${data.path || diagCurrentSource} · ${diagRawLogLines.length} 行 (${kb} KB) · ${data.updated_at || ''}`;
      }
      if (!diagRawLogLines.length && data.message) {
        diagLogViewer.textContent = data.message;
      } else {
        renderDiagLogLines();
      }
    } catch (e) {
      if (!silent) showAlert('读取日志失败: ' + e.message, 'error');
    }
  }

  function syncDiagAutoTimer(viewName) {
    if (diagLogTimer) {
      clearInterval(diagLogTimer);
      diagLogTimer = null;
    }
    if (viewName === 'diag' && diagLogAuto && diagLogAuto.checked) {
      diagLogTimer = setInterval(() => {
        const sec = document.getElementById('proxyweb-section');
        if ((!sec || !sec.hidden) && !document.hidden && currentView === 'diag') {
          loadProxyLogs(true);
        }
      }, 5000);
    }
  }

  if (btnRunDiag) btnRunDiag.addEventListener('click', runProxyDiag);
  if (btnDiagLogRefresh) btnDiagLogRefresh.addEventListener('click', () => loadProxyLogs(false));
  if (diagLogLinesSel) diagLogLinesSel.addEventListener('change', () => loadProxyLogs(false));
  if (diagLogFilter) diagLogFilter.addEventListener('input', renderDiagLogLines);
  if (diagLogAuto) diagLogAuto.addEventListener('change', () => syncDiagAutoTimer(currentView));
  if (btnDiagLogCopy) {
    btnDiagLogCopy.addEventListener('click', () => {
      const txt = diagLogViewer ? diagLogViewer.textContent : '';
      if (!txt) return showAlert('暂无可复制的日志内容', 'error');
      copyText(txt, '日志内容已复制');
    });
  }
  document.querySelectorAll('#diag-log-sources .diag-src-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      diagCurrentSource = btn.getAttribute('data-source') || 'gateway';
      document.querySelectorAll('#diag-log-sources .diag-src-btn').forEach(b => {
        b.classList.toggle('active', b === btn);
      });
      loadProxyLogs(false);
    });
  });

  const VALID_VIEWS = ['status', 'pipeline', 'nodes', 'chain', 'routing', 'udp', 'bypass', 'diag'];
  let currentView = localStorage.getItem('air-proxy-view-v2') || 'status';
  if (!VALID_VIEWS.includes(currentView)) currentView = 'status';

  function setProxyView(viewName) {
    if (!VALID_VIEWS.includes(viewName)) viewName = 'status';
    currentView = viewName;
    localStorage.setItem('air-proxy-view-v2', viewName);
    document.querySelectorAll('#proxy-view-tabs .proxy-view-btn').forEach(b => {
      const isAct = b.getAttribute('data-view') === viewName;
      b.classList.toggle('active', isAct);
      b.setAttribute('aria-selected', String(isAct));
    });
    document.querySelectorAll('.proxy-card[data-view-group]').forEach(card => {
      const grp = card.getAttribute('data-view-group');
      const hidden = (grp !== viewName);
      card.setAttribute('data-view-hidden', hidden ? 'true' : 'false');
    });
    if (viewName === 'diag' && !diagInitDone) {
      diagInitDone = true;
      runProxyDiag();
      loadProxyLogs(true);
    }
    syncDiagAutoTimer(viewName);
  }

  document.querySelectorAll('#proxy-view-tabs .proxy-view-btn').forEach(b => {
    b.addEventListener('click', () => setProxyView(b.getAttribute('data-view')));
  });
  setProxyView(currentView);

  document.querySelectorAll('[data-jump-target]').forEach(btn => {
    btn.addEventListener('click', () => {
      const targetId = btn.getAttribute('data-jump-target');
      if (!targetId) return;
      const targetEl = document.getElementById(targetId);
      if (!targetEl) return;
      const grp = targetEl.getAttribute('data-view-group');
      if (grp && currentView !== grp) {
        setProxyView(grp);
      }
      setTimeout(() => {
        targetEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
        targetEl.classList.remove('pipeline-focus-flash');
        void targetEl.offsetWidth;
        targetEl.classList.add('pipeline-focus-flash');
      }, 30);
    });
  });

  loadStatus(false);
  setInterval(function() {
    const sec = document.getElementById('proxyweb-section');
    if ((!sec || !sec.hidden) && !document.hidden) loadStatus(true);
  }, 15000);
})();
