/* ============================================================================
   SZ50 AIR 顶栏「全屏 / 退出全屏」按钮（air-fullscreen.js）
   右上角工具栏里的一颗按钮：点一下进全屏，再点退出；图标与提示文案随状态切换。

   为什么要「尺寸兜底判定」：浏览器按 F11（或菜单里的全屏）进入的是原生全屏 —— 它既不设置
   document.fullscreenElement、也不派发 fullscreenchange（那是浏览器 UI 层的行为）。
   只按 API 判定会出现「明明已经全屏，按钮却还写着'进入全屏'」以及「点退出没反应」。
   这里沿用 air-egg.js 的判据：全屏 = 有 fullscreenElement / display-mode:fullscreen /
   「视口 ≈ 屏幕（留 3% 余量）」。普通最大化窗口高度会小掉一截，不会误判。

   与星夜彩蛋的关系：彩蛋的触发条件是「全屏 + 夜间」，本按钮只负责全屏那一半；
   彩蛋退出时只退它自己请求的全屏（按进入前的状态判定），所以在这儿按的全屏不会被彩蛋吃掉。
   ============================================================================ */
(function () {
    var btn = document.getElementById('fullscreen-toggle-btn');
    if (!btn) { return; }
    var iconUse = btn.querySelector('use');
    var host = document.documentElement;

    function fsEl() {
        return document.fullscreenElement || document.webkitFullscreenElement || document.msFullscreenElement;
    }

    function isFull() {
        if (fsEl()) { return true; }
        if (window.matchMedia && window.matchMedia('(display-mode: fullscreen)').matches) { return true; }
        var sh = Math.max(screen.height || 0, screen.availHeight || 0);
        var sw = Math.max(screen.width || 0, screen.availWidth || 0);
        return window.innerHeight >= sh * 0.97 && window.innerWidth >= sw * 0.97;
    }

    /* 轻提示：复用 air-egg.css 里 #air-egg-hint 的样式（air-egg.js 也用这个元素，互不冲突） */
    /* 自包含全屏提示条，无需任何外部样式依赖 */
    function hint(text) {
        var el = document.getElementById('air-fullscreen-hint');
        if (!el) {
            el = document.createElement('div');
            el.id = 'air-fullscreen-hint';
            el.setAttribute('role', 'status');
            el.style.cssText = 'position:fixed;bottom:24px;left:50%;transform:translateX(-50%);padding:10px 18px;border-radius:20px;background:rgba(15,23,42,0.85);backdrop-filter:blur(10px);color:#fff;font-size:13px;box-shadow:0 6px 18px rgba(0,0,0,0.25);z-index:99999;pointer-events:none;transition:opacity .3s ease;opacity:0;';
            document.body.appendChild(el);
        }
        el.textContent = text;
        el.style.opacity = '1';
        clearTimeout(el._t);
        el._t = setTimeout(function () { el.style.opacity = '0'; }, 2800);
    }

    /* 按当前状态刷新图标、标题与无障碍属性 */
    function sync() {
        var full = isFull();
        if (iconUse) { iconUse.setAttribute('href', full ? '#i-compress' : '#i-expand'); }
        var label = full ? '退出全屏' : '进入全屏';
        btn.title = label;
        btn.setAttribute('aria-label', label);
        btn.setAttribute('aria-pressed', full ? 'true' : 'false');
    }

    btn.addEventListener('click', function () {
        if (fsEl()) {                                  // 有 API 全屏：正常退出
            var ex = document.exitFullscreen || document.webkitExitFullscreen || document.msExitFullscreen;
            if (ex) {
                try {
                    var p = ex.call(document);
                    if (p && p.catch) { p.catch(function () { }); }
                } catch (e) { /* 忽略 */ }
            }
            return;
        }
        if (isFull()) {                                // 只可能是 F11 / 浏览器菜单的原生全屏：JS 退不掉
            hint('这是浏览器原生全屏，请按 F11 退出');
            return;
        }
        var req = host.requestFullscreen || host.webkitRequestFullscreen || host.msRequestFullscreen;
        if (!req) { hint('当前浏览器不支持网页全屏'); return; }
        try {
            var q = req.call(host);
            if (q && q.catch) { q.catch(function () { hint('全屏请求被浏览器拒绝'); }); }
        } catch (e) {
            hint('当前浏览器不支持网页全屏');
        }
    });

    document.addEventListener('fullscreenchange', sync);
    document.addEventListener('webkitfullscreenchange', sync);
    window.addEventListener('resize', sync);           // F11 没有事件，靠视口尺寸变化兜底
    sync();
})();
