// Proxy Management Frontend JS for SZ50 AIR

(function() {
  const toggleEl = document.getElementById('proxy-toggle');
  const statusTextEl = document.getElementById('proxy-status-text');
  const metricNode = document.getElementById('metric-node');
  const metricProto = document.getElementById('metric-proto');
  const metricMode = document.getElementById('metric-mode');
  const metricModeSub = document.getElementById('metric-mode-sub');
  const metricServer = document.getElementById('metric-server');
  const metricPort = document.getElementById('metric-port');
  const metricLatency = document.getElementById('metric-latency');
  const metricLatencyStatus = document.getElementById('metric-latency-status');
  const metricMemory = document.getElementById('metric-memory');
  const alertEl = document.getElementById('proxy-alert');

  // Mode cards
  const modeCardBypass = document.getElementById('mode-card-bypass');
  const modeCardGlobal = document.getElementById('mode-card-global');
  const radioBypass = document.getElementById('radio-mode-bypass');
  const radioGlobal = document.getElementById('radio-mode-global');

  // Tabs
  const tabBtnLink = document.getElementById('tab-btn-link');
  const tabBtnSub = document.getElementById('tab-btn-sub');
  const paneLink = document.getElementById('import-pane-link');
  const paneSub = document.getElementById('import-pane-sub');

  // Inputs & Buttons
  const nodeInput = document.getElementById('node-link-input');
  const subUrlInput = document.getElementById('sub-url-input');
  const saveBtn = document.getElementById('btn-save-node');
  const clearBtn = document.getElementById('btn-clear-node');
  const fetchSubBtn = document.getElementById('btn-fetch-sub');
  const testBtn = document.getElementById('btn-test-latency');
  const pingAllBtn = document.getElementById('btn-ping-all');
  const clearAllBtn = document.getElementById('btn-clear-all');

  // Node list & Categories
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
  const subUrlDisplay = document.getElementById('sub-url-display');
  const subTimeDisplay = document.getElementById('sub-time-display');

  // Sub & custom specific buttons
  const btnSubUpdate = document.getElementById('btn-sub-update');
  const btnSubClear = document.getElementById('btn-sub-clear');
  const btnCustomPingAll = document.getElementById('btn-custom-ping-all');
  const btnCustomClear = document.getElementById('btn-custom-clear');

  // Multi-subscription folder elements
  const subFoldersContainer = document.getElementById('sub-folders-container');
  const subsCountEl = document.getElementById('subs-count');
  const subsSummaryMeta = document.getElementById('subs-summary-meta');
  const btnSubPingAll = document.getElementById('btn-sub-ping-all');
  let currentCategory = localStorage.getItem('air-proxy-category') || 'sub';
  let currentSubURL = '';
  let currentSubscriptions = [];
  let foldedSubIds = new Set(JSON.parse(localStorage.getItem('air-proxy-folded-subs') || '[]'));

  // Parsed details
  const parsedDetails = document.getElementById('parsed-details');
  const dtProto = document.getElementById('dt-proto');
  const dtName = document.getElementById('dt-name');
  const dtHost = document.getElementById('dt-host');
  const dtPort = document.getElementById('dt-port');

  // Bypass list elements
  const bypassTextarea = document.getElementById('bypass-textarea');
  const saveBypassBtn = document.getElementById('btn-save-bypass');
  const clearBypassBtn = document.getElementById('btn-clear-bypass');
  const bypassCountEl = document.getElementById('bypass-count');
  const bypassTagsContainer = document.getElementById('bypass-tags-container');
  // UDP 策略开关
  const quicBlockEl = document.getElementById('proxy-quic-block');
  const ipv6UDPBlockEl = document.getElementById('proxy-ipv6-udp-block');
  const ipv6RejectEl = document.getElementById('proxy-ipv6-reject');
  const udpRowIpv6UDP = document.getElementById('udp-row-ipv6-udp-block');
  const ipv6RejectRow = document.getElementById('udp-row-ipv6-reject');
  const quicBlockRow = document.getElementById('udp-row-quic-block');
  const bypassEnabledEl = document.getElementById('bypass-enabled');
  const bypassEnabledRow = document.getElementById('bypass-row-enabled');
  const udpStrictEl = document.getElementById('proxy-udp-strict');
  const udpStrictRow = document.getElementById('udp-row-udp-strict');
  const dnsTunnelEl = document.getElementById('proxy-dns-tunnel');
  const dnsTunnelRow = document.getElementById('udp-row-dns-tunnel');
  const udpPolicyStatusEl = document.getElementById('udp-policy-status');

  // 链式代理控件
  const chainToggleEl = document.getElementById('proxy-chain-toggle');
  const chainNodeSelect = document.getElementById('proxy-chain-node');
  const chainSaveBtn = document.getElementById('btn-save-chain');
  const chainStatusEl = document.getElementById('proxy-chain-status');
  const chainExitNameEl = document.getElementById('chain-exit-name');

  let isUpdating = false;
  let currentNodes = [];
  let activeNodeId = '';
  let currentBypassList = [];
  let bypassInputDirty = false;

  async function parseResponseJSON(res) {
    const text = await res.text();
    let data;
    try {
      data = text ? JSON.parse(text) : {};
    } catch (_) {
      const cleanText = text.replace(/<[^>]+>/g, '').trim();
      throw new Error(cleanText ? cleanText.slice(0, 120) : `HTTP ${res.status}`);
    }
    return data;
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
    // 防止 fixed 居中受父容器 transform 影响，统一挂载在 document.body
    if (toast.parentElement !== document.body) {
      document.body.appendChild(toast);
    }

    if (!msg) {
      toast.className = 'proxy-toast';
      toast.style.backgroundColor = '';
      toast.style.transform = '';
      return;
    }

    const toastText = document.getElementById('proxy-toast-text') || toast;
    toastText.textContent = msg;

    const isError = (forcedType === 'error') || /失败|错误|异常|超时|缺少|拒绝|请先|不能|无效/.test(msg);
    toast.style.backgroundColor = '';
    toast.style.transform = '';
    toast.className = 'proxy-toast show ' + (isError ? 'error' : 'success');

    if (toast.timeoutId) {
      clearTimeout(toast.timeoutId);
    }
    toast.timeoutId = setTimeout(function() {
      toast.classList.remove('show');
    }, 2800);
  }


  async function loadStatus() {
    try {
      const res = await fetch('/air-api/proxy', { cache: 'no-store' });
      if (!res.ok) throw new Error('读取状态失败: ' + res.status);
      const data = await parseResponseJSON(res);
      renderStatus(data);
    } catch (e) {
      showAlert('无法连接至代理服务接口: ' + e.message);
    }
  }

  // 锁定 / 解锁单个策略开关：整行置灰 + 输入禁用（UDP 全量拒止下强制对齐的项用）
  function setSwitchLock(input, row, locked) {
    if (row) row.classList.toggle('is-disabled', locked);
    if (input) input.disabled = locked;
  }

  // 路由分流模式的两张卡片：严格模式期间置灰不可点
  function lockModeCards(locked) {
    [modeCardBypass, modeCardGlobal].forEach(function(card) {
      if (card) card.classList.toggle('is-disabled', locked);
    });
    if (radioBypass) radioBypass.disabled = locked;
    if (radioGlobal) radioGlobal.disabled = locked;
  }

  function renderStatus(data) {
    isUpdating = true;
    toggleEl.checked = !!data.enabled;
    isUpdating = false;

    if (data.enabled) {
      if (data.running) {
        statusTextEl.textContent = '运行中';
        statusTextEl.className = 'status-pill status-on';
      } else {
        statusTextEl.textContent = '异常中断';
        statusTextEl.className = 'status-pill status-transition';
      }
    } else {
      statusTextEl.textContent = '已停用';
      statusTextEl.className = 'status-pill status-off';
    }

    // Routing mode
    const mode = data.routing_mode || 'bypass_cn';
    if (mode === 'bypass_cn') {
      radioBypass.checked = true;
      modeCardBypass.classList.add('active');
      modeCardGlobal.classList.remove('active');
      metricMode.textContent = '智能分流';
      metricModeSub.textContent = '绕过大陆 IP 与域名';
    } else {
      radioGlobal.checked = true;
      modeCardGlobal.classList.add('active');
      modeCardBypass.classList.remove('active');
      metricMode.textContent = '全局代理';
      metricModeSub.textContent = '全部外网流量代理';
    }

    // UDP 策略开关（IPv6 UDP 拒止缺省视为开启）
    if (quicBlockEl) quicBlockEl.checked = !!data.quic_block;
    if (ipv6UDPBlockEl) ipv6UDPBlockEl.checked = data.ipv6_udp_block !== false;
    if (ipv6RejectEl) ipv6RejectEl.checked = !!data.ipv6_reject;
    if (bypassEnabledEl) bypassEnabledEl.checked = data.bypass_enabled !== false;
    if (udpStrictEl) udpStrictEl.checked = !!data.udp_strict;
    if (dnsTunnelEl) dnsTunnelEl.checked = data.dns_tunnel !== false;
    // IPv6 拒止关闭时，下面的 UDP 子项无意义，置灰
    if (udpRowIpv6UDP) udpRowIpv6UDP.classList.toggle('is-disabled', !data.ipv6_reject);
    // UDP 全量拒止依赖 QUIC 收口：后者关闭时该项不可用
    if (udpStrictRow) udpStrictRow.classList.toggle('is-disabled', !data.quic_block);
    // 这四个开关是独立配置（不随代理总开关变化）；它们对应的 iptables 规则只在代理运行时存在，
    // 因此用卡片右上角的状态栏说明当前是否真正生效。
    if (udpPolicyStatusEl) {
      const policyActive = !!data.enabled && !!data.running;
      udpPolicyStatusEl.textContent = policyActive ? '已启用' : '已停用';
      udpPolicyStatusEl.className = 'status-pill ' + (policyActive ? 'status-on' : 'status-off');
    }

    metricNode.textContent = data.node_name || '未配置节点';
    metricProto.textContent = data.protocol ? data.protocol.toUpperCase() : '--';
    if (metricServer) metricServer.textContent = data.server || '--';
    if (metricPort) metricPort.textContent = data.port ? `端口 ${data.port}` : '--';

    if (data.memory_rss_kb > 0) {
      const mb = (data.memory_rss_kb / 1024).toFixed(1);
      metricMemory.textContent = mb + ' MB';
    } else {
      metricMemory.textContent = data.running ? '< 35 MB' : '--';
    }

    if (data.latency_ms > 0) {
      metricLatency.textContent = data.latency_ms + ' ms';
      metricLatencyStatus.textContent = '连接通畅';
    } else if (data.latency_ms === -1) {
      metricLatency.textContent = '超时';
      metricLatencyStatus.textContent = '连接失败';
    }

    if (data.last_error) {
      showAlert('运行错误: ' + data.last_error);
    } else {
      showAlert('');
    }



    // Subscriptions & Nodes
    currentSubscriptions = data.subscriptions || [];
    currentNodes = data.nodes || [];
    activeNodeId = data.active_node_id || '';
    currentSubURL = data.sub_url || '';
    // 按照用户需求：输入框不自动回显历史链接，保持输入框干净
    renderNodeList(currentNodes, activeNodeId, currentSubURL, data.sub_updated_at, currentSubscriptions);

    // Active node details
    if (data.node_link) {
      if (!nodeInput.value && currentNodes.length <= 1) {
        nodeInput.value = data.node_link;
      }
      parsedDetails.hidden = false;
      dtProto.textContent = (data.protocol || '').toUpperCase();
      dtName.textContent = data.node_name || '';
      dtHost.textContent = data.server || '';
      dtPort.textContent = data.port || '';
    } else {
      parsedDetails.hidden = true;
    }

    // Bypass List
    currentBypassList = data.bypass_list || [];
    renderBypassTags(currentBypassList);
    if (bypassTextarea && !bypassInputDirty && document.activeElement !== bypassTextarea) {
      bypassTextarea.value = currentBypassList.join('\n');
    }

    // 链式代理状态与前置节点下拉同步
    renderChainState(data);
  }

  function renderChainState(data) {
    if (chainExitNameEl) {
      chainExitNameEl.textContent = data.node_name || '未选择';
    }
    if (chainToggleEl) {
      chainToggleEl.checked = !!data.chain_enabled;
    }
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
      const nodes = (data.nodes || []).filter(n => n.id !== data.active_node_id);
      const prevVal = data.chain_node_id || chainNodeSelect.value;
      chainNodeSelect.innerHTML = '';
      if (nodes.length === 0) {
        const opt = document.createElement('option');
        opt.value = '';
        opt.textContent = '暂无可用前置节点（需至少 2 个节点）';
        chainNodeSelect.appendChild(opt);
      } else {
        const placeholder = document.createElement('option');
        placeholder.value = '';
        placeholder.textContent = '请选择前置中转节点…';
        chainNodeSelect.appendChild(placeholder);
        nodes.forEach(n => {
          const opt = document.createElement('option');
          opt.value = n.id;
          const proto = (n.protocol || '').toUpperCase();
          opt.textContent = `[${proto}] ${n.name || n.server} (${n.server}:${n.port})`;
          chainNodeSelect.appendChild(opt);
        });
        if (prevVal && nodes.some(n => n.id === prevVal)) {
          chainNodeSelect.value = prevVal;
        }
      }
    }
  }

  function renderBypassTags(list) {
    if (!bypassCountEl || !bypassTagsContainer) return;
    bypassCountEl.textContent = String(list.length);
    if (!list || list.length === 0) {
      bypassTagsContainer.innerHTML = '<span class="empty-hint">暂未配置排除项，所有非大陆流量（智能分流）或全部流量（全局）将走代理</span>';
      return;
    }
    bypassTagsContainer.innerHTML = '';
    list.forEach(item => {
      const tag = document.createElement('span');
      const isIP = /^[\d\.\/]+$/.test(item) || item.includes(':');
      tag.className = 'bypass-tag' + (isIP ? ' bypass-tag-ip' : '');
      tag.innerHTML = `<span>${escapeHtml(item)}</span><button type="button" class="bypass-tag-del" data-item="${escapeHtml(item)}" title="移除此项">×</button>`;
      tag.querySelector('.bypass-tag-del').addEventListener('click', async (e) => {
        e.stopPropagation();
        await removeBypassItem(item);
      });
      bypassTagsContainer.appendChild(tag);
    });
  }

  async function saveBypassList(list) {
    if (saveBypassBtn) {
      saveBypassBtn.disabled = true;
      saveBypassBtn.textContent = '保存中…';
    }
    try {
      const res = await fetch('/air-api/proxy/bypass', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ bypass_list: list })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok) throw new Error(data.error || '保存失败');
      bypassInputDirty = false;
      await loadStatus();
      showAlert('代理排除名单已保存并即刻生效！');
      setTimeout(() => showAlert(''), 3000);
    } catch (e) {
      showAlert('保存排除名单失败: ' + e.message);
    } finally {
      if (saveBypassBtn) {
        saveBypassBtn.disabled = false;
        saveBypassBtn.innerHTML = '<svg class="ui-ico"><use href="#i-save"/></svg> 保存排除名单';
      }
    }
  }

  async function removeBypassItem(itemToRemove) {
    const updated = currentBypassList.filter(it => it !== itemToRemove);
    if (bypassTextarea) {
      bypassTextarea.value = updated.join('\n');
    }
    await saveBypassList(updated);
  }

  function setCategory(cat) {
    currentCategory = cat;
    localStorage.setItem('air-proxy-category', cat);
    if (catTabSub) catTabSub.classList.toggle('active', cat === 'sub');
    if (catTabCustom) catTabCustom.classList.toggle('active', cat === 'custom');
    if (catTabAll) catTabAll.classList.toggle('active', cat === 'all');

    if (subGroupBlock) subGroupBlock.style.display = (cat === 'sub' || cat === 'all') ? 'block' : 'none';
    if (customGroupBlock) customGroupBlock.style.display = (cat === 'custom' || cat === 'all') ? 'block' : 'none';
  }

  if (catTabSub) catTabSub.addEventListener('click', () => setCategory('sub'));
  if (catTabCustom) catTabCustom.addEventListener('click', () => setCategory('custom'));
  if (catTabAll) catTabAll.addEventListener('click', () => setCategory('all'));

  function createNodeItem(node, activeId, showTag) {
    const nodeId = node.id || node.ID || '';
    const nodeName = node.name || node.Name || '未命名节点';
    const nodeProto = node.protocol || node.Protocol || 'vless';
    const nodeServer = node.server || node.Server || '';
    const nodePort = node.port || node.Port || 0;
    const nodeLatency = node.latency_ms !== undefined ? node.latency_ms : (node.LatencyMS !== undefined ? node.LatencyMS : 0);
    const isSub = (node.source === 'subscription');

    const item = document.createElement('div');
    const isActive = nodeId && nodeId === activeId;
    item.className = 'node-item' + (isActive ? ' is-active' : '');
    item.dataset.id = nodeId;

    const protoClass = 'badge-' + nodeProto.toLowerCase();
    let latencyHtml = '<span class="latency-tag">未测试</span>';
    if (nodeLatency > 0) {
      const cls = nodeLatency < 200 ? 'latency-good' : nodeLatency < 500 ? 'latency-fair' : 'latency-bad';
      latencyHtml = `<span class="latency-tag ${cls}">${nodeLatency} ms</span>`;
    } else if (nodeLatency === -1) {
      latencyHtml = '<span class="latency-tag latency-bad">超时</span>';
    }

    const tagHtml = showTag ? (isSub ? '<span class="node-source-tag tag-sub">订阅</span>' : '<span class="node-source-tag tag-custom">单节点</span>') : '';

    item.innerHTML = `
      <div class="node-left">
        <div class="active-radio" title="${isActive ? '当前使用中' : '点击选择此节点'}" data-id="${nodeId}"></div>
        <span class="proto-badge ${protoClass}">${nodeProto.toUpperCase()}</span>
        <div class="node-info-text">
          <span class="node-name-text" title="点击重命名">${escapeHtml(nodeName)}${tagHtml}</span>
          <span class="node-endpoint-text">${escapeHtml(nodeServer)}:${nodePort}</span>
        </div>
      </div>
      <div class="node-right">
        ${latencyHtml}
        ${isActive ? '<span class="in-use-tag">使用中</span>' : `<button type="button" class="node-btn btn-select" data-id="${nodeId}">使用</button>`}
        <button type="button" class="node-btn btn-rename" data-id="${nodeId}" data-name="${escapeHtml(nodeName)}" title="重命名"><svg class="ui-ico"><use href="#i-edit"/></svg></button>
        <button type="button" class="node-btn btn-ping" data-id="${nodeId}" title="测速"><svg class="ui-ico"><use href="#i-bolt"/></svg></button>
        <button type="button" class="node-btn node-del-btn btn-del" data-id="${nodeId}" title="删除"><svg class="ui-ico"><use href="#i-trash"/></svg></button>
      </div>
    `;

    // 仅在点击左侧圆圈单选框时切换节点（卡片主体不再触发，杜绝误触）
    const radioEl = item.querySelector('.active-radio');
    if (radioEl) {
      radioEl.addEventListener('click', function(e) {
        e.stopPropagation();
        if (!isActive && nodeId) {
          selectNode(nodeId);
        }
      });
    }

    const nameTextEl = item.querySelector('.node-name-text');
    if (nameTextEl) {
      nameTextEl.addEventListener('click', (e) => {
        e.stopPropagation();
        renameNode(nodeId, nodeName);
      });
    }

    item.querySelector('.btn-select')?.addEventListener('click', (e) => {
      e.stopPropagation();
      selectNode(nodeId);
    });
    item.querySelector('.btn-rename')?.addEventListener('click', (e) => {
      e.stopPropagation();
      renameNode(nodeId, nodeName);
    });
    item.querySelector('.btn-ping')?.addEventListener('click', (e) => {
      e.stopPropagation();
      pingNode(nodeId);
    });
    item.querySelector('.btn-del')?.addEventListener('click', (e) => {
      e.stopPropagation();
      deleteNode(nodeId);
    });

    return item;
  }

  function formatSubTime(updatedAt) {
    if (!updatedAt) return '未更新';
    try {
      const d = new Date(updatedAt);
      if (isNaN(d.getTime())) return '未更新';
      return `${d.getMonth()+1}-${d.getDate()} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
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

  let isDraggingSub = false;
  let draggedCard = null;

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
      if (data && data.ok) {
        showAlert('已调整订阅顺序并保存');
      } else {
        showAlert('保存顺序失败: ' + (data && data.error ? data.error : '未知错误'));
      }
    } catch (e) {
      console.warn('保存订阅顺序失败:', e);
      showAlert('订阅顺序已在本地生效');
    }
  }

  function renderSubFolderCard(sub, subNodes, activeId) {
    const card = document.createElement('div');
    card.className = 'sub-folder-card';
    card.dataset.subId = sub.id;

    // 标记当前包含活跃节点的卡片高亮
    const hasActiveNode = subNodes.some(n => n.id === activeId);
    if (hasActiveNode) {
      card.classList.add('has-active');
    }

    // 严谨读取各自独立的折叠状态，绝不因为包含 active 节点擅自破坏用户手动折叠
    const isFolded = foldedSubIds.has(sub.id);
    if (isFolded) {
      card.classList.add('is-folded');
    }

    let domain = '';
    try {
      const u = new URL(sub.url);
      domain = u.hostname;
    } catch (_) {
      domain = sub.url ? (sub.url.slice(0, 32) + '…') : '自定义订阅';
    }

    const timeStr = formatSubTime(sub.updated_at);

    // Header
    const header = document.createElement('div');
    header.className = 'sub-folder-header';
    header.innerHTML = `
      <div class="sub-folder-left">
        <span class="sub-drag-handle" title="按住六点拖拽调整订阅前后顺序" aria-label="按住六点拖拽调整订阅前后顺序">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor"><circle cx="8" cy="6" r="1.5"/><circle cx="16" cy="6" r="1.5"/><circle cx="8" cy="12" r="1.5"/><circle cx="16" cy="12" r="1.5"/><circle cx="8" cy="18" r="1.5"/><circle cx="16" cy="18" r="1.5"/></svg>
        </span>
        <span class="sub-folder-toggle-icon" title="点击展开/折叠节点">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"></polyline></svg>
        </span>
        <div class="sub-folder-info">
          <div class="sub-folder-title-row">
            <span class="sub-folder-title" title="点击重命名">${escapeHtml(sub.name || '未命名订阅')}</span>
            <button type="button" class="btn-sub-inline-action btn-sub-rename" title="重命名此订阅">
              <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path></svg>
            </button>
            ${hasActiveNode ? '<span class="sub-active-badge">使用中</span>' : ''}
          </div>
          <div class="sub-folder-domain" title="${escapeHtml(sub.url || '')}">${escapeHtml(domain)}</div>
        </div>
      </div>
      <div class="sub-folder-right">
        <div class="sub-folder-meta">
          <span class="sub-folder-badge">${subNodes.length} 个节点</span>
          <span class="sub-folder-time">${escapeHtml(timeStr)}</span>
        </div>
        <div class="sub-folder-actions">
          <button type="button" class="btn-sub-inline-action btn-sub-ping" title="为此订阅测速（只测速，不切换活动节点）"><svg class="ui-ico"><use href="#i-bolt"/></svg> 测速</button>
          <button type="button" class="btn-sub-inline-action btn-sub-refresh" title="更新此订阅链接下的节点"><svg class="ui-ico"><use href="#i-refresh"/></svg> 更新</button>
          <button type="button" class="btn-sub-inline-action btn-sub-del" title="删除此订阅及其所有节点"><svg class="ui-ico"><use href="#i-trash"/></svg> 删除</button>
        </div>
      </div>
    `;

    // 折叠展开点击交互：严格独立，互不冲突
    header.addEventListener('click', function(e) {
      if (e.target.closest('button') || e.target.closest('.btn-sub-inline-action') || e.target.closest('.sub-drag-handle')) return;
      card.classList.toggle('is-folded');
      if (card.classList.contains('is-folded')) {
        foldedSubIds.add(sub.id);
      } else {
        foldedSubIds.delete(sub.id);
      }
      saveFoldedSubs();
    });

    // 严密防护：卡片非六点区域一律阻止拖拽，确保只能通过左边六个点拖拽
    card.addEventListener('dragstart', (e) => {
      if (!e.target.closest('.sub-drag-handle')) {
        e.preventDefault();
        return false;
      }
    });

    // 拖拽手柄原生拖拽（仅左侧六个点允许拖动）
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
    }

    // 卡片作为放置接收目标
    card.addEventListener('dragover', (e) => {
      e.preventDefault();
      if (!draggedCard || draggedCard === card) return;
      if (e.dataTransfer) {
        e.dataTransfer.dropEffect = 'move';
      }
      const rect = card.getBoundingClientRect();
      const midY = rect.top + rect.height / 2;
      if (e.clientY < midY) {
        card.classList.add('drag-over-top');
        card.classList.remove('drag-over-bottom');
      } else {
        card.classList.add('drag-over-bottom');
        card.classList.remove('drag-over-top');
      }
    });

    card.addEventListener('dragleave', () => {
      card.classList.remove('drag-over-top', 'drag-over-bottom');
    });

    card.addEventListener('drop', async (e) => {
      e.preventDefault();
      card.classList.remove('drag-over-top', 'drag-over-bottom');
      if (!draggedCard || draggedCard === card) return;

      const rect = card.getBoundingClientRect();
      const midY = rect.top + rect.height / 2;
      const parent = card.parentNode;
      if (parent) {
        if (e.clientY < midY) {
          parent.insertBefore(draggedCard, card);
        } else {
          parent.insertBefore(draggedCard, card.nextSibling);
        }
        await commitSubscriptionsOrderFromDOM();
      }
    });

    // 移动端 Touch 触摸拖动（手机触屏适配，严格仅由左侧六个点触发）
    if (dragHandle) {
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

        document.querySelectorAll('.sub-folder-card').forEach(c => {
          c.classList.remove('drag-over-top', 'drag-over-bottom');
        });

        if (targetCard && targetCard !== draggedCard) {
          touchTargetCard = targetCard;
          const rect = targetCard.getBoundingClientRect();
          const midY = rect.top + rect.height / 2;
          if (touch.clientY < midY) {
            targetCard.classList.add('drag-over-top');
          } else {
            targetCard.classList.add('drag-over-bottom');
          }
        } else {
          touchTargetCard = null;
        }
      }, { passive: false });

      const finishTouch = async () => {
        if (!draggedCard) return;
        if (isTouchMoving && touchTargetCard && touchTargetCard !== draggedCard) {
          const parent = touchTargetCard.parentNode;
          if (parent) {
            if (touchTargetCard.classList.contains('drag-over-top')) {
              parent.insertBefore(draggedCard, touchTargetCard);
            } else {
              parent.insertBefore(draggedCard, touchTargetCard.nextSibling);
            }
            await commitSubscriptionsOrderFromDOM();
          }
        }
        document.querySelectorAll('.sub-folder-card').forEach(c => {
          c.classList.remove('is-dragging', 'drag-over-top', 'drag-over-bottom');
        });
        draggedCard = null;
        touchTargetCard = null;
        isDraggingSub = false;
        isTouchMoving = false;
      };

      dragHandle.addEventListener('touchend', finishTouch);
      dragHandle.addEventListener('touchcancel', finishTouch);
    }

    // 按钮事件
    const btnRename = header.querySelector('.btn-sub-rename');
    const titleEl = header.querySelector('.sub-folder-title');
    if (btnRename) {
      btnRename.addEventListener('click', (e) => {
        e.stopPropagation();
        renameSubscription(sub.id, sub.name);
      });
    }
    if (titleEl) {
      titleEl.addEventListener('click', (e) => {
        e.stopPropagation();
        renameSubscription(sub.id, sub.name);
      });
    }

    const btnPing = header.querySelector('.btn-sub-ping');
    if (btnPing) {
      btnPing.addEventListener('click', async (e) => {
        e.stopPropagation();
        await pingSubscription(sub.id, sub.name, btnPing);
      });
    }

    const btnRefresh = header.querySelector('.btn-sub-refresh');
    if (btnRefresh) {
      btnRefresh.addEventListener('click', async (e) => {
        e.stopPropagation();
        await updateSingleSubscription(sub.id, sub.name, sub.url, btnRefresh);
      });
    }

    const btnDel = header.querySelector('.btn-sub-del');
    if (btnDel) {
      btnDel.addEventListener('click', async (e) => {
        e.stopPropagation();
        await deleteSubscription(sub.id, sub.name, subNodes.length);
      });
    }

    // Body (Node list)
    const body = document.createElement('div');
    body.className = 'sub-folder-body';
    if (subNodes.length === 0) {
      body.innerHTML = '<div class="empty-nodes">该订阅下暂无节点，请点击“更新”重新拉取</div>';
    } else {
      subNodes.forEach(node => {
        body.appendChild(createNodeItem(node, activeId, false));
      });
    }

    const collapseWrap = document.createElement('div');
    collapseWrap.className = 'sub-folder-collapse';
    collapseWrap.appendChild(body);

    card.appendChild(header);
    card.appendChild(collapseWrap);
    return card;
  }

  function renderNodeList(nodes, activeId, subURL, subUpdatedAt, subscriptions) {
    if (nodeCountEl) nodeCountEl.textContent = String((nodes || []).length);
    const subNodes = (nodes || []).filter(n => n.source === 'subscription');
    const customNodes = (nodes || []).filter(n => n.source !== 'subscription');

    if (subNodeCountEl) subNodeCountEl.textContent = String(subNodes.length);
    if (customNodeCountEl) customNodeCountEl.textContent = String(customNodes.length);

    let subsList = (subscriptions && subscriptions.length > 0) ? subscriptions : currentSubscriptions;
    // 如果本地有用户保存的排序顺序，优先对齐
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
    if (subsSummaryMeta) {
      subsSummaryMeta.textContent = `${subsList.length} 个订阅源 · 共 ${subNodes.length} 个节点`;
    }

    // 兼容原单订阅信息展示（若仍有元素）
    if (subUrlDisplay) {
      if (subsList.length > 1) {
        subUrlDisplay.textContent = `共 ${subsList.length} 个订阅源`;
        subUrlDisplay.title = subsList.map(s => s.name + ': ' + s.url).join('\n');
      } else if (subsList.length === 1) {
        subUrlDisplay.textContent = subsList[0].url || subURL || '已配置 1 个订阅';
        subUrlDisplay.title = subsList[0].url || subURL;
      } else if (subURL) {
        subUrlDisplay.textContent = subURL;
        subUrlDisplay.title = subURL;
      } else {
        subUrlDisplay.textContent = '未配置订阅链接';
        subUrlDisplay.title = '暂未配置订阅链接，请在上方输入订阅 URL 进行拉取';
      }
    }

    if (subTimeDisplay) {
      if (subUpdatedAt) {
        subTimeDisplay.textContent = `更新于 ${formatSubTime(subUpdatedAt)}`;
      } else {
        subTimeDisplay.textContent = subNodes.length > 0 ? '已导入' : '--';
      }
    }

    // Auto set category if empty
    if (subNodes.length === 0 && customNodes.length > 0 && currentCategory === 'sub') {
      setCategory('custom');
    } else if (customNodes.length === 0 && subNodes.length > 0 && currentCategory === 'custom') {
      setCategory('sub');
    } else {
      setCategory(currentCategory);
    }

    // Render Subscriptions & Sub Nodes (Multi-folder mode)
    const targetSubContainer = subFoldersContainer || subNodesContainer;
    if (targetSubContainer && !isDraggingSub) {
      targetSubContainer.innerHTML = '';
      if (subsList.length === 0 && subNodes.length === 0) {
        targetSubContainer.innerHTML = '<div class="empty-nodes">暂无订阅，请在上方“订阅链接”中输入 URL 并点击拉取</div>';
      } else if (subsList.length > 0) {
        subsList.forEach(sub => {
          // 匹配属于该订阅的节点，兜底：如果只有一个订阅，未打 tag 的节点也归属该订阅
          const matchedNodes = subNodes.filter(n => n.sub_id === sub.id || (!n.sub_id && subsList.length === 1));
          targetSubContainer.appendChild(renderSubFolderCard(sub, matchedNodes, activeId));
        });

        // 检查是否有未归属任何已知订阅的孤儿订阅节点
        const orphanNodes = subNodes.filter(n => n.sub_id && !subsList.some(s => s.id === n.sub_id));
        if (orphanNodes.length > 0) {
          const orphanSub = {
            id: 'orphan',
            name: '其他订阅节点',
            url: '',
            updated_at: ''
          };
          targetSubContainer.appendChild(renderSubFolderCard(orphanSub, orphanNodes, activeId));
        }
      } else {
        // 没有订阅元数据但有订阅节点（旧数据兼容兜底卡片）
        const fallbackSub = {
          id: 'legacy-sub',
          name: '默认订阅',
          url: subURL || '',
          updated_at: subUpdatedAt || ''
        };
        targetSubContainer.appendChild(renderSubFolderCard(fallbackSub, subNodes, activeId));
      }
    }

    // Render Custom Nodes
    if (customNodesContainer) {
      customNodesContainer.innerHTML = '';
      if (customNodes.length === 0) {
        customNodesContainer.innerHTML = '<div class="empty-nodes">暂无自定义节点，可在上方粘贴单节点分享链接导入</div>';
      } else {
        customNodes.forEach(node => {
          customNodesContainer.appendChild(createNodeItem(node, activeId, currentCategory === 'all'));
        });
      }
    }

    // Fallback for legacy nodes container
    if (nodesContainer) {
      nodesContainer.innerHTML = '';
      (nodes || []).forEach(node => {
        nodesContainer.appendChild(createNodeItem(node, activeId, true));
      });
    }
  }

  function escapeHtml(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  async function selectNode(id) {
    if (!id) {
      showAlert('切换节点失败: 缺少节点 ID');
      return;
    }
    showAlert('正在切换节点…');
    try {
      const res = await fetch('/air-api/proxy/node/select', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok) throw new Error(data.error || '切换失败');
      await loadStatus();
      showAlert('');
    } catch (e) {
      showAlert('切换节点失败: ' + e.message);
    }
  }

  async function renameNode(id, currentName) {
    if (!id) return;
    const newName = await airPrompt({ title: '请输入新的节点名称：', defaultValue: currentName || '', confirmText: '保存' });
    if (!newName || newName.trim() === '' || newName.trim() === currentName) return;
    showAlert('正在重命名节点…');
    try {
      const res = await fetch('/air-api/proxy/node/rename', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id, name: newName.trim() })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok) throw new Error(data.error || '重命名失败');
      await loadStatus();
      showAlert('');
    } catch (e) {
      showAlert('重命名失败: ' + e.message);
    }
  }

  async function deleteNode(id) {
    if (!id) {
      showAlert('删除节点失败: 缺少节点 ID');
      return;
    }
    if (!await airConfirm({ title: '确定要删除该节点吗？', confirmText: '删除' })) return;
    try {
      const res = await fetch('/air-api/proxy/node/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok) throw new Error(data.error || '删除失败');
      await loadStatus();
    } catch (e) {
      showAlert('删除节点失败: ' + e.message);
    }
  }

  async function pingNode(id) {
    const nodeEls = document.querySelectorAll(`[data-id="${id}"]`);
    nodeEls.forEach(el => {
      const tag = el.querySelector('.latency-tag');
      if (tag) tag.textContent = '测试中…';
    });
    try {
      const res = await fetch('/air-api/proxy/test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id })
      });
      const data = await parseResponseJSON(res);
      await loadStatus();
    } catch (e) {
      showAlert('测速失败: ' + e.message);
    }
  }

  async function switchRoutingMode(mode) {
    showAlert('正在更新分流模式…');
    try {
      const res = await fetch('/air-api/proxy/mode', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok) throw new Error(data.error || '设置失败');
      await loadStatus();
      showAlert('');
    } catch (e) {
      showAlert('切换分流模式失败: ' + e.message);
    }
  }

  // UDP 策略（两个独立开关）
  async function updateUDPPolicy(payload, fallback) {
    showAlert('正在应用 UDP 策略…');
    try {
      const res = await fetch('/air-api/proxy/udp', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await parseResponseJSON(res);
      if (!res.ok) throw new Error(data.error || '设置失败');
      await loadStatus();
      showAlert('');
    } catch (e) {
      showAlert('应用 UDP 策略失败: ' + e.message);
      if (fallback) fallback();
    }
  }

  // 排除名单总开关
  if (bypassEnabledEl) {
    bypassEnabledEl.addEventListener('change', async function() {
      const target = bypassEnabledEl.checked;
      showAlert('正在应用排除名单开关…');
      try {
        const res = await fetch('/air-api/proxy/bypass', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ bypass_enabled: target })
        });
        const data = await parseResponseJSON(res);
        if (!res.ok) throw new Error(data.error || '设置失败');
        await loadStatus();
        showAlert('');
      } catch (e) {
        showAlert('切换排除名单开关失败: ' + e.message);
        bypassEnabledEl.checked = !target;
      }
    });
  }

  // DNS 隧道解析：境外域名解析是否经代理隧道（独立开关）
  if (dnsTunnelEl) {
    dnsTunnelEl.addEventListener('change', function() {
      const target = dnsTunnelEl.checked;
      updateUDPPolicy({ dns_tunnel: target }, function() { dnsTunnelEl.checked = !target; });
    });
  }

  // UDP 全量拒止：拒止下游全部 UDP（依赖 QUIC 收口）
  if (udpStrictEl) {
    udpStrictEl.addEventListener('change', function() {
      const target = udpStrictEl.checked;
      updateUDPPolicy({ udp_strict: target }, function() { udpStrictEl.checked = !target; });
    });
  }

  if (ipv6RejectEl) {
    ipv6RejectEl.addEventListener('change', function() {
      const target = ipv6RejectEl.checked;
      updateUDPPolicy({ ipv6_reject: target }, function() { ipv6RejectEl.checked = !target; });
    });
  }

  if (quicBlockEl) {
    quicBlockEl.addEventListener('change', function() {
      const target = quicBlockEl.checked;
      updateUDPPolicy({ quic_block: target }, function() { quicBlockEl.checked = !target; });
    });
  }

  if (ipv6UDPBlockEl) {
    ipv6UDPBlockEl.addEventListener('change', function() {
      const target = ipv6UDPBlockEl.checked;
      updateUDPPolicy({ ipv6_udp_block: target }, function() { ipv6UDPBlockEl.checked = !target; });
    });
  }

  // Routing mode card clicks
  if (modeCardBypass) modeCardBypass.addEventListener('click', () => { switchRoutingMode('bypass_cn'); });
  if (modeCardGlobal) modeCardGlobal.addEventListener('click', () => { switchRoutingMode('global'); });

  // Toggle switch
  toggleEl.addEventListener('change', async function() {
    if (isUpdating) return;
    const targetState = toggleEl.checked;
    statusTextEl.textContent = targetState ? '启动中...' : '停止中...';
    statusTextEl.className = 'status-pill status-transition';

    try {
      const res = await fetch('/air-api/proxy/toggle', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: targetState })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok) throw new Error(data.error || '操作失败');
      await loadStatus();
    } catch (e) {
      showAlert('切换代理状态失败: ' + e.message);
      toggleEl.checked = !targetState;
      statusTextEl.textContent = toggleEl.checked ? '运行中' : '已停用';
      statusTextEl.className = toggleEl.checked ? 'status-pill status-on' : 'status-pill status-off';
    }
  });

  // Tab switching
  tabBtnLink.addEventListener('click', () => {
    tabBtnLink.classList.add('active');
    tabBtnSub.classList.remove('active');
    paneLink.style.display = 'block';
    paneSub.style.display = 'none';
  });

  tabBtnSub.addEventListener('click', () => {
    tabBtnSub.classList.add('active');
    tabBtnLink.classList.remove('active');
    paneSub.style.display = 'block';
    paneLink.style.display = 'none';
  });

  // Save / Import text nodes
  saveBtn.addEventListener('click', async function() {
    const raw = nodeInput.value.trim();
    if (!raw) {
      showAlert('请粘贴节点分享链接或 Base64 订阅内容');
      return;
    }
    saveBtn.disabled = true;
    saveBtn.textContent = '正在解析与导入…';
    showAlert('');

    try {
      const res = await fetch('/air-api/proxy/node', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: raw })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok) throw new Error(data.error || '导入失败');
      await loadStatus();
      setCategory('custom');
      showAlert(`成功导入 ${data.added_count || 1} 个自定义节点`);
      setTimeout(() => showAlert(''), 3000);
    } catch (e) {
      showAlert('导入节点失败: ' + e.message);
    } finally {
      saveBtn.disabled = false;
      saveBtn.textContent = '添加自定义节点';
    }
  });

  // Fetch subscription URL
  fetchSubBtn.addEventListener('click', async function() {
    const subUrl = subUrlInput.value.trim();
    if (!subUrl) {
      showAlert('请输入有效的订阅链接');
      return;
    }
    fetchSubBtn.disabled = true;
    fetchSubBtn.textContent = '正在拉取…';
    showAlert('');

    try {
      const res = await fetch('/air-api/proxy/node', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sub_url: subUrl })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok) throw new Error(data.error || '拉取失败');
      if (subUrlInput) {
        subUrlInput.value = ''; // 拉取完链接立即清空输入框
      }
      await loadStatus();
      setCategory('sub');
      showAlert(`订阅拉取成功！已保存并更新 ${data.added_count || 0} 个节点`);
      setTimeout(() => showAlert(''), 4000);
    } catch (e) {
      showAlert('拉取订阅失败: ' + e.message);
    } finally {
      fetchSubBtn.disabled = false;
      fetchSubBtn.textContent = '拉取订阅';
    }
  });



  // 单订阅独立操作：纯测速（用户明确要求：测速彻底不选优，只测速刷新延迟！）
  async function pingSubscription(subId, subName, btn) {
    if (btn) {
      btn.disabled = true;
      btn.textContent = '测速中…';
    }
    showAlert(`正在对订阅【${subName || '指定订阅'}】的所有节点进行测速…`);
    try {
      const res = await fetch('/air-api/proxy/sub/auto-best', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sub_id: subId, select_best: false }) // 绝不自动切换活动节点
      });
      const data = await parseResponseJSON(res);
      if (!res.ok || !data.ok) throw new Error(data.error || '测速失败');
      await loadStatus();
      showAlert(`【${subName}】测速完成！各节点延迟已刷新`);
      setTimeout(() => showAlert(''), 4000);
    } catch (e) {
      showAlert('测速失败: ' + e.message);
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = '<svg class="ui-ico"><use href="#i-bolt"/></svg> 测速';
      }
    }
  }

  // 单订阅独立操作：更新该订阅（若开启自动选优则在刷新节点后自动选择最优）
  async function updateSingleSubscription(subId, subName, subUrl, btn) {
    if (btn) {
      btn.disabled = true;
      btn.textContent = '更新中…';
    }
    showAlert(`正在更新订阅【${subName || '指定订阅'}】…`);
    try {
      const res = await fetch('/air-api/proxy/sub/update', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sub_id: subId, sub_url: subUrl })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok || !data.ok) throw new Error(data.error || '更新失败');
      await loadStatus();
      setCategory('sub');

      showAlert(`订阅【${subName}】已更新！已同步 ${data.added_count || 0} 个节点（旧节点已替换）`);
      setTimeout(() => showAlert(''), 4000);
    } catch (e) {
      showAlert('更新订阅失败: ' + e.message);
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = '<svg class="ui-ico"><use href="#i-refresh"/></svg> 更新';
      }
    }
  }

  // 单订阅独立操作：重命名
  async function renameSubscription(subId, currentName) {
    const newName = await airPrompt({ title: '请输入该订阅的新名称：', defaultValue: currentName || '', confirmText: '保存' });
    if (!newName || newName.trim() === '' || newName.trim() === currentName) return;
    showAlert('正在重命名订阅…');
    try {
      const res = await fetch('/air-api/proxy/sub/rename', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sub_id: subId, name: newName.trim() })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok || !data.ok) throw new Error(data.error || '重命名失败');
      await loadStatus();
      showAlert(`订阅已重命名为：${newName.trim()}`);
      setTimeout(() => showAlert(''), 3000);
    } catch (e) {
      showAlert('重命名订阅失败: ' + e.message);
    }
  }

  // 单订阅独立操作：删除该订阅及其所有节点
  async function deleteSubscription(subId, subName, nodeCount) {
    const ok = await airConfirm({
      title: `确定要删除订阅【${subName || '此订阅'}】吗？`,
      message: `将同时删除该订阅下的全部 ${nodeCount} 个节点。其他订阅和自定义节点不会受影响。`,
      confirmText: '删除订阅'
    });
    if (!ok) return;
    showAlert('正在删除订阅…');
    try {
      const res = await fetch('/air-api/proxy/sub/delete', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sub_id: subId })
      });
      const data = await parseResponseJSON(res);
      if (!res.ok || !data.ok) throw new Error(data.error || '删除失败');
      await loadStatus();
      showAlert(`已成功删除订阅【${subName}】`);
      setTimeout(() => showAlert(''), 3000);
    } catch (e) {
      showAlert('删除订阅失败: ' + e.message);
    }
  }



  // 全部测速（用户明确要求：测速彻底不选优，只测速刷新延迟！）
  const targetBtnPingAll = document.getElementById('btn-sub-ping-all');
  if (targetBtnPingAll) {
    targetBtnPingAll.addEventListener('click', async function() {
      targetBtnPingAll.disabled = true;
      targetBtnPingAll.textContent = '测速中…';
      showAlert('正在对所有订阅节点并发测速…');
      try {
        const res = await fetch('/air-api/proxy/sub/auto-best', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ select_best: false }) // 绝不自动切换活动节点
        });
        const data = await parseResponseJSON(res);
        if (!res.ok || !data.ok) throw new Error(data.error || '测速失败');
        await loadStatus();
        showAlert('全部测速完成！所有订阅节点延迟已刷新');
        setTimeout(() => showAlert(''), 4000);
      } catch (e) {
        showAlert('全部测速失败: ' + e.message);
      } finally {
        targetBtnPingAll.disabled = false;
        targetBtnPingAll.innerHTML = '<svg class="ui-ico"><use href="#i-bolt"/></svg> 全部测速';
      }
    });
  }

  // 多订阅全局总览操作：全部全量更新（若开启自动选优，则更新后自动选择最优）
  if (btnSubUpdate) {
    btnSubUpdate.addEventListener('click', async function() {
      if (currentSubscriptions.length === 0) {
        showAlert('暂无已保存的订阅，请先在上方输入订阅 URL 并拉取');
        return;
      }
      btnSubUpdate.disabled = true;
      btnSubUpdate.textContent = '全部更新中…';
      showAlert(`正在依次更新全部 ${currentSubscriptions.length} 个订阅源（节点将同步至最新）…`);
      try {
        const res = await fetch('/air-api/proxy/sub/update-all', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' }
        });
        const data = await parseResponseJSON(res);
        if (!res.ok || !data.ok) throw new Error(data.error || '更新失败');
        await loadStatus();
        setCategory('sub');

        showAlert(`全部订阅更新完成！共更新 ${data.total_updated_subs || 0} 个订阅，总计 ${data.total_nodes || 0} 个节点`);
        setTimeout(() => showAlert(''), 4500);
      } catch (e) {
        showAlert('全部更新失败: ' + e.message);
      } finally {
        btnSubUpdate.disabled = false;
        btnSubUpdate.innerHTML = '<svg class="ui-ico"><use href="#i-refresh"/></svg> 全部更新';
      }
    });
  }

  // 多订阅全局总览操作：清空所有订阅
  if (btnSubClear) {
    btnSubClear.addEventListener('click', async function() {
      if (!await airConfirm({
        title: '确定要清空所有订阅及其节点吗？',
        message: '此操作将清空所有已保存的订阅源和订阅节点，不会影响您手动添加的自定义节点。',
        confirmText: '清空所有订阅'
      })) return;
      btnSubClear.disabled = true;
      try {
        const res = await fetch('/air-api/proxy/sub/clear', { method: 'POST' });
        const data = await parseResponseJSON(res);
        if (!res.ok) throw new Error(data.error || '清空失败');
        await loadStatus();
        showAlert('已清空所有订阅及节点');
        setTimeout(() => showAlert(''), 3000);
      } catch (e) {
        showAlert('清空订阅失败: ' + e.message);
      } finally {
        btnSubClear.disabled = false;
      }
    });
  }

  // 自定义节点操作：全部测速
  if (btnCustomPingAll) {
    btnCustomPingAll.addEventListener('click', async function() {
      btnCustomPingAll.disabled = true;
      btnCustomPingAll.textContent = '测速中…';
      try {
        await fetch('/air-api/proxy/test-all', { method: 'POST' });
        await loadStatus();
      } catch (e) {
        showAlert('测速失败: ' + e.message);
      } finally {
        btnCustomPingAll.disabled = false;
        btnCustomPingAll.innerHTML = '<svg class="ui-ico"><use href="#i-bolt"/></svg> 全部测速';
      }
    });
  }

  // 自定义节点操作：清空自定义
  if (btnCustomClear) {
    btnCustomClear.addEventListener('click', async function() {
      if (!await airConfirm({
        title: '确定要清空所有自定义单节点吗？此操作不会影响订阅池节点。',
        confirmText: '清空自定义'
      })) return;
      btnCustomClear.disabled = true;
      try {
        const res = await fetch('/air-api/proxy/custom/clear', { method: 'POST' });
        const data = await parseResponseJSON(res);
        if (!res.ok) throw new Error(data.error || '清空失败');
        await loadStatus();
        showAlert('已清空所有自定义单节点');
        setTimeout(() => showAlert(''), 3000);
      } catch (e) {
        showAlert('清空自定义节点失败: ' + e.message);
      } finally {
        btnCustomClear.disabled = false;
      }
    });
  }

  clearBtn.addEventListener('click', function() {
    nodeInput.value = '';
  });

  // Test current node latency
  testBtn.addEventListener('click', async function() {
    testBtn.disabled = true;
    metricLatency.textContent = '测试中...';
    metricLatencyStatus.textContent = '正在连接...';

    try {
      const res = await fetch('/air-api/proxy/test', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({})
      });
      const data = await parseResponseJSON(res);
      if (data.ok && data.latency_ms >= 0) {
        metricLatency.textContent = data.latency_ms + ' ms';
        metricLatencyStatus.textContent = '连接通畅';
      } else {
        metricLatency.textContent = '超时';
        metricLatencyStatus.textContent = data.error || '连接失败';
      }
      await loadStatus();
    } catch (e) {
      metricLatency.textContent = '失败';
      metricLatencyStatus.textContent = e.message;
    } finally {
      testBtn.disabled = false;
    }
  });

  // Ping all nodes (if present)
  if (pingAllBtn) {
    pingAllBtn.addEventListener('click', async function() {
      pingAllBtn.disabled = true;
      pingAllBtn.textContent = '测速中…';
      try {
        await fetch('/air-api/proxy/test-all', { method: 'POST' });
        await loadStatus();
      } catch (e) {
        showAlert('全部测速失败: ' + e.message);
      } finally {
        pingAllBtn.disabled = false;
        pingAllBtn.innerHTML = '<svg class="ui-ico"><use href="#i-bolt"/></svg> 全部测速';
      }
    });
  }

  // Clear all nodes (if present)
  if (clearAllBtn) {
    clearAllBtn.addEventListener('click', async function() {
      if (!await airConfirm({ title: '确定要清空所有节点吗？清空后将停止代理转发。', confirmText: '清空节点' })) return;
      clearAllBtn.disabled = true;
      try {
        await fetch('/air-api/proxy/node/clear', { method: 'POST' });
        await loadStatus();
      } catch (e) {
        showAlert('清空节点失败: ' + e.message);
      } finally {
        clearAllBtn.disabled = false;
      }
    });
  }

  // Bypass list event bindings
  if (bypassTextarea) {
    bypassTextarea.addEventListener('input', () => {
      bypassInputDirty = true;
    });
  }

  if (saveBypassBtn) {
    saveBypassBtn.addEventListener('click', async () => {
      const raw = bypassTextarea ? bypassTextarea.value : '';
      const items = raw.split(/[\r\n,]+/).map(s => s.trim()).filter(Boolean);
      await saveBypassList(items);
    });
  }

  if (clearBypassBtn) {
    clearBypassBtn.addEventListener('click', () => {
      if (bypassTextarea) {
        bypassTextarea.value = '';
      }
      bypassInputDirty = true;
    });
  }

  async function saveChainConfig(enabled) {
    const nodeId = chainNodeSelect ? chainNodeSelect.value : '';
    if (enabled && !nodeId) {
      showAlert('请先选择一个前置中转节点');
      if (chainToggleEl) chainToggleEl.checked = false;
      return;
    }
    if (chainSaveBtn) {
      chainSaveBtn.disabled = true;
      chainSaveBtn.textContent = '应用中…';
    }
    try {
      const res = await fetch('/air-api/proxy/chain', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: !!enabled, node_id: nodeId })
      });
      const data = await res.json();
      if (!res.ok || !data.ok) {
        throw new Error(data.error || ('HTTP ' + res.status));
      }
      showAlert('');
      await loadStatus();
    } catch (e) {
      showAlert('链式代理配置失败: ' + e.message);
      await loadStatus();
    } finally {
      if (chainSaveBtn) {
        chainSaveBtn.disabled = false;
        chainSaveBtn.textContent = '应用配置';
      }
    }
  }

  if (chainToggleEl) {
    chainToggleEl.addEventListener('change', () => {
      saveChainConfig(chainToggleEl.checked);
    });
  }

  if (chainSaveBtn) {
    chainSaveBtn.addEventListener('click', () => {
      const enabled = chainToggleEl ? chainToggleEl.checked : true;
      saveChainConfig(enabled);
    });
  }

  // 进阶卡片折叠/展开交互（记住状态，减少纵向滚动）
  document.querySelectorAll('.proxy-card.is-collapsible').forEach(card => {
    const key = 'air-proxy-fold-' + (card.id || '');
    const saved = localStorage.getItem(key);
    // 默认收起 UDP/IPv6 与排除名单，链式代理若未保存也默认收起
    if (saved === 'open') {
      card.classList.remove('is-collapsed');
    } else {
      card.classList.add('is-collapsed');
    }
    const header = card.querySelector('.card-title-row');
    if (header) {
      header.addEventListener('click', (e) => {
        if (e.target.closest('button, input, label, select, a')) return;
        const nextCollapsed = !card.classList.contains('is-collapsed');
        card.classList.toggle('is-collapsed', nextCollapsed);
        localStorage.setItem(key, nextCollapsed ? 'closed' : 'open');
      });
    }
  });

  // Initial load & poll
  loadStatus();
  setInterval(function(){const _s=document.getElementById('proxyweb-section');if((!_s||!_s.hidden)&&!document.hidden)loadStatus();},15000);
})();
