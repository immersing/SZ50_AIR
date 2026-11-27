/* 项目统一的确认条 —— 顶部滑入，与系统设置的确认条（#confirmation）共用同一套
   .confirmation / .dialog / .dialog-btn 样式（定义在 air-system.css，全站加载）。
   用来替代浏览器原生的 window.confirm。

   用法（注意是**异步**的，不能像 confirm 那样塞进 if 里同步用）：
     airConfirm('确定要删除吗？').then(function (ok) { if (ok) doIt(); });
     // 或在外层 async 函数里：
     if (!await airConfirm({ title: '…', confirmText: '删除' })) return;

   ⚠️ 元素必须挂在 document.body 直接子级：祖先带 transform 时 position:fixed 的包含块
   会变成那个祖先，「顶部居中」就会算错（系统设置那条踩过这个坑）。 */
(function () {
    'use strict';

    var current = null;

    function close(ok) {
        if (!current) { return; }
        var c = current;
        current = null;
        c.wrap.classList.remove('show');
        document.removeEventListener('keydown', c.onKey, true);
        setTimeout(function () {
            if (c.wrap.parentNode) { c.wrap.parentNode.removeChild(c.wrap); }
        }, 280);
        c.resolve(ok);
    }

    window.airConfirm = function (opts) {
        var o = (typeof opts === 'string') ? { title: opts } : (opts || {});
        return new Promise(function (resolve) {
            // 同时只留一条，旧的按“取消”处理
            if (current) { close(false); }

            var wrap = document.createElement('div');
            wrap.className = 'confirmation air-confirm';
            wrap.setAttribute('role', 'alertdialog');
            wrap.innerHTML =
                '<div class="dialog">' +
                '<h2></h2>' +
                '<div class="dialog-buttons">' +
                '<button type="button" class="dialog-btn dialog-cancel"></button>' +
                '<button type="button" class="dialog-btn dialog-confirm"></button>' +
                '</div></div>';

            var titleEl = wrap.querySelector('h2');
            var cancelBtn = wrap.querySelector('.dialog-cancel');
            var confirmBtn = wrap.querySelector('.dialog-confirm');
            titleEl.textContent = o.title || '确认操作';
            cancelBtn.textContent = o.cancelText || '取消';
            confirmBtn.textContent = o.confirmText || '确认';

            var onKey = function (e) {
                if (e.key === 'Escape') { e.preventDefault(); close(false); }
                else if (e.key === 'Enter' && document.activeElement === confirmBtn) { e.preventDefault(); close(true); }
            };
            cancelBtn.addEventListener('click', function () { close(false); });
            confirmBtn.addEventListener('click', function () { close(true); });
            document.addEventListener('keydown', onKey, true);

            document.body.appendChild(wrap);
            current = { wrap: wrap, resolve: resolve, onKey: onKey };
            requestAnimationFrame(function () { wrap.classList.add('show'); });
            confirmBtn.focus();
        });
    };

    window.airAlert = function (title, opts) {
        var o = Object.assign({ title: title || '提示', confirmText: '确定' }, opts || {});
        return new Promise(function (resolve) {
            if (current) { close(false); }
            var wrap = document.createElement('div');
            wrap.className = 'confirmation air-confirm';
            wrap.setAttribute('role', 'alertdialog');
            wrap.innerHTML =
                '<div class="dialog">' +
                '<h2></h2>' +
                '<div class="dialog-buttons">' +
                '<button type="button" class="dialog-btn dialog-confirm"></button>' +
                '</div></div>';
            wrap.querySelector('h2').textContent = o.title;
            var confirmBtn = wrap.querySelector('.dialog-confirm');
            confirmBtn.textContent = o.confirmText;
            var onKey = function (e) {
                if (e.key === 'Escape' || e.key === 'Enter') { e.preventDefault(); close(true); }
            };
            confirmBtn.addEventListener('click', function () { close(true); });
            document.addEventListener('keydown', onKey, true);
            document.body.appendChild(wrap);
            current = { wrap: wrap, resolve: resolve, onKey: onKey };
            requestAnimationFrame(function () { wrap.classList.add('show'); });
            confirmBtn.focus();
        });
    };

    window.airPrompt = function (opts) {
        var o = (typeof opts === 'string') ? { title: opts } : (opts || {});
        return new Promise(function (resolve) {
            if (current) { close(null); }
            var wrap = document.createElement('div');
            wrap.className = 'confirmation air-confirm';
            wrap.setAttribute('role', 'dialog');
            wrap.innerHTML =
                '<div class="dialog">' +
                '<h2></h2>' +
                '<input type="text" class="air-prompt-input" style="width:100%;box-sizing:border-box;margin:10px 0 14px;padding:8px 12px;border-radius:10px;border:1px solid rgba(148,163,184,0.45);background:rgba(255,255,255,0.85);color:inherit;font-size:14px;outline:none;">' +
                '<div class="dialog-buttons">' +
                '<button type="button" class="dialog-btn dialog-cancel"></button>' +
                '<button type="button" class="dialog-btn dialog-confirm"></button>' +
                '</div></div>';
            wrap.querySelector('h2').textContent = o.title || '请输入';
            var inputEl = wrap.querySelector('.air-prompt-input');
            inputEl.value = o.defaultValue || '';
            if (o.placeholder) inputEl.placeholder = o.placeholder;
            if (document.documentElement.getAttribute('data-theme') === 'dark') {
                inputEl.style.background = 'rgba(15,23,42,0.75)';
            }
            var cancelBtn = wrap.querySelector('.dialog-cancel');
            var confirmBtn = wrap.querySelector('.dialog-confirm');
            cancelBtn.textContent = o.cancelText || '取消';
            confirmBtn.textContent = o.confirmText || '确定';
            var onKey = function (e) {
                if (e.key === 'Escape') { e.preventDefault(); close(null); }
                else if (e.key === 'Enter') { e.preventDefault(); close(inputEl.value); }
            };
            cancelBtn.addEventListener('click', function () { close(null); });
            confirmBtn.addEventListener('click', function () { close(inputEl.value); });
            document.addEventListener('keydown', onKey, true);
            document.body.appendChild(wrap);
            current = { wrap: wrap, resolve: resolve, onKey: onKey };
            requestAnimationFrame(function () { wrap.classList.add('show'); });
            inputEl.focus();
            inputEl.select();
        });
    };

    var toastTimer = null;
    window.airToast = function (msg, type) {
        if (!msg) return;
        var el = document.getElementById('air-global-toast');
        if (!el) {
            el = document.createElement('div');
            el.id = 'air-global-toast';
            el.className = 'proxy-toast';
            document.body.appendChild(el);
        }
        el.textContent = msg;
        var isErr = type === 'error' || /失败|错误|异常|超时|缺少|拒绝/.test(msg);
        el.className = 'proxy-toast show ' + (isErr ? 'error' : 'success');
        if (toastTimer) clearTimeout(toastTimer);
        toastTimer = setTimeout(function () {
            el.classList.remove('show');
        }, 2800);
    };
})();
