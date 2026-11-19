/* SZ50 AIR 极简空灵粒子背景系统（纯正 60fps · 优雅慢速自游 · 纯净冷色无光圈）
 * 1. 恢复纯正 60fps 丝滑帧率，完全由 requestAnimationFrame 自然驱动
 * 2. 粒子极缓漫游（0.05 ~ 0.11 px/帧），静谧自然，宛若深空微尘
 * 3. 彻底去除泛红颜色与外层光圈，全系纯净科技冷色调
 */
(function () {
    var cv = document.getElementById('air-bg') || document.getElementById('bg');
    if (!cv || !cv.getContext) { return; }
    var ctx = cv.getContext('2d');
    var DPR = Math.min(window.devicePixelRatio || 1, 1.25);
    var W = 0, H = 0;

    function resize() {
        W = window.innerWidth; H = window.innerHeight;
        cv.width = W * DPR; cv.height = H * DPR;
        cv.style.width = W + 'px'; cv.style.height = H + 'px';
        ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    }
    resize();
    window.addEventListener('resize', resize);

    var isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    // 纯净科技冷色调（科技蓝/天青/紫罗兰/靛蓝/薄荷青，绝无泛红）
    var COLORS_LIGHT = [
        'rgba(59,130,246,',   // 科技经典蓝
        'rgba(14,165,233,',   // 天青蓝
        'rgba(99,102,241,',   // 靛蓝
        'rgba(139,92,246,',   // 优雅紫罗兰
        'rgba(20,184,166,'    // 薄荷青
    ];
    var COLORS_DARK = [
        'rgba(96,165,250,',   // 亮蓝
        'rgba(56,189,248,',   // 亮天青
        'rgba(129,140,248,',  // 亮靛
        'rgba(167,139,250,',  // 亮紫罗兰
        'rgba(45,212,191,'    // 亮薄荷青
    ];
    var COLORS = isDark ? COLORS_DARK : COLORS_LIGHT;

    var isTouch = !!(window.matchMedia && window.matchMedia('(hover: none)').matches);
    // 恢复上一版经典舒适密度：桌面端 90~140 颗，移动端 50~75 颗
    var TARGET_N = isTouch ? Math.max(50, Math.min(75, Math.round(W * H / 12000)))
                           : Math.max(90, Math.min(140, Math.round(W * H / 8500)));
    var ps = [];

    // 粒子优雅自游漫游速度（0.05 ~ 0.11 px/帧）
    function createParticle(x, y, alpha, targetAlpha, initR) {
        var baseR = typeof initR === 'number' ? initR : (1.1 + Math.random() * 1.3);
        var ang = Math.random() * Math.PI * 2;
        var spd = 0.05 + Math.random() * 0.06; // 慢速优雅巡航速率
        return {
            x: typeof x === 'number' ? x : Math.random() * W,
            y: typeof y === 'number' ? y : Math.random() * H,
            vx: Math.cos(ang) * spd,
            vy: Math.sin(ang) * spd,
            baseSpd: spd,
            r: baseR,
            c: COLORS[(Math.random() * COLORS.length) | 0],
            ph: Math.random() * Math.PI * 2,
            alpha: typeof alpha === 'number' ? alpha : 1.0,
            targetAlpha: typeof targetAlpha === 'number' ? targetAlpha : 1.0
        };
    }

    function seed() {
        ps.length = 0;
        for (var i = 0; i < TARGET_N; i++) {
            var r = (Math.random() < 0.10) ? (2.4 + Math.random() * 1.1) : (1.1 + Math.random() * 1.2);
            ps.push(createParticle(undefined, undefined, 1.0, 1.0, r));
        }
    }
    seed();

    // 兼容外部引用的无害空接口
    window.__airPointerMove = function () {};
    window.__airPointerLeave = function () {};

    var boost = 1;
    window.__airBgBoost = function (k, ms) {
        boost = k || 2;
        setTimeout(function () { boost = 1; }, ms || 800);
    };

    var LINK_D = 105, LINK2 = LINK_D * LINK_D;
    var linkCells = [];
    var pConnections = [];
    var lastFrameTime = performance.now();
    var t0 = performance.now();

    var linesBin0 = [];
    var linesBin1 = [];

    // 恢复纯正 60fps 丝滑渲染
    function frame(now) {
        if (!running) { return; }
        requestAnimationFrame(frame);

        var dt = lastFrameTime ? Math.min(50, Math.max(4, now - lastFrameTime)) : 16.67;
        lastFrameTime = now;
        var dtNorm = dt / 16.667;

        var t = (now - t0) / 1000, i, j;
        ctx.clearRect(0, 0, W, H);

        // 1. 空间网格划分
        var CELL = LINK_D, cols = Math.ceil(W / CELL) + 1, rows = Math.ceil(H / CELL) + 1;
        var totalCells = cols * rows;
        while (linkCells.length < totalCells) { linkCells.push([]); }
        for (i = 0; i < totalCells; i++) { linkCells[i].length = 0; }

        if (pConnections.length !== ps.length) {
            pConnections = new Uint8Array(ps.length);
        } else {
            pConnections.fill(0);
        }

        for (i = 0; i < ps.length; i++) {
            var pp = ps[i];
            if (pp.alpha <= 0.05) continue;
            var cx = (pp.x / CELL) | 0, cy = (pp.y / CELL) | 0;
            if (cx >= 0 && cx < cols && cy >= 0 && cy < rows) {
                linkCells[cy * cols + cx].push(i);
            }
        }

        linesBin0.length = 0;
        linesBin1.length = 0;

        // 2. 邻域连线收集（上限 4，清透通亮）
        var MAX_CONN = 4;
        for (i = 0; i < ps.length; i++) {
            var a1 = ps[i];
            if (a1.alpha <= 0.05 || a1.targetAlpha <= 0) continue;
            var gx = (a1.x / CELL) | 0, gy = (a1.y / CELL) | 0;

            var yMin = Math.max(0, gy - 1), yMax = Math.min(rows - 1, gy + 1);
            var xMin = Math.max(0, gx - 1), xMax = Math.min(cols - 1, gx + 1);

            for (var cy2 = yMin; cy2 <= yMax; cy2++) {
                for (var cx2 = xMin; cx2 <= xMax; cx2++) {
                    var bucket = linkCells[cy2 * cols + cx2];
                    for (var bi = 0; bi < bucket.length; bi++) {
                        var k = bucket[bi];
                        if (k <= i) { continue; }
                        var a2 = ps[k];
                        if (a2.alpha <= 0.05 || a2.targetAlpha <= 0) continue;

                        var ex = a2.x - a1.x, ey = a2.y - a1.y;
                        var dist2 = ex * ex + ey * ey;

                        if (dist2 < LINK2) {
                            pConnections[i]++;
                            pConnections[k]++;
                            if (pConnections[i] <= MAX_CONN && pConnections[k] <= MAX_CONN) {
                                if (dist2 < LINK2 * 0.45) {
                                    linesBin1.push(a1.x, a1.y, a2.x, a2.y);
                                } else {
                                    linesBin0.push(a1.x, a1.y, a2.x, a2.y);
                                }
                            }
                        }
                    }
                }
            }
        }

        // 3. 粒子极缓漫游运动更新（0.05~0.11 px/帧，静谧从容）
        for (i = ps.length - 1; i >= 0; i--) {
            var p = ps[i];

            if (p.alpha < p.targetAlpha) {
                p.alpha = Math.min(p.targetAlpha, p.alpha + 0.04);
            } else if (p.alpha > p.targetAlpha) {
                p.alpha = Math.max(0, p.alpha - 0.04);
            }
            if (p.alpha <= 0 && p.targetAlpha <= 0) {
                ps.splice(i, 1);
                continue;
            }

            // 极轻微自然微曲
            p.ph += 0.002 * dtNorm;
            p.vx += Math.sin(t * 0.2 + p.ph) * 0.0006 * dtNorm;
            p.vy += Math.cos(t * 0.18 + p.ph) * 0.0006 * dtNorm;

            // 维持恒定慢速巡航，永不停顿
            var curSpd = Math.sqrt(p.vx * p.vx + p.vy * p.vy) || 0.08;
            var targetSpd = p.baseSpd || 0.08;
            var spdRatio = targetSpd / curSpd;
            p.vx = p.vx * 0.99 + (p.vx * spdRatio) * 0.01;
            p.vy = p.vy * 0.99 + (p.vy * spdRatio) * 0.01;

            p.x += p.vx * boost * dtNorm;
            p.y += p.vy * boost * dtNorm;

            // 出界平滑回绕
            if (p.x < -18) { p.x = W + 18; } else if (p.x > W + 18) { p.x = -18; }
            if (p.y < -18) { p.y = H + 18; } else if (p.y > H + 18) { p.y = -18; }
        }

        // 4. 细连线批量绘制
        isDark = document.documentElement.getAttribute('data-theme') === 'dark';
        ctx.lineWidth = 0.65;
        if (linesBin0.length > 0) {
            ctx.strokeStyle = isDark ? 'rgba(147,197,253,0.06)' : 'rgba(104,134,196,0.06)';
            ctx.beginPath();
            for (j = 0; j < linesBin0.length; j += 4) {
                ctx.moveTo(linesBin0[j], linesBin0[j + 1]);
                ctx.lineTo(linesBin0[j + 2], linesBin0[j + 3]);
            }
            ctx.stroke();
        }
        if (linesBin1.length > 0) {
            ctx.strokeStyle = isDark ? 'rgba(147,197,253,0.15)' : 'rgba(104,134,196,0.14)';
            ctx.beginPath();
            for (j = 0; j < linesBin1.length; j += 4) {
                ctx.moveTo(linesBin1[j], linesBin1[j + 1]);
                ctx.lineTo(linesBin1[j + 2], linesBin1[j + 3]);
            }
            ctx.stroke();
        }

        // 5. 粒子原生绘制（单圆点，无任何多余光圈与泛红）
        for (i = 0; i < ps.length; i++) {
            var pm = ps[i];
            var finalA = (isDark ? 0.62 : 0.52) * pm.alpha;
            var curR = pm.r;

            ctx.fillStyle = pm.c + finalA.toFixed(3) + ')';
            ctx.beginPath();
            ctx.arc(pm.x, pm.y, curR, 0, 6.2832);
            ctx.fill();
        }
    }

    window.__airBgState = function () {
        return {
            particles: ps.length,
            running: running,
            fps: 60
        };
    };

    requestAnimationFrame(frame);

    var running = true;
    document.addEventListener('visibilitychange', function () {
        if (document.hidden) {
            running = false;
        } else if (!running) {
            running = true;
            lastFrameTime = performance.now();
            requestAnimationFrame(frame);
        }
    });
})();
