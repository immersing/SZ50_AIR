/* 顶栏身份徽章 + 访客（只读）模式系统（深度细化版）
   核心原则：
   1. 彻底废除粗暴的一刀切禁用，所有只读查看、Tab切换、分享二维码、查看密码、复制、弹窗关闭等完全畅通；
   2. 基于捕获阶段智能拦截写操作（保存/修改/开关/清零/拉黑等），并弹出温和清晰的访客权限轻提示；
   3. 敏感底层页面收敛（终端、AT命令、代理节点、底层系统等），受保护深链接平滑拦截与引导；
   4. 全局 fetch 拦截与网关 403 兜底，避免任何未捕获报错；
   5. 顶栏身份指示、下拉菜单与全局访客横幅，支持本地模拟与即时预览。
*/
(function () {
    'use strict';

    // 访客一律隐藏的功能分页（底层运维工具 + 流量管理与连接设备）
    var VISITOR_BLOCKED_SECTIONS = ['proxyweb', 'vpsweb', 'atweb', 'terminalweb', 'atcommand', 'clashui', 'tfcweb', 'devices'];

    // 明确属于写操作 / 配置变更的控件选择器列表
    var WRITE_CONTROL_SELECTORS = [
        // Wi-Fi 页面写操作
        '#apply-settings',
        '#apply-channel',
        '#toggle-wifi',
        '#switch-mode',
        // 电池页面写操作
        '#charge-toggle',
        '.charge-toggle',
        '.charge-switch',
        '.charge-btn-save',
        // 蜂窝 SIM / 锁频锁网
        '#lock-band',
        '#clean-lock-band',
        '#lock-station',
        '#clean-lock-station',
        '#sim-switch',
        '.band-checkbox',
        // 联网设备管理
        '[data-action="block"]',
        '[data-action="disconnect"]',
        '[data-action="limit"]',
        '.btn-kick',
        '.btn-blacklist',
        // 流量清零
        '#clear-traffic',
        '#reset-traffic',
        // 系统管理与设备操作
        '#reboot-device',
        '#reset-factory',
        '#save-config',
        '#upload-firmware',
        '#send-sms',
        // 通用写类标记
        '.is-write-op',
        '.btn-write-restricted',
        '[data-write="true"]',
        '[data-visitor-blocked]'
    ];

    var currentRole = 'admin';

    // 尝试获取当前身份：优先网关接口，降级读本地缓存
    function whoami() {
        return fetch('/air-api/whoami', { cache: 'no-store' })
            .then(function (r) {
                if (r.ok) { return r.json(); }
                throw new Error('whoami not ok');
            })
            .then(function (info) {
                var r = (info && info.role) || 'admin';
                try { localStorage.setItem('air-role', r); } catch (e) {}
                return { role: r };
            })
            .catch(function () {
                var cached = 'admin';
                try { cached = localStorage.getItem('air-role') || 'admin'; } catch (e) {}
                return { role: cached };
            });
    }

    // 弹出优雅的访客权限轻提示（Toast）
    var lastToastTime = 0;
    function showVisitorRestrictedToast(customMsg) {
        var now = Date.now();
        if (now - lastToastTime < 1800) { return; } // 防连击刷屏
        lastToastTime = now;

        var old = document.querySelector('.visitor-toast-box');
        if (old) { old.remove(); }

        var box = document.createElement('div');
        box.className = 'visitor-toast-box';
        var msg = customMsg || '访客模式为只读状态，无法修改配置。';
        box.innerHTML = '<span class="toast-icon"><svg class="ui-ico"><use href="#i-lock"/></svg></span>'
            + '<span>' + msg + '</span>'
            + '<button class="toast-btn" type="button">登录管理员</button>';

        box.querySelector('.toast-btn').addEventListener('click', function (e) {
            e.stopPropagation();
            enterAdmin();
        });

        document.body.appendChild(box);
        setTimeout(function () {
            box.style.transition = 'opacity .3s, transform .3s';
            box.style.opacity = '0';
            box.style.transform = 'translate(-50%, -10px)';
            setTimeout(function () { if (box.parentNode) { box.parentNode.removeChild(box); } }, 320);
        }, 3600);
    }

    // 切换至管理员登录页
    function enterAdmin() {
        try { localStorage.removeItem('air-role'); } catch (e) {}
        window.location.href = '/air-login';
    }

    // 切换为访客身份
    function enterVisitor() {
        try { localStorage.setItem('air-role', 'visitor'); } catch (e) {}
        fetch('/air-login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
            body: 'as=visitor&next=%2F',
            credentials: 'same-origin'
        }).then(function () { window.location.href = '/'; })
            ['catch'](function () {
                document.documentElement.setAttribute('data-role', 'visitor');
                window.location.reload();
            });
    }

    // 退出登录
    function logout() {
        try { localStorage.removeItem('air-role'); } catch (e) {}
        fetch('/air-logout', { method: 'POST', credentials: 'same-origin' })
            .then(function () { window.location.href = '/air-login'; })
            ['catch'](function () { window.location.href = '/air-login'; });
    }

    // 渲染全局页面顶部访客横幅
    function renderGlobalVisitorBanner() {
        var existing = document.getElementById('visitor-global-banner');
        if (existing) { existing.remove(); }

        // 挂载到主要内容区域顶部
        var mainContainer = document.querySelector('main') || document.querySelector('.main-content') || document.body;
        if (!mainContainer) return;

        var banner = document.createElement('div');
        banner.id = 'visitor-global-banner';
        banner.className = 'visitor-global-banner';
        banner.innerHTML = '<div class="banner-left">'
            + '<span class="banner-tag">访客模式</span>'
            + '<span>您正在以只读身份浏览设备运行状态与监控图表，系统参数已安全保护。</span>'
            + '</div>'
            + '<div style="display:flex;align-items:center;gap:8px;">'
            + '<button class="banner-action" type="button">登录管理员</button>'
            + '<button class="banner-close" type="button" title="暂时收起">✕</button>'
            + '</div>';

        banner.querySelector('.banner-action').addEventListener('click', enterAdmin);
        banner.querySelector('.banner-close').addEventListener('click', function () {
            banner.style.display = 'none';
        });

        if (mainContainer.firstChild) {
            mainContainer.insertBefore(banner, mainContainer.firstChild);
        } else {
            mainContainer.appendChild(banner);
        }
    }

    // 智能事件捕获：在事件触发前精准截获写操作，放行所有只读交互
    function setupSmartCaptureInterceptor() {
        document.addEventListener('click', function (e) {
            if (currentRole !== 'visitor') { return; }

            var target = e.target;
            if (!target) return;

            // 1. 明确放行的纯只读交互（白名单优先保障）
            if (target.closest('#reveal-password') ||
                target.closest('#share-wifi') ||
                target.closest('#refresh-page') ||
                target.closest('#theme-toggle-btn') ||
                target.closest('#fullscreen-toggle-btn') ||
                target.closest('#menu-toggle') ||
                target.closest('#identity-btn') ||
                target.closest('#identity-menu') ||
                target.closest('.visitor-global-banner') ||
                target.closest('.visitor-toast-box') ||
                target.closest('.radar-band-tabs') ||
                target.closest('.nav-menu') ||
                target.closest('[data-section]') ||
                target.closest('.copy-btn') ||
                target.closest('.tab-item') ||
                target.closest('details summary') ||
                target.closest('#air-close-help') ||
                target.closest('#speedtest-start')) {
                return; // 纯查看/导航/诊断操作，全面畅通无阻
            }

            // 2. 检查是否匹配写操作选择器
            var matchedWrite = false;
            for (var i = 0; i < WRITE_CONTROL_SELECTORS.length; i++) {
                if (target.closest(WRITE_CONTROL_SELECTORS[i])) {
                    matchedWrite = true;
                    break;
                }
            }

            // 3. 检查常规写按钮特征（按钮文字包含保存、应用、重启、清零、确认修改等）
            if (!matchedWrite) {
                var btn = target.closest('button, input[type="submit"], input[type="button"]');
                if (btn) {
                    var txt = (btn.textContent || btn.value || '').trim();
                    if (/^(保存|应用|修改|重置|重启|清空|清零|提交|拉黑|断开|锁定|切换模式|切换频段)/.test(txt)) {
                        matchedWrite = true;
                    }
                }
            }

            // 4. 开关控件切换拦截
            if (!matchedWrite && target.closest('.toggle-switch, .switch, input[type="checkbox"]')) {
                // 排除纯展示性质的 checkbox
                if (!target.closest('.radar-band-tabs')) {
                    matchedWrite = true;
                }
            }

            if (matchedWrite) {
                e.preventDefault();
                e.stopPropagation();
                e.stopImmediatePropagation();
                showVisitorRestrictedToast('访客模式为只读状态，无法修改配置。如需更改请以管理员登录');
                return false;
            }
        }, true); // 捕获模式：在所有组件的 click 监听前截获！

        // 拦截受限输入框的改动与键盘输入
        document.addEventListener('keydown', function (e) {
            if (currentRole !== 'visitor') { return; }
            var target = e.target;
            if (!target) return;
            if (target.matches('#ssid-input, #password-input, #channel-select, .band-checkbox')) {
                // 允许 Tab / 复制操作 (Ctrl+C / Ctrl+A)
                if (e.key === 'Tab' || ((e.ctrlKey || e.metaKey) && (e.key === 'c' || e.key === 'a'))) {
                    return;
                }
                e.preventDefault();
                showVisitorRestrictedToast('访客模式下网络名称与密码已只读保护');
            }
        }, true);
    }

    // 全局 fetch 静默防御：访客模式下阻断写方法并安全返回
    function setupFetchGuard() {
        var originalFetch = window.fetch;
        if (!originalFetch) return;

        window.fetch = function (resource, options) {
            var method = (options && options.method ? options.method : 'GET').toUpperCase();
            var url = typeof resource === 'string' ? resource : (resource && resource.url ? resource.url : '');

            // 访客模式下阻断发往后端的写操作请求（测速除外）
            if (currentRole === 'visitor' && (method === 'POST' || method === 'PUT' || method === 'DELETE')) {
                if (url.indexOf('/air-api/speedtest') === -1) {
                    return Promise.reject(new Error('Visitor write operation blocked'));
                }
            }

            return originalFetch.apply(this, arguments);
        };
    }

    // 应用访客规则（隐藏高危菜单 + 深链接防护）
    function applyVisitorRules() {
        document.documentElement.setAttribute('data-role', 'visitor');

        // 1. 隐藏敏感分页入口（包括侧栏菜单和卡片内直达按钮）
        VISITOR_BLOCKED_SECTIONS.forEach(function (sec) {
            Array.prototype.forEach.call(
                document.querySelectorAll('.nav-menu a[data-section="' + sec + '"]'),
                function (a) {
                    var li = a.closest('li');
                    if (li) { li.style.display = 'none'; } else { a.style.display = 'none'; }
                });
            Array.prototype.forEach.call(
                document.querySelectorAll('[data-section="' + sec + '"]'),
                function (el) {
                    if (!el.closest('.nav-menu')) {
                        el.style.display = 'none';
                    }
                });
        });

        // 2. 避免地址栏 hash 直达高危受限页面
        var guardHash = function () {
            var h = (window.location.hash || '').replace('#', '');
            if (VISITOR_BLOCKED_SECTIONS.indexOf(h) >= 0) {
                window.location.hash = '#dashboard';
                showVisitorRestrictedToast('该管理功能仅限管理员使用，已返回概览');
            }
        };
        guardHash();
        window.addEventListener('hashchange', guardHash);

        // 3. 渲染页面顶部全局访客横幅
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', renderGlobalVisitorBanner);
        } else {
            renderGlobalVisitorBanner();
        }
    }

    // 建立/更新顶栏身份状态按钮及下拉菜单
    function buildIdentityMenu(role) {
        var btn = document.getElementById('identity-btn');
        var menu = document.getElementById('identity-menu');
        if (!btn || !menu) { return; }

        var isVisitor = (role === 'visitor');

        // 顶栏徽章显示更新
        var initial = btn.querySelector('b');
        var label = btn.querySelector('span:not(.identity-dot)');
        if (initial) { initial.textContent = isVisitor ? 'V' : 'A'; }
        if (label) { label.textContent = isVisitor ? '访客模式' : '管理员'; }
        btn.title = isVisitor ? '当前身份：访客（只读浏览模式，点击管理）' : '当前身份：管理员（具备全部管理权限）';

        menu.textContent = '';

        if (isVisitor) {
            var note = document.createElement('div');
            note.className = 'identity-note';
            note.innerHTML = '<span class="identity-note-badge">只读</span>'
                + '<span>当前为访客浏览模式，仅可查看状态与图表，配置修改已安全保护。</span>';
            menu.appendChild(note);

            var loginBtn = document.createElement('button');
            loginBtn.type = 'button';
            loginBtn.className = 'is-primary';
            loginBtn.innerHTML = '<span><svg class="ui-ico"><use href="#i-key"/></svg></span><span>登录管理员账号</span>';
            loginBtn.addEventListener('click', function (e) {
                e.stopPropagation();
                enterAdmin();
            });
            menu.appendChild(loginBtn);
        } else {
            var noteAdmin = document.createElement('div');
            noteAdmin.className = 'identity-note';
            noteAdmin.innerHTML = '<span class="identity-note-badge" style="background:#dcfce7;color:#15803d;">完全权限</span>'
                + '<span>当前为管理员身份，拥有全部功能设置与管理权限。</span>';
            menu.appendChild(noteAdmin);

            var previewVisitorBtn = document.createElement('button');
            previewVisitorBtn.type = 'button';
            previewVisitorBtn.innerHTML = '<span><svg class="ui-ico"><use href="#i-eye"/></svg></span><span>以访客身份浏览（只读预览）</span>';
            previewVisitorBtn.addEventListener('click', function (e) {
                e.stopPropagation();
                enterVisitor();
            });
            menu.appendChild(previewVisitorBtn);
        }

        var logoutBtn = document.createElement('button');
        logoutBtn.type = 'button';
        logoutBtn.className = 'is-danger';
        logoutBtn.innerHTML = '<span><svg class="ui-ico"><use href="#i-logout"/></svg></span><span>退出登录</span>';
        logoutBtn.addEventListener('click', function (e) {
            e.stopPropagation();
            logout();
        });
        menu.appendChild(logoutBtn);

        // 避免重复绑定
        if (!btn.__hasRoleBind) {
            btn.__hasRoleBind = true;
            btn.addEventListener('click', function (e) {
                e.stopPropagation();
                menu.hidden = !menu.hidden;
                btn.setAttribute('aria-expanded', String(!menu.hidden));
            });
            btn.addEventListener('keydown', function (e) {
                if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    btn.click();
                }
            });
            document.addEventListener('click', function () { menu.hidden = true; });
            document.addEventListener('keydown', function (e) {
                if (e.key === 'Escape') { menu.hidden = true; }
            });
        }
    }

    // 初始化角色系统
    setupSmartCaptureInterceptor();
    setupFetchGuard();

    whoami().then(function (info) {
        currentRole = (info && info.role) || 'admin';
        if (currentRole === 'visitor') {
            applyVisitorRules();
        } else {
            document.documentElement.setAttribute('data-role', 'admin');
        }
        buildIdentityMenu(currentRole);
    });

    // 对外提供切换和测试工具
    window.airSetRole = function (r) {
        currentRole = r;
        try { localStorage.setItem('air-role', r); } catch (e) {}
        if (r === 'visitor') {
            applyVisitorRules();
        } else {
            document.documentElement.setAttribute('data-role', 'admin');
            var b = document.getElementById('visitor-global-banner');
            if (b) b.remove();
        }
        buildIdentityMenu(r);
        showVisitorRestrictedToast('已切换为当前角色: ' + (r === 'visitor' ? '访客 (只读)' : '管理员'));
    };
})();
