# -*- coding: utf-8 -*-
"""修复空间网格的稀疏数组 bug（undefined.length 抛错导致粒子不绘制）+ 登录页同步网格优化"""
import io, sys

fails = []


def load(p):
    raw = io.open(p, 'r', encoding='utf-8', newline='').read()
    return raw, raw.replace('\r\n', '\n'), (raw.count('\n') - raw.count('\r\n'))


def save(p, s, lf_only):
    io.open(p, 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n') if lf_only == 0 else s)


# ---------- 1) air-bg.js：清空网格加判断 ----------
print('=== ui/air-bg.js ===')
raw, s, lf = load('ui/air-bg.js')
old = "        for (i = 0; i < cells.length; i++) { cells[i].length = 0; }"
new = "        for (i = 0; i < cells.length; i++) { if (cells[i]) { cells[i].length = 0; } }"
if s.count(old) == 1:
    s = s.replace(old, new, 1)
    print('  ok  稀疏数组清空加判断（修复抛错）')
else:
    fails.append('网格清空锚点 %d' % s.count(old))
save('ui/air-bg.js', s, lf)
raw, s2, lf = load('ui/index.html')
if 'air-bg.js?v=6' in s2:
    save('ui/index.html', s2.replace('air-bg.js?v=6', 'air-bg.js?v=7'), lf)
    print('  ok  air-bg.js -> v7')

# ---------- 2) 登录页粒子同步网格优化 ----------
print()
print('=== admin-auth/login_page.go ===')
raw, s, lf = load('admin-auth/login_page.go')

old_decl = "            var LINK2 = 20000, R = 220, R2 = R * R;"
new_decl = ("            var LINK2 = 20000, LINK_D = Math.sqrt(LINK2), R = 220, R2 = R * R;\n"
            "            var linkCells = [];")
if s.count(old_decl) == 1:
    s = s.replace(old_decl, new_decl, 1)
    print('  ok  加入网格容器')
else:
    fails.append('登录页声明锚点 %d' % s.count(old_decl))

old_links = """                // 粒子之间的连线
                for (i = 0; i < ps.length; i++) {
                    var a1 = ps[i];
                    for (j = i + 1; j < ps.length; j++) {
                        var q = ps[j];
                        var ex = q.x - a1.x, ey = q.y - a1.y, e2 = ex * ex + ey * ey;
                        if (e2 < LINK2) {
                            ctx.strokeStyle = 'rgba(104,134,196,' + ((1 - e2 / LINK2) * 0.42).toFixed(3) + ')';
                            ctx.lineWidth = 0.7;
                            ctx.beginPath(); ctx.moveTo(a1.x, a1.y); ctx.lineTo(q.x, q.y); ctx.stroke();
                        }
                    }
                }"""
new_links = """                // 粒子之间的连线：空间网格只测邻近格（避免全对遍历）
                var CELL = LINK_D, cols = Math.ceil(W / CELL) + 1, cells = linkCells;
                for (i = 0; i < cells.length; i++) { if (cells[i]) { cells[i].length = 0; } }
                for (i = 0; i < ps.length; i++) {
                    var pg1 = ps[i];
                    var cx1 = (pg1.x / CELL) | 0, cy1 = (pg1.y / CELL) | 0;
                    if (cx1 < 0 || cy1 < 0) { continue; }
                    var key1 = cy1 * cols + cx1;
                    if (!cells[key1]) { cells[key1] = []; }
                    cells[key1].push(i);
                }
                for (i = 0; i < ps.length; i++) {
                    var a1 = ps[i];
                    var gx = (a1.x / CELL) | 0, gy = (a1.y / CELL) | 0;
                    for (var oy = -1; oy <= 1; oy++) {
                        for (var ox = -1; ox <= 1; ox++) {
                            var bucket = cells[(gy + oy) * cols + (gx + ox)];
                            if (!bucket) { continue; }
                            for (var bi = 0; bi < bucket.length; bi++) {
                                var j = bucket[bi];
                                if (j <= i) { continue; }
                                var q = ps[j];
                                var ex = q.x - a1.x, ey = q.y - a1.y, e2 = ex * ex + ey * ey;
                                if (e2 < LINK2) {
                                    ctx.strokeStyle = 'rgba(104,134,196,' + ((1 - e2 / LINK2) * 0.42).toFixed(3) + ')';
                                    ctx.lineWidth = 0.7;
                                    ctx.beginPath(); ctx.moveTo(a1.x, a1.y); ctx.lineTo(q.x, q.y); ctx.stroke();
                                }
                            }
                        }
                    }
                }"""
if s.count(old_links) == 1:
    s = s.replace(old_links, new_links, 1)
    print('  ok  登录页连线改为空间网格')
else:
    fails.append('登录页连线锚点 %d' % s.count(old_links))

# 登录页也限帧（原来没有）
old_frame = """            function frame(now) {
                var t = (now - t0) / 1000, i, j;"""
new_frame = """            var FRAME_MS = 1000 / 24, lastFrame = 0;
            function frame(now) {
                requestAnimationFrame(frame);
                if (now - lastFrame < FRAME_MS) { return; }
                lastFrame = now;
                var t = (now - t0) / 1000, i, j;"""
if s.count(old_frame) == 1:
    s = s.replace(old_frame, new_frame, 1)
    print('  ok  登录页限帧 24fps')
else:
    fails.append('登录页 frame 锚点 %d' % s.count(old_frame))
s = s.replace("""                requestAnimationFrame(frame);
            }
            requestAnimationFrame(frame);""", """            }
            requestAnimationFrame(frame);""", 1)

if fails:
    print()
    print('!! 有问题：')
    for f in fails:
        print('   -', f)
    sys.exit(1)
save('admin-auth/login_page.go', s, lf)
print('     login_page.go: %d -> %d 字节' % (len(raw), len(s)))
print()
print('修复完成')
