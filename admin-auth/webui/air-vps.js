(function () {
  'use strict';

  var initialized = false;
  var currentLink = '';

  function $(id) {
    return document.getElementById(id);
  }

  function setOutput(text) {
    var out = $('vps-output');
    if (out) out.textContent = text || '';
  }

  function setLoading(busy) {
    document.querySelectorAll('#vpsweb-section .vps-btn').forEach(function (btn) {
      btn.disabled = !!busy;
    });
  }

  function renderStatus(d) {
    if (!d) return;
    var badge = $('vps-status-pill');
    if (!d.configured) {
      $('vps-stat-host').textContent = '未配置';
      $('vps-stat-latency').textContent = '--';
      $('vps-stat-sb').textContent = '--';
      $('vps-stat-traffic').textContent = '--';
      if (badge) {
        badge.textContent = '未配置';
        badge.className = 'pill neutral';
      }
      return;
    }

    $('vps-stat-host').textContent = d.host;
    $('vps-stat-latency').textContent = d.latency_ms >= 0 ? d.latency_ms + ' ms' : '超时';
    if (d.sing_box) {
      $('vps-stat-sb').textContent = d.sing_box === 'active' ? '运行中' : d.sing_box;
    } else {
      $('vps-stat-sb').textContent = d.proxy_open ? '443 通畅' : '端口异常';
    }
    if (d.traffic_month) {
      $('vps-stat-traffic').textContent = d.traffic_month;
    }

    if (badge) {
      if (d.proxy_open) {
        badge.textContent = d.bbr ? ('在线 · ' + d.bbr.toUpperCase()) : '在线';
        badge.className = 'pill success';
      } else {
        badge.textContent = '连接超时';
        badge.className = 'pill danger';
      }
    }
  }

  function loadConfig() {
    return fetch('/air-api/vps/config', { cache: 'no-store' })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (!d || !d.ok) return;
        $('vps-cfg-name').value = d.name || '';
        $('vps-cfg-host').value = d.host || '';
        $('vps-cfg-ssh-port').value = d.ssh_port || 22;
        $('vps-cfg-proxy-port').value = d.proxy_port || 443;
        $('vps-cfg-user').value = d.username || 'azureuser';
        $('vps-cfg-pass').value = '';
        $('vps-cfg-pass').placeholder = d.has_password ? '已保存（留空则不修改）' : '输入 SSH 密码';
        var sshCmdEl = $('vps-cmd-ssh');
        if (sshCmdEl && d.host) {
          sshCmdEl.textContent = 'ssh ' + (d.username || 'azureuser') + '@' + d.host;
        }
      })
      .catch(function () {});
  }

  function loadStatus(withDetail) {
    var url = '/air-api/vps/status' + (withDetail ? '?detail=1' : '');
    if (withDetail) setOutput('正在连接服务器读取状态...');
    return fetch(url, { cache: 'no-store' })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        renderStatus(d);
        if (withDetail) {
          if (d.error) {
            setOutput('读取失败: ' + d.error);
          } else if (d.configured) {
            var lines = [
              '主机: ' + d.host + '  (443 延迟: ' + (d.latency_ms >= 0 ? d.latency_ms + ' ms' : '超时') + ')',
              'sing-box: ' + (d.sing_box || '--') + '  |  BBR: ' + (d.bbr || '--'),
              '运行时间: ' + (d.uptime || '--'),
              '本月流量: ' + (d.traffic_month || '--')
            ];
            setOutput(lines.join('\n'));
          }
        }
      })
      .catch(function (e) {
        if (withDetail) setOutput('请求失败: ' + e.message);
      });
  }

  async function execAction(action, label, extra) {
    if (action === 'sys_update') {
      if (!await airConfirm({ title: '确定在服务器上执行系统更新 (apt upgrade) 吗？', confirmText: '执行更新' })) return;
    }
    if (action === 'restart_singbox') {
      if (!await airConfirm({ title: '确定重启 sing-box 吗？期间代理会短暂中断 1~2 秒。', confirmText: '重启' })) return;
    }
    setLoading(true);
    setOutput('正在执行「' + label + '」...');
    var body = Object.assign({ action: action }, extra || {});
    fetch('/air-api/vps/exec', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (!d) {
          setOutput('未收到响应');
          return;
        }
        var text = d.output || '';
        if (d.error) {
          text = (text ? text + '\n\n' : '') + '错误: ' + d.error;
        }
        if (action === 'sync_node' && d.ok && d.synced) {
          text = '已同步为当前设备活动节点并重载 Xray。\n\n' + text;
        }
        setOutput(text || '执行完成');
        var linkBar = $('vps-link-bar');
        if (d.link) {
          currentLink = d.link;
          $('vps-link-text').textContent = d.link;
          if (linkBar) linkBar.hidden = false;
        }
        if (action === 'restart_singbox') {
          loadStatus(false);
        }
      })
      .catch(function (e) {
        setOutput('请求异常: ' + e.message);
      })
      .finally(function () {
        setLoading(false);
      });
  }

  function saveConfig() {
    var payload = {
      name: $('vps-cfg-name').value.trim(),
      host: $('vps-cfg-host').value.trim(),
      ssh_port: parseInt($('vps-cfg-ssh-port').value, 10) || 22,
      proxy_port: parseInt($('vps-cfg-proxy-port').value, 10) || 443,
      username: $('vps-cfg-user').value.trim(),
      password: $('vps-cfg-pass').value
    };
    if (!payload.host) {
      setOutput('请填写服务器 IP');
      return;
    }
    setLoading(true);
    fetch('/air-api/vps/config', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (d && d.ok) {
          $('vps-cfg-pass').value = '';
          $('vps-cfg-pass').placeholder = d.has_password ? '已保存（留空则不修改）' : '输入 SSH 密码';
          setOutput('服务器配置已保存。');
          loadStatus(true);
        } else {
          setOutput('保存失败: ' + ((d && d.error) || '未知错误'));
        }
      })
      .catch(function (e) {
        setOutput('保存异常: ' + e.message);
      })
      .finally(function () {
        setLoading(false);
      });
  }

  function copyText(text, btn) {
    if (!text) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        if (btn) {
          var old = btn.textContent;
          btn.textContent = '已复制';
          setTimeout(function () { btn.textContent = old; }, 1200);
        }
      });
    } else {
      var ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); } catch (e) {}
      ta.remove();
      if (btn) {
        var old = btn.textContent;
        btn.textContent = '已复制';
        setTimeout(function () { btn.textContent = old; }, 1200);
      }
    }
  }

  function bindEvents() {
    if (initialized) return;
    initialized = true;

    var sec = $('vpsweb-section');
    if (!sec) return;

    sec.querySelectorAll('[data-vps-action]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        execAction(btn.dataset.vpsAction, btn.textContent.trim());
      });
    });

    $('vps-btn-refresh').addEventListener('click', function () {
      loadStatus(true);
    });
    var sniBtn = $('vps-btn-switch-sni');
    if (sniBtn) {
      sniBtn.addEventListener('click', async function () {
        var sni = $('vps-sni-select').value;
        if (!await airConfirm({ title: '确定将伪装域名切换为 ' + sni + ' 并重启 sing-box 吗？', confirmText: '切换' })) return;
        execAction('switch_sni', '切换 SNI (' + sni + ')', { sni: sni });
      });
    }
    $('vps-btn-save').addEventListener('click', saveConfig);
    $('vps-btn-clear').addEventListener('click', function () {
      setOutput('');
    });
    $('vps-btn-copy-out').addEventListener('click', function () {
      copyText($('vps-output').textContent, this);
    });
    $('vps-btn-copy-link').addEventListener('click', function () {
      copyText(currentLink, this);
    });

    sec.querySelectorAll('[data-copy-target]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var target = $(btn.dataset.copyTarget);
        if (target) copyText(target.textContent.trim(), btn);
      });
    });

    loadConfig().then(function () {
      loadStatus(false);
    });
  }

  window.airStart_vpsweb = function () {
    bindEvents();
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bindEvents);
  } else {
    bindEvents();
  }
})();
