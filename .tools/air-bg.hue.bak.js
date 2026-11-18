/* 全站粒子背景（浅色版 高性能自律稳态版）：粒子点 + 批处理连线 + 吞噬融合与涨破分裂稳态系统。
 *
 * 用户需求定制：
 * 1. 冲击波光圈不显示（纯净无光圈，但保留点击时物理排斥推开粒子的自然动力学）。
 * 2. 粒子数量提升（更加丰富充盈，但依然基于轻量级批处理，保证完全不卡顿）。
 * 3. 连线上限提高至 7（允许更多连线结构，同时当单点达到或超过 8 根极度密杂时才渐隐疏解）。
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
    var COLORS_LIGHT = [
        'rgba(72,118,226,',
        'rgba(124,99,232,',
        'rgba(38,160,190,',
        'rgba(206,96,158,',
        'rgba(230,150,70,'
    ];
    var COLORS_DARK = [
        'rgba(96,165,250,',
        'rgba(167,139,250,',
        'rgba(56,189,248,',
        'rgba(244,114,182,',
        'rgba(251,191,36,'
    ];
    var COLORS = isDark ? COLORS_DARK : COLORS_LIGHT;

    var isTouch = !!(window.matchMedia && window.matchMedia('(hover: none)').matches);
    // 增加粒子密度：桌面端约 130~180，移动端约 70~100
    var TARGET_N = isTouch ? Math.max(65, Math.min(100, Math.round(W * H / 9500)))
                           : Math.max(125, Math.min(185, Math.round(W * H / 6800)));
    var MAX_N = TARGET_N + 25; // 动态硬上限
    var ps = [];

    function createParticle(x, y, alpha, targetAlpha, initR, vx, vy) {
        var baseR = typeof initR === 'number' ? initR : (1.1 + Math.random() * 1.4);
        return {
            x: typeof x === 'number' ? x : Math.random() * W,
            y: typeof y === 'number' ? y : Math.random() * H,
            vx: typeof vx === 'number' ? vx : (Math.random() - 0.5) * 0.28,
            vy: typeof vy === 'number' ? vy : (Math.random() - 0.5) * 0.28,
            r: baseR,
            c: COLORS[(Math.random() * COLORS.length) | 0],
            ti: (Math.random() * COLORS.length) | 0,       // 调色板槽位（彩蛋态按主题重建配色用）
            tw: 3.6 + Math.random() * 5.4,                 // 彩蛋态呼吸周期（秒）
            tph: Math.random() * Math.PI * 2,              // 彩蛋态呼吸相位
            ph: Math.random() * Math.PI * 2,
            alpha: typeof alpha === 'number' ? alpha : 1.0,
            targetAlpha: typeof targetAlpha === 'number' ? targetAlpha : 1.0,
            bursting: false
        };
    }

    function seed() {
        ps.length = 0;
        for (var i = 0; i < TARGET_N; i++) {
            var r = (Math.random() < 0.12) ? (2.8 + Math.random() * 1.5) : (1.1 + Math.random() * 1.4);
            ps.push(createParticle(undefined, undefined, 1.0, 1.0, r));
        }
    }
    seed();

    var mx = -9999, my = -9999;
    var lastMouseMove = 0;
    var shockwaves = [];

    // 触发纯动力学推开波（无视觉光圈）
    function triggerShockwave(x, y, maxR, dur, isBurst) {
        if (typeof x !== 'number' || typeof y !== 'number') return;
        if (x < -100 || x > W + 100 || y < -100 || y > H + 100) return;
        shockwaves.push({
            x: x,
            y: y,
            t0: performance.now(),
            maxRadius: maxR || 230,
            duration: dur || 550,
            isBurst: !!isBurst
        });
        if (shockwaves.length > 8) {
            shockwaves.shift();
        }
    }

    function onPointerMove(x, y) {
        mx = x; my = y;
        lastMouseMove = performance.now();
    }
    window.addEventListener('mousemove', function (e) { onPointerMove(e.clientX, e.clientY); }, { passive: true });
    window.addEventListener('mouseleave', function () { mx = my = -9999; lastMouseMove = 0; });
    window.addEventListener('pointerdown', function (e) {
        if (eggMode) {
                // 彩蛋里：**单击**最近的那颗星即可切换背景色（不再需要长按）
                var cvRect = cv.getBoundingClientRect();
                var bx = (e.clientX || 0) - cvRect.left, by = (e.clientY || 0) - cvRect.top;
                var best = null, bd = 1e9;
                for (var bi = 0; bi < ps.length; bi++) {
                    var bdx = ps[bi].x - bx, bdy = ps[bi].y - by, bd2 = bdx * bdx + bdy * bdy;
                    if (bd2 < 1700 && bd2 < bd) { bd = bd2; best = ps[bi]; }
                }
                pickHue(best ? best.ti : null, bx, by);
                return;
        }
        triggerShockwave(e.clientX, e.clientY, 230, 550, false);   // 常规模式：点击冲击波
    }, { passive: true });

    // 内嵌 iframe 里的鼠标与点击转发
    window.addEventListener('message', function (e) {
        var d = e.data;
        if (!d) return;
        if (d.type === 'air-mouse' && typeof d.x === 'number' && typeof d.y === 'number') {
            onPointerMove(d.x, d.y);
        } else if (d.type === 'air-click' && typeof d.x === 'number' && typeof d.y === 'number') {
            triggerShockwave(d.x, d.y, 230, 550, false);
        }
    });

    var boost = 1;
    var LINK2 = 13500, LINK_D = 116, R = 200, R2 = R * R;
    var linkCells = [];
    var pConnections = [];
    var FRAME_MS = 1000 / 30; // 稳定 30fps，极其省 CPU
    var lastFrame = 0;
    var lastDensityCheck = 0;
    var t0 = performance.now();

    /* ---- 星夜彩蛋（2026-09-27 第二版）：不另做一套星空 —— 直接复用这一批粒子，
       只把它们在彩蛋里的「行为逻辑」换掉：不再读鼠标、不做吞噬/分裂/密度自平衡，
       改为极慢自行漂移 + 各自相位的呼吸发光（预渲染光晕贴图，不用 shadowBlur），
       偶尔一颗流星划过。底色不铺任何东西，body 的夜间渐变原样透出来。 */
    var eggMode = false, eggPhase = '', eggFade = 0, lastEggNow = 0;
    var EGG_FRAMES = 1000 / 60;                 // 彩蛋帧便宜，允许 60fps（更顺）
    var EGG_FADE = 1.5;                         // 夜色压暗 / 褪去的时长（秒）
    var meteors = [], nextMeteorAt = 0;
    var glowCache = {};                         // 光晕贴图缓存（按颜色，每色只渲染一次）
    var EGG_DENSITY = 3.0;                      // 彩蛋态星点密度（相对常规粒子数的倍数，调大/调小改这里）
    var EGG_STAR_FADE_IN = 1.1;                 // 单颗碎星自身的淡入时长（秒）
    var EGG_STAR_FADE_OUT = 0.8;                // 单颗碎星自身的淡出时长（秒）
    var EGG_STAR_STAGGER = 0.62;                // 退出时各碎星淡出起始时间的错开跨度（秒）
    var eggBaseline = 0;                        // 进入彩蛋前的粒子数
    var eggStarsPending = 0;                    // 还要补多少颗碎星（分批补，避免一次性"跳"出来）
    var eggStarsSpawned = 0;
    var lastStarSeenAt = 0;                      // 上一次「还看得见碎星」的时刻（退出时用它来门控连线放宽）

    window.__airBgBoost = function (k, ms) {
        boost = k || 3;
        setTimeout(function () { boost = 1; }, ms || 900);
    };

    // 预分配用于 3 个透明度阶梯的连线顶点缓冲 (x1, y1, x2, y2)
    var linesBin0 = [];
    var linesBin1 = [];
    var linesBin2 = [];
    /* 彩蛋帧专用：连线按「距离 2 档 × 两端粒子最小 alpha 3 档」分档绘制 ——
       碎星淡出时它参与的连线会逐档变淡，而不是「一直画着、等粒子被删时整片消失」 */
    var eggLines = [[[], [], []], [[], [], []]];

    function frame(now) {
        if (!running) { return; }
        requestAnimationFrame(frame);
        // 彩蛋开关（每帧只读一次 class）；彩蛋帧便宜，故彩蛋态允许更高帧率
        // 背景是否处于星夜态：退出时 air-egg.js 会先加 air-egg-bgout 让「背景」先退，
        // 等背景退净（派发 air-egg-bg-done）它才移除 air-egg 让控件淡入 —— 这样先后有序
        var wantEgg = document.body.classList.contains('air-egg')
                   && !document.body.classList.contains('air-egg-bgout');
        if (wantEgg && !eggMode) { eggMode = true; eggPhase = 'in'; eggFade = 0; lastEggNow = 0; enterEgg(now); }
        else if (!wantEgg && eggMode && eggPhase !== 'out') { eggPhase = 'out'; exitEgg(); }

        if (now - lastFrame < (eggMode ? EGG_FRAMES : FRAME_MS)) { return; }
        lastFrame = now;

        if (eggMode) { eggFrame(now); return; }        // ← 彩蛋态整帧交给星夜逻辑（复用同一批粒子）

        var t = (now - t0) / 1000, i, j;
        ctx.clearRect(0, 0, W, H);

        var idleTime = now - lastMouseMove;
        var mouseWeight = 1;
        if (idleTime > 2500) {
            mouseWeight = Math.max(0, 1 - (idleTime - 2500) / 2000);
        }

        // 1. 更新冲击推开波生命周期
        for (i = shockwaves.length - 1; i >= 0; i--) {
            if (now - shockwaves[i].t0 >= shockwaves[i].duration) {
                shockwaves.splice(i, 1);
            }
        }

        // 2. 空间网格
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
        linesBin2.length = 0;

        // 3. 邻域作用：连线收集 + 吞噬动力学
        // 需求：连线上限设置为 7
        var MAX_CONN = 7;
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

                        // A. 连线收集（单点连线上限 7）
                        if (dist2 < LINK2) {
                            pConnections[i]++;
                            pConnections[k]++;
                            if (pConnections[i] <= MAX_CONN && pConnections[k] <= MAX_CONN) {
                                var ratio = dist2 / LINK2;
                                if (ratio < 0.33) {
                                    linesBin2.push(a1.x, a1.y, a2.x, a2.y);
                                } else if (ratio < 0.66) {
                                    linesBin1.push(a1.x, a1.y, a2.x, a2.y);
                                } else {
                                    linesBin0.push(a1.x, a1.y, a2.x, a2.y);
                                }
                            }
                        }

                        // B. 吞噬合并（大点吸引并吸收小点）
                        if (dist2 < 3600) { // 约 60px 内引力
                            var big = a1.r >= a2.r ? a1 : a2;
                            var small = a1.r >= a2.r ? a2 : a1;

                            if (big.r > small.r * 1.25 && !big.bursting) {
                                var dist = Math.sqrt(dist2) || 1;
                                var dirX = (big.x - small.x) / dist;
                                var dirY = (big.y - small.y) / dist;

                                // 引力
                                small.vx += dirX * 0.018;
                                small.vy += dirY * 0.018;

                                // 接触吸收
                                if (dist < big.r + small.r + 3.0) {
                                    var transferRate = 0.05;
                                    var massSmall = small.r * small.r;
                                    var massBig = big.r * big.r;

                                    if (massSmall > 0.4) {
                                        massSmall -= transferRate;
                                        massBig += transferRate * 0.85;
                                        small.r = Math.sqrt(Math.max(0.2, massSmall));
                                        big.r = Math.sqrt(massBig);
                                        small.vx = small.vx * 0.7 + big.vx * 0.3;
                                        small.vy = small.vy * 0.7 + big.vy * 0.3;
                                    } else {
                                        small.targetAlpha = 0;
                                        small.alpha = 0;
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // 连线超过 7（即 >= 8）过度密集时平滑淡出，保持画面清透有型
            if (pConnections[i] > MAX_CONN && a1.targetAlpha > 0) {
                a1.targetAlpha = 0;
            }
        }

        // 4. 涨破分裂（Burst）
        var BURST_THRESHOLD = 5.2;
        for (i = 0; i < ps.length; i++) {
            var pb = ps[i];
            if (pb.r >= BURST_THRESHOLD && !pb.bursting && pb.targetAlpha > 0) {
                pb.bursting = true;
                triggerShockwave(pb.x, pb.y, 75, 400, true);

                if (ps.length < MAX_N) {
                    var splitCount = (ps.length < TARGET_N) ? 3 : 2;
                    var angleStep = (Math.PI * 2) / splitCount;
                    var baseAngle = Math.random() * Math.PI * 2;

                    for (var si = 0; si < splitCount; si++) {
                        var ang = baseAngle + si * angleStep;
                        var spd = 0.9 + Math.random() * 0.8;
                        var nvx = Math.cos(ang) * spd + pb.vx * 0.2;
                        var nvy = Math.sin(ang) * spd + pb.vy * 0.2;
                        ps.push(createParticle(
                            pb.x + Math.cos(ang) * (pb.r + 2),
                            pb.y + Math.sin(ang) * (pb.r + 2),
                            0.9, 1.0, 1.1 + Math.random() * 0.6, nvx, nvy
                        ));
                    }
                }

                pb.r = 1.3 + Math.random() * 0.5;
                pb.bursting = false;
                pb.vx = (Math.random() - 0.5) * 0.4;
                pb.vy = (Math.random() - 0.5) * 0.4;
            }
        }

        // 5. 区域粒子密度自平衡（每隔 180ms）
        if (now - lastDensityCheck > 180) {
            lastDensityCheck = now;
            var D_CELL = 240;
            var dCols = Math.ceil(W / D_CELL) || 1;
            var dRows = Math.ceil(H / D_CELL) || 1;
            var dTotal = dCols * dRows;
            var densityCounts = new Uint8Array(dTotal);

            for (i = 0; i < ps.length; i++) {
                var dpi = ps[i];
                if (dpi.targetAlpha <= 0) continue;
                var dcx = Math.max(0, Math.min(dCols - 1, (dpi.x / D_CELL) | 0));
                var dcy = Math.max(0, Math.min(dRows - 1, (dpi.y / D_CELL) | 0));
                densityCounts[dcy * dCols + dcx]++;
            }

            var activeCount = 0;
            for (i = 0; i < ps.length; i++) {
                if (ps[i].targetAlpha > 0) activeCount++;
            }

            // 稀疏区补充
            if (activeCount < TARGET_N && ps.length < MAX_N) {
                var toSpawn = Math.min(4, TARGET_N - activeCount);
                for (var sp = 0; sp < toSpawn; sp++) {
                    var spawnX = Math.random() * W;
                    var spawnY = Math.random() * H;
                    var newR = Math.random() < 0.12 ? (2.8 + Math.random() * 1.4) : (1.1 + Math.random() * 1.3);
                    ps.push(createParticle(spawnX, spawnY, 0, 1.0, newR));
                }
            }
        }

        // 6. 粒子位置与物理更新
        for (i = ps.length - 1; i >= 0; i--) {
            var p = ps[i];

            if (p.alpha < p.targetAlpha) {
                p.alpha = Math.min(p.targetAlpha, p.alpha + 0.10);
            } else if (p.alpha > p.targetAlpha) {
                p.alpha = Math.max(0, p.alpha - 0.12);
            }
            if (p.alpha <= 0 && p.targetAlpha <= 0) {
                ps.splice(i, 1);
                continue;
            }

            var dx = mx - p.x, dy = my - p.y, d2 = dx * dx + dy * dy;
            if (d2 < R2 && mouseWeight > 0.01) {
                var d = Math.sqrt(d2) || 1;
                var near = 1 - d / R;
                if (d < 45) {
                    var rep = (1 - d / 45) * 0.04;
                    p.vx -= (dx / d) * rep;
                    p.vy -= (dy / d) * rep;
                } else {
                    p.vx += (dx / d) * 0.024 * near * mouseWeight;
                    p.vy += (dy / d) * 0.024 * near * mouseWeight;
                }
            }

            // 纯物理冲击波推开动力（无任何光圈图形）
            for (var si = 0; si < shockwaves.length; si++) {
                var swk = shockwaves[si];
                var elapsed = now - swk.t0;
                var progress = elapsed / swk.duration;
                var easeProgress = 1 - Math.pow(1 - progress, 2.5);
                var curRadius = swk.maxRadius * easeProgress;
                var sdx = p.x - swk.x, sdy = p.y - swk.y;
                var sdist = Math.sqrt(sdx * sdx + sdy * sdy) || 1;
                var distFromWave = Math.abs(sdist - curRadius);
                var waveThickness = swk.isBurst ? 30 : 50;

                if (distFromWave < waveThickness) {
                    var wavePower = (1 - distFromWave / waveThickness) * (1 - progress);
                    var force = wavePower * (swk.isBurst ? 0.45 : 0.75);
                    p.vx += (sdx / sdist) * force;
                    p.vy += (sdy / sdist) * force;
                }
            }

            p.vx += Math.sin(t * 0.7 + p.ph) * 0.0022;
            p.vy += Math.cos(t * 0.6 + p.ph) * 0.0022;
            p.x += p.vx * boost; p.y += p.vy * boost;
            p.vx *= 0.965; p.vy *= 0.965;
            if (p.x < -20) { p.x = W + 20; } else if (p.x > W + 20) { p.x = -20; }
            if (p.y < -20) { p.y = H + 20; } else if (p.y > H + 20) { p.y = -20; }
        }

        // 7. 高效连线批量渲染（全屏仅 3 次 stroke）
        isDark = document.documentElement.getAttribute('data-theme') === 'dark';
        ctx.lineWidth = 0.75;
        if (linesBin0.length > 0) {
            ctx.strokeStyle = isDark ? 'rgba(147,197,253,0.09)' : 'rgba(104,134,196,0.08)';
            ctx.beginPath();
            for (j = 0; j < linesBin0.length; j += 4) {
                ctx.moveTo(linesBin0[j], linesBin0[j + 1]);
                ctx.lineTo(linesBin0[j + 2], linesBin0[j + 3]);
            }
            ctx.stroke();
        }
        if (linesBin1.length > 0) {
            ctx.strokeStyle = isDark ? 'rgba(147,197,253,0.18)' : 'rgba(104,134,196,0.18)';
            ctx.beginPath();
            for (j = 0; j < linesBin1.length; j += 4) {
                ctx.moveTo(linesBin1[j], linesBin1[j + 1]);
                ctx.lineTo(linesBin1[j + 2], linesBin1[j + 3]);
            }
            ctx.stroke();
        }
        if (linesBin2.length > 0) {
            ctx.strokeStyle = isDark ? 'rgba(147,197,253,0.32)' : 'rgba(104,134,196,0.30)';
            ctx.beginPath();
            for (j = 0; j < linesBin2.length; j += 4) {
                ctx.moveTo(linesBin2[j], linesBin2[j + 1]);
                ctx.lineTo(linesBin2[j + 2], linesBin2[j + 3]);
            }
            ctx.stroke();
        }

        // 8. 指针牵引线（单次批量绘制）
        if (mx > -9000) {
            ctx.strokeStyle = isDark ? 'rgba(147,197,253,0.25)' : 'rgba(70,110,200,0.22)';
            ctx.lineWidth = 0.8;
            ctx.beginPath();
            var hasPointerLines = false;
            for (i = 0; i < ps.length; i++) {
                var pk = ps[i];
                if (pk.alpha <= 0.05) continue;
                var kx = pk.x - mx, ky = pk.y - my;
                if (kx * kx + ky * ky < 36000) {
                    ctx.moveTo(mx, my);
                    ctx.lineTo(pk.x, pk.y);
                    hasPointerLines = true;
                }
            }
            if (hasPointerLines) { ctx.stroke(); }
        }

        // 9. 粒子绘制（大点光晕，小点清爽）
        for (i = 0; i < ps.length; i++) {
            var pm = ps[i];
            var ddx = mx - pm.x, ddy = my - pm.y, dd2 = ddx * ddx + ddy * ddy;
            var nn = dd2 < R2 ? 1 - Math.sqrt(dd2) / R : 0;
            var finalA = (0.5 + nn * 0.45) * pm.alpha;
            var curR = pm.r * (1 + nn * 0.35);

            if (curR > 3.0 && finalA > 0.1) {
                ctx.fillStyle = pm.c + (finalA * 0.22).toFixed(3) + ')';
                ctx.beginPath();
                ctx.arc(pm.x, pm.y, curR * 1.7, 0, 6.2832);
                ctx.fill();
            }

            ctx.fillStyle = pm.c + finalA.toFixed(3) + ')';
            ctx.beginPath();
            ctx.arc(pm.x, pm.y, curR, 0, 6.2832);
            ctx.fill();
        }

        // 注意：按需求已彻底去除冲击波白光圈的 Canvas 绘制，画面更加纯粹通透
    }
    /* ---------- 星夜彩蛋：光晕贴图 / 粒子呼吸发光 / 流星 ---------- */
    function glowTex(rgb) {
        var key = rgb[0] + ',' + rgb[1] + ',' + rgb[2];
        if (glowCache[key]) { return glowCache[key]; }
        var S = 64, c = document.createElement('canvas');
        c.width = c.height = S;
        var g = c.getContext('2d');
        var grd = g.createRadialGradient(S / 2, S / 2, 0, S / 2, S / 2, S / 2);
        grd.addColorStop(0, 'rgba(' + key + ',1)');
        grd.addColorStop(0.18, 'rgba(' + key + ',0.70)');
        grd.addColorStop(0.45, 'rgba(' + key + ',0.18)');
        grd.addColorStop(1, 'rgba(' + key + ',0)');
        g.fillStyle = grd;
        g.beginPath(); g.arc(S / 2, S / 2, S / 2, 0, 6.2832); g.fill();
        glowCache[key] = c;
        return c;
    }

    function rgbKeyOf(cstr) { return cstr.slice(5, -1); }   // 'rgba(96,165,250,' → '96,165,250'

    /* ================= 星夜彩蛋的过渡设计（2026-09-27 第四轮） =================
       进入：原有那批粒子**一点不动**（颜色 / 半径 / 位置 / 数量全不改），
             夜色层随 eggFade 平滑压暗（浅色底不会「啪」地变黑），
             碎星分批生成、逐颗淡入（约 1.1s），像背景慢慢浮现出细细小小的星星；
             连线的浓淡、鼠标牵引的强度也随 eggFade 一起过渡 —— 不会突然「松手」。
       退出：反向 —— 碎星逐颗淡出、夜色褪去、原有亮点回到常规交互；
             背景完全退净后才派发 air-egg-bg-done，外层这时才移除 air-egg 让控件淡入。
       ======================================================================== */

    /* ============ 远景布景：星云雾 / 银河带 / 地平线（2026-09-27 第五轮） ============
       ⚠️ 银河带一度被换成极光带（第七轮），又按用户要求换回来（第八轮）：极光「不太好看」；
          银河带保留，但**不要往带里加密星点**（那样「很乱」）—— 只用柔光显形。
       全部只在彩蛋态绘制，并且一律乘 eggFade —— 进入时随夜色一起浮现，退出时随之褪去。
       想调浓淡/形状，改下面这组 SCENE_* 常量即可。 */
    var SCENE_NEBULA_A   = 0.30;         // 星云雾最亮处的不透明度（贴图内已含 0.55 峰值，这里再乘）
    var SCENE_BAND_A     = 0.13;         // 银河带中心亮度（**只用柔光显形**，不往带里加密星点 —— 用户嫌那样「很乱」）
    var SCENE_BAND_W     = [0.19, 0.27]; // 银河带宽度（占较长边的比例；用户要求「再稍微大一点点」）
    var SCENE_GROUND_A   = 0.38;         // 地平线暖光强度（0.16 时太淡、翻不成暖色）
    var SCENE_RIDGE_Y    = [0.885, 0.955]; // 山脊起伏范围（屏幕高度比例）
    var SCENE_TREE_N     = 14;            // 山脊上的针叶树「尝试」数量（避让信号塔/小屋后实际约 11~13 棵）
    var SCENE_SMOKE_N    = 5;             // 小屋的炊烟团数

    var nebulas = [];                    // 星云雾：{ tex, x, y, r, ph, sp }
    var band = null;                     // 银河带：{ ang, cx, cy, w }

    /* ==================== 「Hue」式变色（2026-09-27 第十三轮） ====================
       参考 Hue 的机制：**长按**一颗星 → 整个背景变成那颗星的颜色，
       同色的星星于是融进背景里消失；背景上再用 destination-out 「挖空」出内容
       （文字或剪影），透出底下的深夜色。再长按同色的星 → 退回星夜。
       色槽顺序与 COLORS_DARK 一致：0 蓝 / 1 紫 / 2 青 / 3 粉 / 4 黄。 */
    var HUE_FADE = 0.8;                  // 变色过渡时长（秒）
    var HUE_TINTS = [
        { rgb: [96, 165, 250],  kind: 'text',   text: '开发：immersing' },
        { rgb: [167, 139, 250], kind: 'text',   text: '灵感来源：Alto\'s Adventure & Hue' },
        { rgb: [56, 189, 248],  kind: 'text',   text: '背景音乐：StarWish 心愿' },
        { rgb: [244, 114, 182], kind: 'none',   text: '' },                    // 粉色：内容待定
        { rgb: [251, 191, 36],  kind: 'sprite' }                               // 黄色：少女剪影
    ];
    var huePick = -1;                    // 当前色槽（-1 = 星夜）
    var hueFrom = null, hueTo = null;    // 换色时：起色 / 终色（做颜色插值，避免直接跳变）
    var hueMix = 1;                      // 插值进度 0~1
    var HUE_SWAP = 0.7;                  // 换色过渡时长（秒）
    var HUE_KEEP_MS = 9000;              // 变色后保留多久自动还原（毫秒）—— 渗开要 1s，5s 太短（文字刚出来就收回了）
    var HUE_FADE_OUT = 1.5;              // **退出时的渐隐时长**：比进入慢一倍，消失也要有渐变的余韵
    var hueShow = -1;                    // 真正在画的那个色槽（退回时它停留到渐隐结束，所以不会「一步消失」）
    var HUE_SPREAD = 1.0;                // 新颜色从「点击处」渗开铺满的时长（秒）
    var hueSpread = 1;                   // 渗开进度 0~1（1 = 已铺满）
    var hueCX = 0, hueCY = 0;            // 渗开圆心（点的那颗星的位置）
    var hueR = 1e9;                      // 当前渗开半径（供「同色星被扫到才消失」用）
    var spreadCv = null;                 // 渗开用的离屏画布（复用，省得每帧新建）
    var hueUntil = 0;                    // 自动还原的时间戳
    var hueFromTex = null;               // 换色时的「起色」贴图
    var hueTexCache = {};                // 色槽 → 带油画笔触质感的整屏贴图
    var hueFade = 0;                     // 变色过渡进度
    var hueGirl = null;                  // 少女剪影素材

    (function () {
        var im = new Image();
        im.onload = function () { hueGirl = im; };
        im.src = '/stardust-girl.png';
    })();

    /* 生成某个色槽的「色 + 油画笔触」贴图：底色铺满后，刷上大量同向短笔触（亮度微扰），
       再叠一层极淡暗角 —— 这样背景就不是一块死纯色，而有刷子刷过的油画感。
       每色槽只生成一次并缓存；换色时两张贴图交叉淡入淡出，所以过渡依旧平滑。 */
    function hueTex(ti) {
        if (hueTexCache[ti]) { return hueTexCache[ti]; }
        var tw = Math.max(2, Math.round(W / 2)), th = Math.max(2, Math.round(H / 2));
        var c = document.createElement('canvas');
        c.width = tw; c.height = th;
        var g2 = c.getContext('2d');
        var v = HUE_TINTS[ti].rgb;
        g2.fillStyle = 'rgb(' + v[0] + ',' + v[1] + ',' + v[2] + ')';
        g2.fillRect(0, 0, tw, th);
        var N = Math.round(tw * th / 230);
        var cl = function (n) { return Math.max(0, Math.min(255, Math.round(n))); };
        g2.lineCap = 'round';
        for (var i = 0; i < N; i++) {
            var x = Math.random() * tw, y = Math.random() * th;
            var len = 5 + Math.random() * 24;
            var ang = -0.32 + (Math.random() - 0.5) * 0.44;      // 统一斜向 → 像刷子刷过
            var k = (Math.random() - 0.5) * 0.34;                 // 明暗微扰
            g2.strokeStyle = 'rgba(' + cl(v[0] * (1 + k)) + ',' + cl(v[1] * (1 + k)) + ',' + cl(v[2] * (1 + k)) + ',0.5)';
            g2.lineWidth = 1.2 + Math.random() * 3.4;
            g2.beginPath();
            g2.moveTo(x, y);
            g2.lineTo(x + Math.cos(ang) * len, y + Math.sin(ang) * len);
            g2.stroke();
        }
        // 淡出感：以月亮所在的位置为最浓处，向外一圈圈变淡（像水彩晕开），角落最淡最沉
        var cxm = 0.045 * tw, cym = 0.06 * th;
        var vg = g2.createRadialGradient(cxm, cym, 0, cxm, cym, Math.max(tw, th) * 0.98);
        vg.addColorStop(0, 'rgba(0,0,0,0)');
        vg.addColorStop(0.40, 'rgba(0,0,0,0.07)');
        vg.addColorStop(0.75, 'rgba(0,0,0,0.17)');
        vg.addColorStop(1, 'rgba(0,0,0,0.28)');
        g2.fillStyle = vg;
        g2.fillRect(0, 0, tw, th);
        hueTexCache[ti] = c;
        return c;
    }

    /* 当前屏幕上正在显示的色（换色过渡中会是插值出来的中间色） */
    function curHueRGB() {
        if (huePick < 0) { return [128, 128, 128]; }
        var to = HUE_TINTS[huePick].rgb;
        if (!hueFrom || hueMix >= 1) { return to; }
        var k = hueMix;
        return [Math.round(hueFrom[0] + (to[0] - hueFrom[0]) * k),
                Math.round(hueFrom[1] + (to[1] - hueFrom[1]) * k),
                Math.round(hueFrom[2] + (to[2] - hueFrom[2]) * k)];
    }

    /* 单击选色：命中哪颗星就切到哪个色槽；**同色再点 = 退回星空**；点空白不改变背景 */
    function pickHue(ti, x, y) {
        if (ti === null || ti === undefined || ti < 0 || ti > 4) { return; }   // 点空白：什么都不做
        if (huePick === ti) {
            repaintSlot(ti, true); huePick = -1; hueUntil = 0;                  // 同色再点 → 退回星空
            return;
        }
        if (huePick >= 0) { repaintSlot(huePick, true); }                       // 旧色槽还原成星空色
        hueFrom = curHueRGB();
        hueFromTex = (huePick >= 0) ? hueTex(huePick) : null;
        hueTo = HUE_TINTS[ti].rgb;
        hueMix = 0;                                                            // 从起色平滑插到终色
        huePick = ti;
        hueShow = ti;
        hueCX = (typeof x === 'number') ? x : W / 2;                            // 渗开圆心 = 被点的那颗星
        hueCY = (typeof y === 'number') ? y : H / 2;
        hueSpread = 0;                                                          // 从这一点开始渗开
        hueUntil = performance.now() + HUE_KEEP_MS;                             // 5 秒后自动还原
        repaintSlot(ti, false);
    }

    /* ============ 各颜色世界的场景元素 ============
       性能要点：静态部分（碎点带 / 星座 / 针叶林 / 雾 / 太阳 / 满月 / 芦苇）预渲染成
       一张**半分辨率遮罩贴图**并缓存，每帧只需一次 drawImage 就完成挖空；
       只有真正会动的（花瓣飘落、飞鸟、云带漂移、极光呼吸）才逐帧画。
       色槽索引：0 蓝 / 1 紫 / 2 青 / 3 粉 / 4 黄。 */
    /* 同色系的明暗色：大面积元素（云、林、芦苇…）用这个画，而不是挖空 ——
       挖空会透出底下的深夜色，面积一大就是「黑漆漆的一大片」。 */
    function tintDark(ti, k) {
        var c = HUE_TINTS[ti].rgb;
        var f = function (v) { return Math.max(0, Math.min(255, Math.round(v * k))); };
        return 'rgb(' + f(c[0]) + ',' + f(c[1]) + ',' + f(c[2]) + ')';
    }
    function tintLight(ti, k) {
        var c = HUE_TINTS[ti].rgb;
        var f = function (v) { return Math.round(v + (255 - v) * k); };
        return 'rgb(' + f(c[0]) + ',' + f(c[1]) + ',' + f(c[2]) + ')';
    }

    var hueMaskCache = {};
    var hueToneCache = {};
    var hueMaskKey = '';

    function hueSceneMask(ti) {
        var key = hueMaskKey + '#' + ti;
        if (hueMaskCache[key]) { return hueMaskCache[key]; }
        var mw = Math.max(2, Math.round(W / 2)), mh = Math.max(2, Math.round(H / 2));
        var c = document.createElement('canvas');
        c.width = mw; c.height = mh;
        var g = c.getContext('2d');
        var w = mw, h = mh, i, k, x, y, r;
        g.fillStyle = '#fff';
        if (ti === 0) {
            g.beginPath(); g.arc(w * 0.23, h * 0.23, h * 0.072, 0, 6.2832); g.fill();   // 蓝：一轮满月
        } else if (ti === 4) {
            g.beginPath(); g.arc(w * 0.32, h * 0.62, h * 0.098, 0, 6.2832); g.fill();   // 黄：落日
        }
        hueMaskCache[key] = c;
        return c;
    }

    /* 「色底 + 远山 + 该色焦点」的合并贴图（缓存）。
       统一骨架：五个世界共用**同一条两层远山剪影** —— 之前各画各的（云带/树林/雾/芦苇），
       既不统一又显得杂。现在每个世界只有：地平线 + 一个焦点 + 一种飘落物。 */
    function hueToneMask(ti) {
        var key2 = hueMaskKey + '#combo' + ti;
        if (hueToneCache[key2]) { return hueToneCache[key2]; }
        var mw = Math.max(2, Math.round(W / 2)), mh = Math.max(2, Math.round(H / 2));
        var c = document.createElement('canvas');
        c.width = mw; c.height = mh;
        var g = c.getContext('2d');
        g.drawImage(hueTex(ti), 0, 0, mw, mh);            // ① 色底（油画笔触 + 从月亮向外的淡出）
        var w = mw, h = mh, i, k, x, y;

        /* ② 统一地平线：两层远山（远浅近深），五个世界同一条线 */
        var R1 = [0.795, 0.838, 0.812, 0.858, 0.832, 0.868, 0.846, 0.878, 0.862];
        var R2 = [0.905, 0.922, 0.910, 0.936, 0.916, 0.926, 0.942, 0.928, 0.916];
        var rows = [[R1, 0.46], [R2, 0.30]];
        for (i = 0; i < 2; i++) {
            g.fillStyle = tintDark(ti, rows[i][1]);
            g.beginPath();
            g.moveTo(0, h);
            for (k = 0; k < rows[i][0].length; k++) { g.lineTo(w * (k / (rows[i][0].length - 1)), h * rows[i][0][k]); }
            g.lineTo(w, h);
            g.closePath();
            g.fill();
        }

        /* ③ 各色焦点（每色最多一处，保持干净） */
        if (ti === 0) {
            /* 海蓝 · 月夜：满月外侧的亮晕（挖空的月在 hueSceneMask 里） */
            var gg = g.createRadialGradient(w * 0.23, h * 0.23, h * 0.070, w * 0.23, h * 0.23, h * 0.26);
            gg.addColorStop(0, 'rgba(255,255,255,0.36)');
            gg.addColorStop(1, 'rgba(255,255,255,0)');
            g.fillStyle = gg; g.fillRect(0, 0, w, h);
        } else if (ti === 1) {
            /* 紫 · 星尘：一条斜向星尘 + 一组星座 */
            var ang = -0.28, ux = Math.cos(ang), uy = Math.sin(ang);
            var nxx = -uy, nyy = ux;
            for (i = 0; i < 34; i++) {
                var tt = (i / 34 - 0.5) * 1.35;
                var off = (((i * 7919) % 100) / 100 - 0.5) * h * 0.13;
                x = w * 0.5 + ux * tt * w + nxx * off;
                y = h * 0.44 + uy * tt * w + nyy * off;
                g.fillStyle = 'rgba(255,255,255,' + (0.22 + ((i * 17) % 38) / 100).toFixed(2) + ')';
                g.beginPath(); g.arc(x, y, 0.7 + ((i * 31) % 6) * 0.26, 0, 6.2832); g.fill();
            }
            var stz = [[0.20, 0.26], [0.30, 0.19], [0.38, 0.31], [0.31, 0.41]];
            g.strokeStyle = 'rgba(255,255,255,0.40)';
            g.lineWidth = 1.0;
            g.beginPath();
            g.moveTo(stz[0][0] * w, stz[0][1] * h);
            for (k = 1; k < stz.length; k++) { g.lineTo(stz[k][0] * w, stz[k][1] * h); }
            g.stroke();
            g.fillStyle = 'rgba(255,255,255,0.72)';
            for (k = 0; k < stz.length; k++) { g.beginPath(); g.arc(stz[k][0] * w, stz[k][1] * h, 1.4, 0, 6.2832); g.fill(); }
        } else if (ti === 3) {
            /* 粉 · 落樱：加一层明暗层次 —— 之前这里什么都没有，所以显得平、没有淡出的纵深 */
            var pg = g.createRadialGradient(w * 0.32, h * 0.30, 0, w * 0.32, h * 0.30, Math.max(w, h) * 0.74);
            pg.addColorStop(0, 'rgba(255,255,255,0.15)');
            pg.addColorStop(1, 'rgba(0,0,0,0.11)');
            g.fillStyle = pg; g.fillRect(0, 0, w, h);
        } else if (ti === 4) {
            /* 黄 · 落日：暖晕（挖空的日在 hueSceneMask 里） */
            var gs = g.createRadialGradient(w * 0.32, h * 0.62, h * 0.095, w * 0.32, h * 0.62, h * 0.42);
            gs.addColorStop(0, 'rgba(255,248,220,0.48)');
            gs.addColorStop(1, 'rgba(255,240,200,0)');
            g.fillStyle = gs; g.fillRect(0, 0, w, h);
        }
        /* 天蓝（2）：留白，极光在 glow 层 —— 保持干净 */
        hueToneCache[key2] = c;
        return c;
    }

    /* ============ 会动的部分：全部是**黑色剪影** ============
       蓝＝海鸥飞过 / 青＝雪花飘落 / 粉＝樱花飘落 / 黄＝枫叶飘落 */
    var INK = 'rgba(11,15,22,0.94)';

    /* 形状预渲染：枫叶 / 雪花 / 樱花各做成一张小贴图（96px），
       每帧只做 translate+rotate+drawImage —— 比每帧逐条描线省得多（黄世界曾因此掉到 46fps）。 */
    /* 真正的枫叶轮廓（Path2D，50 为半径基准）—— 之前用五个三角拼的，不像枫叶 */
    var MAPLE_D = 'M50 2 L57 23 L71 16 L67 31 L87 26 L76 41 L96 48 L76 55 L85 69 L66 62 L68 80 L55 68 L50 98 '
                + 'L45 68 L32 80 L34 62 L15 69 L24 55 L4 48 L24 41 L13 26 L33 31 L29 16 L43 23 Z';
    var maplePath2D = (typeof Path2D !== 'undefined') ? new Path2D(MAPLE_D) : null;

    var shapeTexCache = {};
    function shapeTex(kind) {
        if (shapeTexCache[kind]) { return shapeTexCache[kind]; }
        var S = 96, c = document.createElement('canvas');
        c.width = c.height = S;
        var g = c.getContext('2d');
        var r = S * 0.30, cx = S / 2, cy = S / 2, k, a, a2;
        g.fillStyle = INK;
        g.strokeStyle = INK;
        g.lineCap = 'round';
        if (kind === 'maple') {
            g.save();
            g.translate(cx, cy);
            g.scale(r * 1.5 / 50, r * 1.5 / 50);
            g.translate(-50, -50);
            if (maplePath2D) { g.fill(maplePath2D); }
            g.restore();
        } else if (kind === 'snow') {
            g.lineWidth = Math.max(1, r * 0.22);
            for (k = 0; k < 6; k++) {
                a = k * 1.0472;
                g.beginPath();
                g.moveTo(cx, cy);
                g.lineTo(cx + Math.cos(a) * r * 1.5, cy + Math.sin(a) * r * 1.5);
                g.stroke();
                for (var sgn = -1; sgn <= 1; sgn += 2) {
                    a2 = a + sgn * 0.75;
                    g.beginPath();
                    g.moveTo(cx + Math.cos(a) * r * 0.90, cy + Math.sin(a) * r * 0.90);
                    g.lineTo(cx + Math.cos(a) * r * 0.90 + Math.cos(a2) * r * 0.63,
                             cy + Math.sin(a) * r * 0.90 + Math.sin(a2) * r * 0.63);
                    g.stroke();
                }
            }
        } else if (kind === 'sakura') {
            for (k = 0; k < 5; k++) {
                a = k * 1.2566;
                g.beginPath();
                g.ellipse(cx + Math.cos(a) * r * 0.70, cy + Math.sin(a) * r * 0.70, r * 0.54, r * 0.38, a, 0, 6.2832);
                g.fill();
            }
            g.beginPath(); g.arc(cx, cy, r * 0.24, 0, 6.2832); g.fill();
        }
        shapeTexCache[kind] = c;
        return c;
    }

    /* 把形状贴图按角度画上去 */
    function stamp(kind, x, y, r, rot) {
        var tex = shapeTex(kind);
        var S = r * 2.6;                     // 贴图里形状约占半径的 1.5 倍
        ctx.save();
        ctx.translate(x, y);
        ctx.rotate(rot);
        ctx.drawImage(tex, -S / 2, -S / 2, S, S);
        ctx.restore();
    }

    function drawHueSceneMove(ti, t) {
        var i, x, y;
        if (ti === 0) {
            /* 蓝 · 海鸥飞过：两只翅膀 + 扇动 */
            ctx.strokeStyle = INK;
            ctx.lineWidth = Math.max(1.8, W * 0.0019);
            ctx.lineCap = 'round';
            for (i = 0; i < 4; i++) {
                var ph = (t * 0.052 + i * 0.26) % 1.18 - 0.09;
                x = W * ph;
                y = H * (0.24 + i * 0.085) + Math.sin(t * 0.8 + i * 2.1) * 9;
                var flap = Math.sin(t * 2.6 + i * 1.7);
                var w2 = W * 0.0105;
                ctx.beginPath();
                ctx.moveTo(x - w2 * 1.6, y + w2 * 0.55 * flap);
                ctx.quadraticCurveTo(x - w2 * 0.8, y - w2 * 0.95, x, y);
                ctx.quadraticCurveTo(x + w2 * 0.8, y - w2 * 0.95, x + w2 * 1.6, y + w2 * 0.55 * flap);
                ctx.stroke();
            }
        } else if (ti === 2) {
            /* 青 · 雪花飘落 */
            for (i = 0; i < 8; i++) {
                var fy = (t * 0.030 + i * 0.115) % 1;
                y = H * (0.04 + fy * 0.92);
                x = W * (0.06 + ((i * 149) % 100) / 100 * 0.87) + Math.sin(t * 0.42 + i) * W * 0.013;
                stamp('snow', x, y, H * 0.0115, t * 0.35 + i);
            }
        } else if (ti === 3) {
            /* 粉 · 樱花飘落 */
            for (i = 0; i < 11; i++) {
                var fy2 = (t * 0.038 + i * 0.128) % 1;
                y = H * (0.05 + fy2 * 0.90);
                x = W * (0.09 + ((i * 173) % 100) / 100 * 0.81) + Math.sin(t * 0.52 + i) * W * 0.021;
                stamp('sakura', x, y, H * 0.0125, t * 0.55 + i);
            }
        } else if (ti === 4) {
            /* 黄 · 枫叶飘落 */
            for (i = 0; i < 9; i++) {
                var fy3 = (t * 0.036 + i * 0.112) % 1;
                y = H * (0.04 + fy3 * 0.92);
                x = W * (0.07 + ((i * 197) % 100) / 100 * 0.85) + Math.sin(t * 0.46 + i * 1.4) * W * 0.027;
                stamp('maple', x, y, H * 0.0145, t * 0.85 + i);
            }
        }
    }

    /* 更亮的元素（叠在色层之上）：青世界的极光帷幕。
       做法：预渲染**一条**竖向极光贴图，每帧 5 次小尺寸 drawImage。
       ⚠️ 别改成「整屏极光贴图 + 一次全屏 drawImage」—— 那样填充的是 2M 像素，
       反而比 5 条窄条（合计约 0.1M 像素）慢，实测青色世界会从 54fps 掉到 43fps。 */
    var auroraStrip = null;
    function auroraStripTex() {
        if (auroraStrip) { return auroraStrip; }
        var w = Math.max(8, Math.round(W * 0.075 / 2)), h = Math.max(8, Math.round(H * 0.58 / 2));
        var c = document.createElement('canvas');
        c.width = w; c.height = h;
        var g = c.getContext('2d');
        var gr = g.createLinearGradient(0, 0, 0, h);
        gr.addColorStop(0, 'rgba(206,255,246,0.95)');
        gr.addColorStop(0.5, 'rgba(130,240,212,0.42)');
        gr.addColorStop(1, 'rgba(130,240,212,0)');
        g.fillStyle = gr;
        g.fillRect(0, 0, w, h);
        g.globalCompositeOperation = 'destination-in';            // 两侧柔化
        var hg = g.createLinearGradient(0, 0, w, 0);
        hg.addColorStop(0, 'rgba(0,0,0,0)');
        hg.addColorStop(0.5, 'rgba(0,0,0,1)');
        hg.addColorStop(1, 'rgba(0,0,0,0)');
        g.fillStyle = hg;
        g.fillRect(0, 0, w, h);
        auroraStrip = c;
        return c;
    }

    function drawHueSceneGlow(ti, t) {
        if (ti !== 2) { return; }
        var strip = auroraStripTex();
        var breathe = 0.78 + 0.22 * Math.sin(t * 0.5);
        for (var i = 0; i < 5; i++) {
            var ax = W * (0.16 + i * 0.18) + Math.sin(t * 0.16 + i * 1.3) * W * 0.02;
            var aw = W * (0.075 + (i % 3) * 0.030);
            var ah = H * (0.42 + (i % 3) * 0.10);
            ctx.globalAlpha = Math.min(1, (0.90 - (i % 3) * 0.18) * breathe);
            ctx.drawImage(strip, ax - aw / 2, H * 0.06, aw, ah);
        }
    }

    /* 把某颗星的颜色统一成该色槽的标准色（这样背景色和星星色完全一致，才会「隐身」） */
    function repaintSlot(ti, restore) {
        var pal = (document.documentElement.getAttribute('data-theme') === 'dark') ? COLORS_DARK : COLORS_LIGHT;
        var tint = restore ? pal[ti] : ('rgba(' + HUE_TINTS[ti].rgb[0] + ',' + HUE_TINTS[ti].rgb[1] + ',' + HUE_TINTS[ti].rgb[2] + ',');
        for (var i = 0; i < ps.length; i++) { if (ps[i].ti === ti) { ps[i].c = tint; } }
    }

    var ridge = [];                      // 山脊折线（比例坐标）
    var trees = [];                      // 山脊上的针叶树：{ x, w, h }
    var house = null;                    // 冒炊烟的小屋：{ x, w, h }
    var smokes = [];                     // 炊烟团：{ ph, sp, dx }
    var towerX = 0.68;                   // 信号塔位置（比例）
    var farCv = null;                    // 远景合并贴图（星云雾+银河带+地平线暖光，半分辨率，一次绘制）
    var sceneW = 0, sceneH = 0;
    var NEBULA_COLORS = [[26, 40, 78], [42, 30, 70], [14, 46, 66]];

    /* 柔光斑贴图（星云雾用），按颜色缓存 */
    function nebulaTex(rgb) {
        var key = 'nb' + rgb.join(',');
        if (glowCache[key]) { return glowCache[key]; }
        var S = 128, c = document.createElement('canvas');
        c.width = c.height = S;
        var g = c.getContext('2d');
        var grd = g.createRadialGradient(S / 2, S / 2, 0, S / 2, S / 2, S / 2);
        grd.addColorStop(0, 'rgba(' + rgb.join(',') + ',0.55)');
        grd.addColorStop(0.45, 'rgba(' + rgb.join(',') + ',0.20)');
        grd.addColorStop(1, 'rgba(' + rgb.join(',') + ',0)');
        g.fillStyle = grd;
        g.beginPath(); g.arc(S / 2, S / 2, S / 2, 0, 6.2832); g.fill();
        glowCache[key] = c;
        return c;
    }

    function buildFarTex() {
        if (!W || !H) { return null; }
        var cw = Math.max(2, Math.round(W / 2)), ch = Math.max(2, Math.round(H / 2));
        var c = document.createElement('canvas');
        c.width = cw; c.height = ch;
        var g = c.getContext('2d');
        var sx = cw / W, sy = ch / H;

        // ① 星云雾 2~3 块
        for (var i = 0; i < nebulas.length; i++) {
            var nb = nebulas[i];
            var R = nb.r * Math.max(W, H) * sx;
            g.globalAlpha = SCENE_NEBULA_A * (0.7 + 0.3 * Math.sin(nb.ph));
            g.drawImage(nb.tex, nb.x * W * sx - R, nb.y * H * sy - R, R * 2, R * 2);
        }
        g.globalAlpha = 1;

        // ② 银河带：一条斜穿的柔光带（沿带方向的 5 段线性渐变；**不带星点加密**）
        if (band) {
            g.save();
            g.translate(band.cx * W * sx, band.cy * H * sy);
            g.rotate(band.ang);
            var len = Math.sqrt(W * W + H * H) * 1.2 * sx;
            var halfW = band.w * Math.max(W, H) * sx;
            var grd = g.createLinearGradient(0, -halfW, 0, halfW);
            grd.addColorStop(0, 'rgba(150,175,235,0)');
            grd.addColorStop(0.36, 'rgba(150,175,235,' + (SCENE_BAND_A * 0.55).toFixed(3) + ')');
            grd.addColorStop(0.5, 'rgba(188,206,248,' + SCENE_BAND_A.toFixed(3) + ')');
            grd.addColorStop(0.64, 'rgba(150,175,235,' + (SCENE_BAND_A * 0.55).toFixed(3) + ')');
            grd.addColorStop(1, 'rgba(150,175,235,0)');
            g.fillStyle = grd;
            g.fillRect(-len / 2, -halfW, len, halfW * 2);
            g.restore();
        }

        // ③ 地平线暖光：从山脊最高处往上的「天边辉光」
        var ridgeTop = H;
        for (var k = 0; k < ridge.length; k++) { if (ridge[k][1] * H < ridgeTop) { ridgeTop = ridge[k][1] * H; } }
        var gh = ch * 0.52;                              // 暖光覆盖的高空范围要够，否则贴图缩小后会被冲淡
        var y0 = ridgeTop * sy - gh * 0.50;
        var gg = g.createLinearGradient(0, y0 + gh, 0, y0);
        gg.addColorStop(0, 'rgba(255,150,70,' + SCENE_GROUND_A.toFixed(3) + ')');
        gg.addColorStop(0.38, 'rgba(255,138,66,' + (SCENE_GROUND_A * 0.34).toFixed(3) + ')');
        gg.addColorStop(1, 'rgba(255,138,66,0)');
        g.fillStyle = gg;
        g.fillRect(0, y0, cw, gh);
        return c;
    }

    /* 山脊线在某个比例 x 处的高度（线性插值）。
       ⚠️ 之前树/房子直接取「最近的折线顶点」，斜坡处就和地面错开 —— 看起来悬在半空。 */
    function ridgeYAt(xr) {
        if (!ridge.length) { return 0.92; }
        var pp = Math.max(0, Math.min(1, xr)) * (ridge.length - 1);
        var i0 = Math.floor(pp), i1 = Math.min(ridge.length - 1, i0 + 1);
        var f = pp - i0;
        return ridge[i0][1] * (1 - f) + ridge[i1][1] * f;
    }

    /* 进入彩蛋时布置一次：星云雾位置、银河带方向、山脊形状、塔的位置 */
    function buildScene() {
        nebulas.length = 0;
        var n = 2 + (Math.random() < 0.5 ? 1 : 0);
        for (var i = 0; i < n; i++) {
            nebulas.push({
                tex: nebulaTex(NEBULA_COLORS[(Math.random() * NEBULA_COLORS.length) | 0]),
                x: 0.08 + Math.random() * 0.84,
                y: 0.05 + Math.random() * 0.5,
                r: 0.22 + Math.random() * 0.26,
                ph: Math.random() * 6.2832,
                sp: 0.012 + Math.random() * 0.022
            });
        }
        // 银河带：每次进入随机一条斜穿的柔光带（只改方向与位置，不带任何星点加密）
        band = {
            ang: -(12 + Math.random() * 18) * Math.PI / 180,
            cx: 0.5 + (Math.random() - 0.5) * 0.18,
            cy: 0.46 + (Math.random() - 0.5) * 0.16,
            w: SCENE_BAND_W[0] + Math.random() * (SCENE_BAND_W[1] - SCENE_BAND_W[0])
        };
        ridge.length = 0;
        var segs = 30, h = 0.5;
        for (var k = 0; k <= segs; k++) {
            h = 0.55 * h + 0.45 * Math.random();        // 一阶平滑噪声 → 起伏自然的山脊
            ridge.push([k / segs, SCENE_RIDGE_Y[0] + h * (SCENE_RIDGE_Y[1] - SCENE_RIDGE_Y[0])]);
        }
        towerX = 0.55 + Math.random() * 0.3;

        // 小屋：坐在山脊线上，避开信号塔
        house = { x: 0.10 + Math.random() * 0.72, w: 0.024, h: 0.030 };   // 收窄：原来 0.036 宽、比例太扁
        if (Math.abs(house.x - towerX) < 0.07) { house.x += 0.16; }
        if (house.x > 0.92) { house.x -= 0.34; }
        smokes.length = 0;
        for (var si = 0; si < SCENE_SMOKE_N; si++) {
            smokes.push({ ph: si / SCENE_SMOKE_N + Math.random() * 0.06,
                          sp: 0.05 + Math.random() * 0.035,
                          dx: (Math.random() - 0.5) * 0.9 });
        }

        // 树：山脊线上零散的针叶树（避开信号塔和小屋）
        trees.length = 0;
        var treeTry = SCENE_TREE_N + ((Math.random() * 4) | 0);
        for (var ti = 0; ti < treeTry; ti++) {
            var tx = 0.03 + Math.random() * 0.94;
            if (Math.abs(tx - towerX) < 0.05) { continue; }
            if (Math.abs(tx - house.x) < 0.05) { continue; }
            trees.push({ x: tx, w: 0.009 + Math.random() * 0.008, h: 0.038 + Math.random() * 0.038 });   // 用户要求「树再高一点」
        }

        sceneW = 0; sceneH = 0;                          // 触发贴图重建
    }

    /* 星云雾 + 天际暖光（已合并贴图）与极光层（要摆动，单独画），都在夜色之上、星点之下 */
    function drawFarScene(now, t) {
        if (farCv) {
            var breathe = 0.9 + 0.1 * Math.sin(t * 0.13);  // 极慢整体呼吸（约 48s 一个周期）
            ctx.globalAlpha = Math.min(1, eggFade * breathe);
            ctx.drawImage(farCv, 0, 0, W, H);
            ctx.globalAlpha = 1;
        }
        ctx.globalAlpha = 1;
    }

    /* 地平线：暖光 + 山脊剪影 + 信号塔（画在星点之上，自然遮住地平线以下的星） */
    function drawGround(now, t) {
        if (!ridge.length) { return; }
        window.__groundDrawnAt = now;      // 只读诊断标志
        // （地平线暖光已并入 farCv 合并贴图，这里只画剪影本身）

        ctx.globalAlpha = Math.min(1, 0.94 * eggFade);
        ctx.fillStyle = '#05080f';
        ctx.beginPath();
        ctx.moveTo(0, H);
        for (var i = 0; i < ridge.length; i++) { ctx.lineTo(ridge[i][0] * W, ridge[i][1] * H); }
        ctx.lineTo(W, H);
        ctx.closePath();
        ctx.fill();

        // ③ 山脊上的针叶树：三层三角叠成
        if (trees.length) {
            ctx.globalAlpha = Math.min(1, 0.95 * eggFade);
            ctx.fillStyle = '#05080f';
            ctx.beginPath();
            for (var tk = 0; tk < trees.length; tk++) {
                var tr = trees[tk];
                var tbase = ridgeYAt(tr.x) * H + 17;     // 沉进山体：山脊是斜坡，树底是平的，下沉量要吃掉整段坡度
                for (var lv = 0; lv < 3; lv++) {
                    var ky = tbase - tr.h * H * lv * 0.30;
                    var kw = tr.w * W * (1 - lv * 0.24);
                    var kh = tr.h * H * 0.48;
                    ctx.moveTo(tr.x * W - kw, ky);
                    ctx.lineTo(tr.x * W, ky - kh);
                    ctx.lineTo(tr.x * W + kw, ky);
                    ctx.closePath();
                }
            }
            ctx.fill();
        }

        // ④ 冒炊烟的小屋：墙 + 屋顶 + 烟囱 + 一扇暖窗
        if (house) {
            var hx = house.x * W, hw = house.w * W, hh = house.h * H;
            var hy = ridgeYAt(house.x) * H + 26;             // 同上：房子更宽，下沉量要更大
            ctx.globalAlpha = Math.min(1, 0.97 * eggFade);
            ctx.fillStyle = '#000000';                      // 与塔一致：纯黑剪影
            ctx.beginPath();
            ctx.rect(hx - hw / 2, hy - hh, hw, hh);          // 墙
            ctx.moveTo(hx - hw * 0.66, hy - hh);
            ctx.lineTo(hx, hy - hh - hh * 0.55);             // 屋顶
            ctx.lineTo(hx + hw * 0.66, hy - hh);
            ctx.closePath();
            ctx.fill();
            // 烟囱：明显高出屋脊（原来只到 hh*0.44，太短）
            ctx.fillRect(hx + hw * 0.26, hy - hh - hh * 1.02, hw * 0.17, hh * 0.74);

            // 门：门缝里透出来的暖光（比窗暗一档）
            var doorA = 0.55 + 0.45 * Math.sin(t * 0.07 + house.x * 9);
            ctx.globalAlpha = Math.min(1, 0.26 * doorA * eggFade);
            ctx.fillStyle = 'rgba(255,186,118,1)';
            ctx.fillRect(hx - hw * 0.30, hy - hh * 0.52, hw * 0.22, hh * 0.52);

            // 窗：暖光，慢慢呼吸
            var winA = 0.5 + 0.5 * Math.sin(t * 0.11 + house.x * 12);
            ctx.globalAlpha = Math.min(1, (0.35 + 0.5 * winA) * eggFade);
            ctx.fillStyle = 'rgba(255,204,142,1)';
            ctx.fillRect(hx + hw * 0.06, hy - hh * 0.70, hw * 0.24, hh * 0.22);

            // ⑤ 炊烟：几团烟从（加长后的）烟囱口往上飘，边飘边胀、边淡
            var syx = hx + hw * 0.345, syy = hy - hh - hh * 1.02;
            for (var sm = 0; sm < smokes.length; sm++) {
                var sk = smokes[sm];
                var tt2 = (sk.ph + t * sk.sp) % 1;
                var rise = tt2 * hh * 2.8;
                var rad2 = (0.9 + tt2 * 2.6) * (W * 0.0021);
                ctx.globalAlpha = Math.min(1, (1 - tt2) * (1 - tt2) * 0.30 * eggFade);
                ctx.fillStyle = 'rgba(206,218,236,1)';
                ctx.beginPath();
                ctx.arc(syx + sk.dx * W * 0.012 * tt2 + Math.sin(t * 0.45 + sk.ph * 6.2832) * 2.4,
                        syy - rise, rad2, 0, 6.2832);
                ctx.fill();
            }
        }

        // 信号塔剪影：细高塔 + 两道斜撑，塔顶一点呼吸的暖灯
        var gy = ridgeYAt(towerX) * H + 10;              // 塔底同样按脊线插值落座（原来取最近顶点，斜坡处会露缝）
        var tw = Math.max(3, W * 0.005);
        var th = H * 0.115;                          // 用户要求「灯塔再高一点」
        ctx.globalAlpha = Math.min(1, 0.97 * eggFade);
        ctx.fillStyle = '#000000';                    // 塔身 = 纯黑剪影
        ctx.beginPath();
        ctx.moveTo(towerX * W - tw, gy);
        ctx.lineTo(towerX * W - tw * 0.35, gy - th);
        ctx.lineTo(towerX * W + tw * 0.35, gy - th);
        ctx.lineTo(towerX * W + tw, gy);
        ctx.closePath();
        ctx.fill();
        ctx.lineWidth = Math.max(1, W * 0.0012);
        ctx.strokeStyle = '#000000';
        ctx.beginPath();
        ctx.moveTo(towerX * W + tw * 0.85, gy - th * 0.22); ctx.lineTo(towerX * W - tw * 0.85, gy - th * 0.78);
        ctx.moveTo(towerX * W - tw * 0.85, gy - th * 0.22); ctx.lineTo(towerX * W + tw * 0.85, gy - th * 0.78);
        ctx.stroke();

        var lampA = (0.55 + 0.45 * Math.sin(t * 6.2832 / 3.2)) * eggFade;
        var lampR = Math.max(2.5, W * 0.004);
        // 光晕整体挪到塔顶上方：塔身要保持干净的黑色剪影，不能被灯光糊住上半截
        var gl = lampR * 3.2;
        ctx.globalAlpha = Math.min(1, lampA * 0.40);
        ctx.drawImage(glowTex([255, 176, 96]),
                      towerX * W - gl, gy - th - lampR * 1.6 - gl, gl * 2, gl * 2);
        ctx.globalAlpha = Math.min(1, lampA);
        ctx.fillStyle = 'rgba(255,196,120,1)';
        ctx.beginPath(); ctx.arc(towerX * W, gy - th, lampR, 0, 6.2832); ctx.fill();
        ctx.globalAlpha = 1;
    }

    /* 彩蛋态的目标星点数：在常规粒子数的基础上按密度倍数放大（视口越大星越多） */
    function eggTargetCount() {
        var base = isTouch ? Math.max(65, Math.min(100, Math.round(W * H / 9500)))
                           : Math.max(125, Math.min(185, Math.round(W * H / 6800)));
        return Math.round(base * EGG_DENSITY);
    }

    /* 造一颗碎星：alpha 从 0 起（逐颗淡入）、速度极慢、呼吸更慢更含蓄，颜色沿用原调色板 */
    function makeEggStar(pal) {
        var kind = Math.random();
        var r = (kind < 0.72) ? (0.32 + Math.random() * 0.55)
                             : (kind < 0.96 ? (1.05 + Math.random() * 1.35)
                                            : (1.95 + Math.random() * 0.6));
        var p = createParticle(undefined, undefined, 0, 1, r);
        p.isEggStar = true;
        p.tiny = r < 0.95;

        p.ti = (Math.random() * pal.length) | 0;
        p.c = pal[p.ti];
        p.gtex = glowTex(rgbKeyOf(p.c).split(','));
        p.tw = p.tiny ? (9 + Math.random() * 9) : (3.6 + Math.random() * 5.4);
        p.tph = Math.random() * 6.2832;
        p.vx = (Math.random() - 0.5) * 0.06;
        p.vy = (Math.random() - 0.5) * 0.06;
        return p;
    }

    /* 进入彩蛋：只登记基线，**不动任何现有粒子**（原有亮点保持原样），碎星交给每帧分批生成 */
    function enterEgg(now) {
        eggBaseline = ps.length;
        eggStarsPending = Math.max(0, eggTargetCount() - ps.length);
        eggStarsSpawned = 0;
        lastStarSeenAt = 0;
        buildScene();                                       // 布置星云雾 / 银河带 / 山脊 / 信号塔
        huePick = -1; hueFade = 0; hueFrom = null; hueMix = 1; hueShow = -1; hueUntil = 0; hueSpread = 1;   // 变色状态归零
        meteors.length = 0;
        nextMeteorAt = now + 3000 + Math.random() * 5000;
    }

    /* 退出彩蛋：让碎星逐颗淡出（此时先不删，避免瞬间消失） */
    function exitEgg() {
        eggStarsPending = 0;
        // 各碎星错开淡出：**按序号均匀铺开**（再叠一点随机），像星星一颗颗灭掉。
        // 若让几百颗同步变暗，它们会在同一瞬间一起越过「退出连线」的阈值，线段数就会整块掉下去 —— 那就是顿挫。
        var list = [];
        for (var i = 0; i < ps.length; i++) { if (ps[i].isEggStar) { list.push(ps[i]); } }
        for (var k = 0; k < list.length; k++) {
            list[k].targetAlpha = 0;
            list[k].fadeLeft = (k / Math.max(1, list.length)) * EGG_STAR_STAGGER * (0.7 + Math.random() * 0.6);
        }
    }

    /* 背景退净后的收尾：把碎星从数组里摘掉，粒子数回到基线 */
    function pruneEggStars() {
        var kept = [];
        for (var i = 0; i < ps.length; i++) {
            if (!ps[i].isEggStar) { kept.push(ps[i]); }
        }
        ps.length = 0;
        for (var k = 0; k < kept.length; k++) { ps.push(kept[k]); }
        eggBaseline = 0; eggStarsPending = 0; eggStarsSpawned = 0;
    }

    function spawnMeteor(now) {
        var fromLeft = Math.random() < 0.5;
        var ang = (18 + Math.random() * 24) * Math.PI / 180;
        var spd = 420 + Math.random() * 460;
        meteors.push({
            x: fromLeft ? -90 - Math.random() * 140 : W + 90 + Math.random() * 140,
            y: Math.random() * H * 0.55,
            vx: (fromLeft ? 1 : -1) * Math.cos(ang) * spd,
            vy: Math.sin(ang) * spd,
            len: 90 + Math.random() * 150,
            life: 0, max: 1.0 + Math.random() * 0.7,
            w: 1.0 + Math.random() * 1.0
        });
    }

    function eggFrame(now) {
        var dt = lastEggNow ? Math.min(0.05, (now - lastEggNow) / 1000) : EGG_FRAMES / 1000;
        lastEggNow = now;

        // 变色只保留 HUE_KEEP_MS，到点自动还原回夜空
        if (huePick >= 0 && hueUntil && now > hueUntil) {
            repaintSlot(huePick, true);
            huePick = -1; hueUntil = 0; hueFromTex = null;
        }
        // 退出：颜色**收回到那颗星**（渗开的反过程，像退潮）—— 不再整屏淡出
        if (huePick < 0 && hueShow >= 0) {
            hueSpread = Math.max(0, hueSpread - dt / HUE_FADE_OUT);
            if (hueSpread <= 0.002) { hueShow = -1; hueFade = 0; hueFromTex = null; hueSpread = 1; }
        }
        var wantHue = (huePick >= 0 || hueShow >= 0) ? 1 : 0;   // 退出期间 hueFade 保持 1，收缩交给 spread 表现
        if (hueFade < wantHue) { hueFade = Math.min(1, hueFade + dt / HUE_FADE); }
        else if (hueFade > wantHue) { hueFade = Math.max(0, hueFade - dt / HUE_FADE_OUT); }
        if (hueMix < 1) { hueMix = Math.min(1, hueMix + dt / HUE_SWAP); }
        if (huePick >= 0 && hueSpread < 1) { hueSpread = Math.min(1, hueSpread + dt / HUE_SPREAD); }   // 向外渗开
        if (hueFade <= 0.002 && hueShow >= 0) { hueShow = -1; hueFromTex = null; }   // 渐隐走完才真正卸掉色槽

        if (eggPhase === 'in') {
            eggFade = Math.min(1, eggFade + dt / EGG_FADE);
        } else if (eggPhase === 'out') {
            eggFade = Math.max(0, eggFade - dt / EGG_FADE);
            if (eggFade <= 0) {                       // 背景退净 → 通知外层（控件这时才开始淡入）
                eggMode = false; eggPhase = ''; lastEggNow = 0;
                pruneEggStars();
                for (var q = 0; q < ps.length; q++) { ps[q].alpha = 1; ps[q].targetAlpha = 1; }
                ctx.globalAlpha = 1;
                // 这里刻意不 clearRect：常规逻辑下一帧自己会清屏重绘，
                // 在此清空会留下「一帧空白」，看起来就是一下闪顿
                try { window.dispatchEvent(new CustomEvent('air-egg-bg-done')); } catch (e) {}
                return;
            }
        }

        var t = now / 1000, i, j;
        ctx.clearRect(0, 0, W, H);

        // ① 夜色：随 eggFade 平滑压暗，浅色底不会「啪」地变黑
        if (eggFade > 0.002) {
            ctx.fillStyle = 'rgba(11,16,27,' + (0.995 * eggFade).toFixed(3) + ')';
            ctx.fillRect(0, 0, W, H);
        }

        // ①b 远景：星云雾 + 银河带柔光（贴图随视口变化时重建一次）
        if (eggFade > 0.002 && (sceneW !== W || sceneH !== H)) {
            sceneW = W; sceneH = H;
            farCv = buildFarTex();
            hueMaskKey = W + 'x' + H; hueMaskCache = {}; hueToneCache = {}; auroraStrip = null;   // 场景贴图随视口重建
        }
        if (eggFade > 0.002) { drawFarScene(now, t); }

        /* ①c 变色层：整块背景染成那颗星的颜色，再用 destination-out 挖空出内容 */
        if (hueShow >= 0 && hueFade > 0.002) {
            var tint = HUE_TINTS[hueShow];
            var ha = Math.min(1, hueFade * eggFade);
            // 渗开半径：从圆心到最远的角
            var maxR = Math.sqrt(Math.pow(Math.max(hueCX, W - hueCX), 2) + Math.pow(Math.max(hueCY, H - hueCY), 2));
            hueR = maxR * hueSpread;
            // ① 换色时先把「旧色」整屏铺住（圆外要保持旧世界）；从星空进入时没有旧色，圆外自然露星空
            if (hueFromTex) {
                ctx.globalAlpha = ha;
                ctx.drawImage(hueFromTex, 0, 0, W, H);
            }
            // ② 新色：稳定态一次性画「色底 + 远山 + 焦点」的合并贴图；
            //    渗开中先用色底做扩散圆，再补上合并层
            if (hueSpread >= 1) {
                var htmS = hueToneMask(hueShow);
                ctx.globalAlpha = ha;
                ctx.drawImage(htmS || hueTex(hueShow), 0, 0, W, H);
            } else {
                var sw = Math.max(2, Math.round(W / 2)), sh = Math.max(2, Math.round(H / 2));
                if (!spreadCv) { spreadCv = document.createElement('canvas'); }
                if (spreadCv.width !== sw || spreadCv.height !== sh) { spreadCv.width = sw; spreadCv.height = sh; }
                var og = spreadCv.getContext('2d');
                og.setTransform(1, 0, 0, 1, 0, 0);
                og.globalCompositeOperation = 'source-over';
                og.globalAlpha = 1;
                og.clearRect(0, 0, sw, sh);
                og.drawImage(hueTex(hueShow), 0, 0, sw, sh);
                og.globalCompositeOperation = 'destination-in';           // 用径向渐变擦出柔边圆
                var fx2 = hueCX / 2, fy2 = hueCY / 2, fr2 = Math.max(1, hueR / 2);
                var feather = Math.max(10, fr2 * 0.24);
                var rg = og.createRadialGradient(fx2, fy2, Math.max(0, fr2 - feather), fx2, fy2, fr2);
                rg.addColorStop(0, 'rgba(0,0,0,1)');
                rg.addColorStop(1, 'rgba(0,0,0,0)');
                og.fillStyle = rg;
                og.fillRect(0, 0, sw, sh);
                og.globalCompositeOperation = 'source-over';
                ctx.globalAlpha = ha;
                ctx.drawImage(spreadCv, 0, 0, W, H);
                // 渗开途中先把明暗层补上（稳定后会换成合并贴图，那时就没有这一笔了）
                var htm2 = hueToneMask(hueShow);
                if (htm2) { ctx.drawImage(htm2, 0, 0, W, H); }
            }
            ctx.globalCompositeOperation = 'destination-out';
            ctx.globalAlpha = ha;
            ctx.fillStyle = '#000';
            var clipped = hueSpread < 1;                     // 渗开过程中，挖空也只在圆内进行
            if (clipped) {
                ctx.save();
                ctx.beginPath();
                ctx.arc(hueCX, hueCY, Math.max(1, hueR), 0, 6.2832);
                ctx.clip();
            }
            if (tint.kind === 'text' && tint.text) {
                var fs = Math.round(Math.min(W * 0.030, H * 0.050));
                // 可爱风：优先「幼圆」（圆头笔画、胖胖的），再退「华文琥珀」「华文彩云」
                ctx.font = fs + 'px "YouYuan", "幼圆", "STHupo", "华文琥珀", "Microsoft YaHei", sans-serif';
                ctx.textAlign = 'center';
                ctx.textBaseline = 'middle';
                ctx.fillText(tint.text, W / 2, H * 0.5);
            } else if (tint.kind === 'sprite' && hueGirl) {
                // 紧贴右边（略微裁掉一点，视觉上像「贴着画面边缘」）+ 上下居中
                var gh2 = H * 0.44;
                var gw2 = gh2 * (hueGirl.width / hueGirl.height);
                ctx.drawImage(hueGirl, W - gw2 * 0.80, H * 0.5 - gh2 / 2, gw2, gh2);
            }
            var hsm = hueSceneMask(hueShow);                 // 挖空：只留「要透出深空」的（满月 / 落日）
            if (hsm) { ctx.drawImage(hsm, 0, 0, W, H); }
            if (clipped) { ctx.restore(); }
            ctx.globalCompositeOperation = 'source-over';
            ctx.globalAlpha = Math.min(1, ha);
            drawHueSceneMove(hueShow, t);                    // 会动的黑剪影（飘落 / 飞行）
            drawHueSceneGlow(hueShow, t);                    // 更亮的（极光帷幕）
            ctx.globalAlpha = 1;
        }

        // ② 碎星分批浮现（每帧 8 颗，每颗自带 1.1s 淡入）——「慢慢浮现出细细小小的小星星」
        var pal = (document.documentElement.getAttribute('data-theme') === 'dark') ? COLORS_DARK : COLORS_LIGHT;
        if (eggStarsPending > 0) {
            var batch = Math.min(8, eggStarsPending);
            for (i = 0; i < batch; i++) { ps.push(makeEggStar(pal)); }
            eggStarsPending -= batch;
            eggStarsSpawned += batch;
        }

        // ③ 粒子自身透明度平滑（碎星逐颗淡入 / 淡出）
        for (i = 0; i < ps.length; i++) {
            var pa = ps[i];
            if (pa.fadeLeft > 0) { pa.fadeLeft -= dt; continue; }   // 还没轮到它淡出（错开用）
            if (pa.alpha < pa.targetAlpha) { pa.alpha = Math.min(pa.targetAlpha, pa.alpha + dt / EGG_STAR_FADE_IN); }
            else if (pa.alpha > pa.targetAlpha) { pa.alpha = Math.max(pa.targetAlpha, pa.alpha - dt / EGG_STAR_FADE_OUT); }
        }

        // ④ 位置：不读鼠标；速度平滑收敛（不是突变），碎星摆动更小
        var ease = 1 - eggFade;
        for (i = 0; i < ps.length; i++) {
            var p = ps[i];
            if (p.isEggStar && p.alpha <= 0.001) { continue; }   // 淡透的碎星不再算物理，省下这一坨开销
            var tv = p.isEggStar ? 0.5 : 1;
            p.vx = p.vx * 0.978 + Math.sin(t * 0.11 + p.ph) * 0.0022 * tv;
            p.vy = p.vy * 0.978 + Math.cos(t * 0.09 + p.ph * 1.3) * 0.0022 * tv;
            var cap = (p.isEggStar ? 0.08 : 0.14) * (1 - ease * 0.0);
            var spd = Math.sqrt(p.vx * p.vx + p.vy * p.vy);
            if (spd > cap) { p.vx *= cap / spd; p.vy *= cap / spd; }
            p.x += p.vx + Math.sin(t * 0.19 + p.ph) * 0.05 * tv;
            p.y += p.vy + Math.cos(t * 0.16 + p.ph * 1.7) * 0.05 * tv;
            if (p.x < -20) { p.x = W + 20; } else if (p.x > W + 20) { p.x = -20; }
            if (p.y < -20) { p.y = H + 20; } else if (p.y > H + 20) { p.y = -20; }
        }

        // ⑤ 邻域连线：透明度在「常规浓淡」与「星夜更淡」之间随 eggFade 混合，不会突然断掉
        var CELL = LINK_D, cols = Math.ceil(W / CELL) + 1, rows = Math.ceil(H / CELL) + 1;
        var totalCells = cols * rows;
        while (linkCells.length < totalCells) { linkCells.push([]); }
        for (i = 0; i < totalCells; i++) { linkCells[i].length = 0; }
        for (i = 0; i < ps.length; i++) {
            var g = ps[i];
            if (g.alpha <= 0.12) { continue; }          // 开始变暗的碎星就退出连线，线段数是「平滑减少」而不是「挂一堆再突然清空」
            var gcx = (g.x / CELL) | 0, gcy = (g.y / CELL) | 0;
            if (gcx >= 0 && gcx < cols && gcy >= 0 && gcy < rows) { linkCells[gcy * cols + gcx].push(i); }
        }
        eggLines[0][0].length = 0; eggLines[0][1].length = 0; eggLines[0][2].length = 0;
        eggLines[1][0].length = 0; eggLines[1][1].length = 0; eggLines[1][2].length = 0;
        /* 连线距离因子（这是"越退越密"的真凶所在）：
           进入时随碎星出现平滑收窄；**退出时保持窄，直到碎星彻底消失之后才放宽回常规** ——
           否则碎星还在连线、距离又同时放宽，线段数会一路上涨再突然归零，看着就是"越来越密 + 一个顿挫"。 */
        var starVis = 0;
        for (i = 0; i < ps.length; i++) { if (ps[i].isEggStar) { starVis += ps[i].alpha; } }
        starVis = eggStarsSpawned ? Math.min(1, starVis / eggStarsSpawned) : 0;
        if (starVis > 0.02) { lastStarSeenAt = now; }
        var linkK;
        if (eggPhase === 'out') {
            linkK = (starVis > 0.02 || !lastStarSeenAt)
                  ? 0.45
                  : 0.45 + 0.55 * Math.min(1, (now - lastStarSeenAt) / 700);
        } else {
            linkK = 1 - 0.55 * Math.min(1, starVis * 1.6);
        }
        var EGG_LINK2 = LINK2 * linkK;
        for (i = 0; i < ps.length; i++) {
            var a1 = ps[i];
            if (a1.alpha <= 0.12) { continue; }         // 同上：不参与连线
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
                        if (a2.alpha <= 0.12) { continue; }
                        var ex = a2.x - a1.x, ey = a2.y - a1.y;
                        var d2 = ex * ex + ey * ey;
                        if (d2 < EGG_LINK2) {
                            var minA = a1.alpha < a2.alpha ? a1.alpha : a2.alpha;
                            var ai = minA > 0.78 ? 2 : (minA > 0.45 ? 1 : 0);   // 透明度档（边界下移，淡出更快退场）
                            eggLines[d2 / EGG_LINK2 < 0.5 ? 0 : 1][ai].push(a1.x, a1.y, a2.x, a2.y);
                        }
                    }
                }
            }
        }
        isDark = document.documentElement.getAttribute('data-theme') === 'dark';
        var mixA = function (day, night) { return (day * (1 - eggFade) + night * eggFade); };
        var lineBase = mixA(0.17, 0.055);              // 连线的整体浓淡：常规 ↔ 星夜
        var LINE_W = [0.10, 0.45, 1.0];                // 透明度档权重（越淡的粒子，其连线越快淡出视野）
        var DIST_W = [1.15, 0.85];                     // 距离档权重（近的略亮）
        ctx.lineWidth = 0.72;
        for (var di = 0; di < 2; di++) {
            for (var ai2 = 0; ai2 < 3; ai2++) {
                var seg = eggLines[di][ai2];
                if (!seg.length) { continue; }
                var aa = Math.min(0.85, lineBase * LINE_W[ai2] * DIST_W[di]);
                ctx.strokeStyle = isDark ? 'rgba(147,197,253,' + aa.toFixed(3) + ')'
                                         : 'rgba(104,134,196,' + aa.toFixed(3) + ')';
                ctx.beginPath();
                for (j = 0; j < seg.length; j += 4) {
                    ctx.moveTo(seg[j], seg[j + 1]);
                    ctx.lineTo(seg[j + 2], seg[j + 3]);
                }
                ctx.stroke();
            }
        }

        // ⑥ 粒子绘制：把「常规外观」与「星夜呼吸」按 eggFade 插值 —— 颜色 / 半径 / 位置一律不改，
        //    只让亮度、尺寸、光晕、鼠标牵引这几项平滑过渡，所以进出一趟看不出接缝
        var mouseW = 1 - eggFade;
        for (i = 0; i < ps.length; i++) {
            var pm = ps[i];
            var ddx = mx - pm.x, ddy = my - pm.y, dd2 = ddx * ddx + ddy * ddy;
            var nn = (dd2 < R2 ? 1 - Math.sqrt(dd2) / R : 0) * mouseW;
            var breathe = 0.5 + 0.5 * Math.sin(t * (6.2832 / pm.tw || 0.5) + (pm.tph || pm.ph));
            var peak = pm.tiny ? 0.52 : (pm.r >= 2.6 ? 1.0 : 0.85);
            var aNight = (0.30 + 0.70 * breathe) * peak;
            var aDay = 0.5 + nn * 0.45;
            var a = (aDay * (1 - eggFade) + aNight * eggFade) * pm.alpha;
            if (hueShow >= 0 && pm.ti === hueShow) {
                // 被渗开波扫到（圆内）才融进背景；波缘 70px 内平滑过渡 —— 退潮时星星就一颗颗回来了
                var sdx = pm.x - hueCX, sdy = pm.y - hueCY;
                var sdd = Math.sqrt(sdx * sdx + sdy * sdy);
                var edge = 70;
                var inWave = 1 - Math.min(1, Math.max(0, (sdd - (hueR - edge)) / edge));
                a *= (1 - inWave);
            }
            var rDay = pm.r * (1 + nn * 0.35);
            var sizeK = pm.r > 2.2 ? 0.78 : 1.0;
            var rNight = pm.r * sizeK * (0.9 + 0.5 * breathe);
            if (rNight > 3.0) { rNight = 3.0; }
            var rad = rDay * (1 - eggFade) + rNight * eggFade;
            // 鼠标掠过 → 这颗星「被选中」：放大 + 提亮 + 光晕增强（只是视觉反馈，绝不改位置）
            var hdx = mx - pm.x, hdy = my - pm.y, hd2 = hdx * hdx + hdy * hdy;
            var hTgt = (eggMode && hd2 < 3600) ? (1 - Math.sqrt(hd2) / 60) : 0;
            pm.hv = (pm.hv || 0) + (hTgt - (pm.hv || 0)) * 0.18;
            var hov = pm.hv > 0.002 ? pm.hv : 0;
            if (hov > 0) {
                rad *= (1 + 0.95 * hov);
                a = Math.min(1, a * (1 + 0.7 * hov));
            }
            pm.a = a; pm.rad = rad;                     // 只读状态，供自动化验证读取

            if (pm.gtex && !pm.tiny && eggFade > 0.02) {   // 星夜光晕：随夜色渐显
                var G = rad * 2.6 * (1 + 0.55 * hov);
                ctx.globalAlpha = Math.min(1, a * 0.4 * eggFade * (1 + 0.9 * hov));
                ctx.drawImage(pm.gtex, pm.x - G, pm.y - G, G * 2, G * 2);
            }
            if (rDay > 3.0 && a > 0.1 && eggFade < 0.98) {  // 常规模式大点的柔光：随夜色渐隐
                ctx.globalAlpha = Math.min(1, a * 0.22 * (1 - eggFade));
                ctx.fillStyle = pm.c + '1)';
                ctx.beginPath(); ctx.arc(pm.x, pm.y, rDay * 1.7, 0, 6.2832); ctx.fill();
            }
            ctx.globalAlpha = Math.min(1, a);
            ctx.fillStyle = pm.c + '1)';
            ctx.beginPath(); ctx.arc(pm.x, pm.y, rad, 0, 6.2832); ctx.fill();
        }
        ctx.globalAlpha = 1;

        // ⑥b 地平线：暖光 + 山脊剪影 + 信号塔（压在最上层，自然遮住地平线以下的星点）
        if (eggFade > 0.002) { drawGround(now, t); }

        // ⑦ 流星：偶尔一颗，斜划而过
        if (now >= nextMeteorAt) { spawnMeteor(now); nextMeteorAt = now + 4500 + Math.random() * 7500; }
        for (var m = meteors.length - 1; m >= 0; m--) {
            var mt = meteors[m];
            mt.life += dt;
            if (mt.life >= mt.max) { meteors.splice(m, 1); continue; }
            mt.x += mt.vx * dt; mt.y += mt.vy * dt;
            var kk = mt.life / mt.max;
            var alpha = Math.min(1, kk / 0.18) * Math.min(1, (1 - kk) / 0.45) * eggFade;
            var ms = Math.sqrt(mt.vx * mt.vx + mt.vy * mt.vy) || 1;
            var tx = mt.x - mt.vx * (mt.len / ms), ty = mt.y - mt.vy * (mt.len / ms);
            var grd = ctx.createLinearGradient(mt.x, mt.y, tx, ty);
            grd.addColorStop(0, 'rgba(255,255,255,' + (0.85 * alpha).toFixed(3) + ')');
            grd.addColorStop(0.35, 'rgba(198,220,255,' + (0.28 * alpha).toFixed(3) + ')');
            grd.addColorStop(1, 'rgba(198,220,255,0)');
            ctx.strokeStyle = grd;
            ctx.lineWidth = mt.w;
            ctx.lineCap = 'round';
            ctx.beginPath(); ctx.moveTo(mt.x, mt.y); ctx.lineTo(tx, ty); ctx.stroke();
            ctx.globalAlpha = alpha * 0.9;
            ctx.drawImage(glowTex([255, 255, 255]), mt.x - 14, mt.y - 14, 28, 28);
            ctx.globalAlpha = 1;
        }
    }

    window.__airBgState = function () {
        return {
            egg: eggMode, phase: eggPhase, fade: Math.round(eggFade * 1000) / 1000,
            particles: ps.length, meteors: meteors.length,
            eggStars: ps.filter(function (q) { return q.isEggStar; }).length,
            nebulas: nebulas.length,
            huePick: huePick, hueFade: Math.round(hueFade * 100) / 100,
            hueSpread: Math.round(hueSpread * 100) / 100, hueR: Math.round(hueR),
            hueC: [Math.round(hueCX), Math.round(hueCY)],
            girlLoaded: !!hueGirl, girlSize: hueGirl ? [hueGirl.width, hueGirl.height] : null,
            girlFootY: Math.round(H * 0.5 + H * 0.22), girlCenterX: Math.round(W - 0.80 * (H * 0.44) * (hueGirl ? hueGirl.width / hueGirl.height : 1.13) / 2),
            fonts: (function () { try { return { youyuan: document.fonts.check('16px YouYuan'),
                yahei: document.fonts.check('16px "Microsoft YaHei"') }; } catch (e) { return null; } })(),
            /* 每个色槽的第一颗星位置（验证长按时用得上） */
            slotStars: (function () {
                var idx = [-1, -1, -1, -1, -1];
                for (var i = 0; i < ps.length; i++) {
                    var tt = ps[i].ti;
                    if (tt >= 0 && tt < 5 && idx[tt] < 0) { idx[tt] = i; }
                }
                return idx.map(function (k) {
                    return k < 0 ? null : { x: Math.round(ps[k].x), y: Math.round(ps[k].y) };
                });
            })(),
            band: band ? { ang: Math.round(band.ang * 1000) / 1000, cx: Math.round(band.cx * 100) / 100,
                           cy: Math.round(band.cy * 100) / 100, w: Math.round(band.w * 100) / 100 } : null,
            ridgePts: ridge.length, towerX: Math.round(towerX * 100) / 100,
            ridgeY: ridge.map(function (q) { return Math.round(q[1] * 1000) / 1000; }),
            /* 找一个 60px 内没有星、也不在月亮上的空白点（验证「长按空白退回」用） */
            blankPoint: (function () {
                for (var ty = 80; ty < H - 80; ty += 40) {
                    for (var tx = 300; tx < W - 80; tx += 40) {
                        var ok = true;
                        for (var i = 0; i < ps.length; i++) {
                            var ddx = ps[i].x - tx, ddy = ps[i].y - ty;
                            if (ddx * ddx + ddy * ddy < 3600) { ok = false; break; }
                        }
                        if (ok) { return { x: tx, y: ty }; }
                    }
                }
                return null;
            })(),
            trees: trees.length, smokes: smokes.length,
            treeList: trees.map(function (tr) {
                return { x: Math.round(tr.x * W), y: Math.round(ridgeYAt(tr.x) * H + 17),
                         top: Math.round(ridgeYAt(tr.x) * H + 17 - tr.h * H * 1.08),
                         w: Math.round(tr.w * W * 2) };
            }),
            house: house ? { x: Math.round(house.x * 100) / 100, w: house.w, h: house.h } : null,
            houseBaseY: house ? Math.round(ridgeYAt(house.x) * H) : null,
            houseDrawY: house ? Math.round(ridgeYAt(house.x) * H + 26) : null,
            lines: (eggLines[0][0].length + eggLines[0][1].length + eggLines[0][2].length +
                    eggLines[1][0].length + eggLines[1][1].length + eggLines[1][2].length) / 4,
            lineInk: (function () {              // 连线总着墨量（段数 × 该档透明度）→ 用来看淡出是否平滑
                var b = 0.17 * (1 - eggFade) + 0.055 * eggFade;
                var W = [0.30, 0.62, 1.0], D = [1.15, 0.85], sum = 0;
                for (var di = 0; di < 2; di++) {
                    for (var ai = 0; ai < 3; ai++) {
                        sum += (eggLines[di][ai].length / 4) * Math.min(0.85, b * W[ai] * D[di]);
                    }
                }
                return Math.round(sum * 100) / 100;
            })(),
            eggStarAlpha: (function () {           // 碎星的平均透明度（看淡入/淡出曲线）
                var c = 0, n = 0;
                for (var i = 0; i < ps.length && n < 60; i++) {
                    if (ps[i].isEggStar) { c += ps[i].alpha; n++; }
                }
                return n ? Math.round(c / n * 1000) / 1000 : 0;
            })(),
            eggStarsPending: eggStarsPending, phase: eggPhase,
            mouseNear: (function () {    // 鼠标 100px 内的粒子数：常规态会因吸引而聚集，彩蛋态应无此效应
                var c = 0;
                for (var i = 0; i < ps.length; i++) {
                    var dx = ps[i].x - mx, dy = ps[i].y - my;
                    if (dx * dx + dy * dy < 10000) { c++; }
                }
                return c;
            })(),
            mouseDist: (function () {    // 全部粒子到鼠标的平均距离（越小越说明被吸引）
                var s = 0, n = 0;
                for (var i = 0; i < ps.length; i++) {
                    var dx = ps[i].x - mx, dy = ps[i].y - my;
                    s += Math.sqrt(dx * dx + dy * dy); n++;
                }
                return mx < -9000 ? -1 : Math.round(s / Math.max(1, n));
            })(),
            palette: ps.map(function (q) { return q.c; }).filter(function (v, i, a) { return a.indexOf(v) === i; }),
            maxRad: (function () { var m = 0; for (var i = 0; i < ps.length; i++) { if ((ps[i].rad || 0) > m) { m = ps[i].rad; } } return Math.round(m * 100) / 100; })(),
            sample: ps.slice(0, 6).map(function (p) {
                return { x: Math.round(p.x * 10) / 10, y: Math.round(p.y * 10) / 10,
                         r: Math.round(p.r * 100) / 100, a: Math.round((p.a || 0) * 1000) / 1000,
                         rad: Math.round((p.rad || 0) * 100) / 100, hv: Math.round((p.hv || 0) * 100) / 100,
                         color: p.c, ti: p.ti };
            })
        };
    };

    requestAnimationFrame(frame);

    var running = true;
    document.addEventListener('visibilitychange', function () {
        if (document.hidden) {
            running = false;
        } else if (!running) {
            running = true;
            t0 = performance.now();
            lastFrame = 0;
            requestAnimationFrame(frame);
        }
    });
})();
