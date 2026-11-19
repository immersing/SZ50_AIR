# -*- coding: utf-8 -*-
"""按新一轮反馈：① 侧边栏贯穿全高、顶栏从它右边缘开始 ② 再提高透明度 ③ 性能优化（粒子算法 + 模糊半径）"""
import io, re, sys

fails = []


def load(p):
    raw = io.open(p, 'r', encoding='utf-8', newline='').read()
    return raw, raw.replace('\r\n', '\n'), (raw.count('\n') - raw.count('\r\n'))


def save(p, s, lf_only):
    io.open(p, 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n') if lf_only == 0 else s)


# ==================== 1) 布局 + 透明度（air-ui.css） ====================
print('=== ui/air-ui.css ===')
raw, s, lf = load('ui/air-ui.css')

# 侧边栏：回到贯穿全高（到顶），顶栏从它右边缘开始
old_sb = '.sidebar{top:88px!important;height:calc(100vh - 88px)!important;padding-top:18px!important;z-index:50;'
if s.count(old_sb) == 1:
    s = s.replace(old_sb, '.sidebar{top:0!important;height:100vh!important;padding-top:31px!important;z-index:70;', 1)
    print('  ok  侧边栏 -> 贯穿全高（到顶）')
else:
    fails.append('侧边栏桌面锚点 %d' % s.count(old_sb))

old_tb = '.topbar{position:fixed!important;top:0;left:0;right:0;z-index:60;'
if s.count(old_tb) == 1:
    s = s.replace(old_tb, '.topbar{position:fixed!important;top:0;left:228px!important;right:0;z-index:60;', 1)
    print('  ok  顶栏 -> 从侧边栏右边缘开始')
else:
    fails.append('顶栏锚点 %d' % s.count(old_tb))

# 透明度再降一档
n1 = s.count('linear-gradient(170deg,rgba(255,255,255,.52),rgba(255,255,255,.32))')
s = s.replace('linear-gradient(170deg,rgba(255,255,255,.52),rgba(255,255,255,.32))',
              'linear-gradient(170deg,rgba(255,255,255,.4),rgba(255,255,255,.2))')
n2 = s.count('linear-gradient(180deg,rgba(255,255,255,.52),rgba(255,255,255,.34))')
s = s.replace('linear-gradient(180deg,rgba(255,255,255,.52),rgba(255,255,255,.34))',
              'linear-gradient(180deg,rgba(255,255,255,.42),rgba(255,255,255,.22))')
print('  ok  侧边栏/顶栏透明度再降一档（侧边栏 %d 处、顶栏 %d 处）' % (n1, n2))
if not (n1 or n2):
    fails.append('透明度锚点未命中')

# 模糊半径整体降一档（backdrop-filter 是最吃 GPU 的部分）
for a, b in (('blur(26px) saturate(190%)', 'blur(18px) saturate(180%)'),
             ('blur(22px) saturate(185%)', 'blur(16px) saturate(175%)'),
             ('blur(22px) saturate(180%)', 'blur(14px) saturate(175%)'),
             ('blur(20px) saturate(180%)', 'blur(14px) saturate(175%)')):
    s = s.replace(a, b)
print('  ok  毛玻璃模糊半径整体下调')

# 移动端断点同步（侧边栏回到全高）
s = re.sub(r'\.sidebar\{top:73px!important;height:calc\(100vh - 73px\)!important;padding-top:14px!important\}',
           '.sidebar{top:0!important;height:100vh!important;padding-top:20px!important}', s, count=1)
s = re.sub(r'(@media\(max-width:900px\)\{\.topbar\{padding:0 16px 0 16px!important;height:73px\}[^}]*\})',
           r'\1', s, count=1)
# 900px 以下侧边栏是抽屉，顶栏回到贴左
s = s.replace('@media(max-width:900px){.topbar{padding:0 16px 0 16px!important;height:73px}',
              '@media(max-width:900px){.topbar{left:0!important;padding:0 16px 0 16px!important;height:73px}')
# 1150px 断点：侧边栏变 206px，顶栏跟着
if '@media(max-width:1150px)' in s and 'left:206px' not in s:
    s = s.replace('@media(max-width:1150px)', '@media(max-width:1150px){.topbar{left:206px!important}}/*', 1)
    s = s.replace('/*\n', '\n', 1)
save('ui/air-ui.css', s, lf)
print('     air-ui.css: %d -> %d 字节' % (len(raw), len(s)))

# 版本号
raw, s2, lf = load('ui/index.html')
if 'air-ui.css?v=2.21' in s2:
    s2 = s2.replace('air-ui.css?v=2.21', 'air-ui.css?v=2.22')
    save('ui/index.html', s2, lf)
    print('  ok  index.html -> air-ui.css?v=2.22')
else:
    fails.append('index.html 版本锚点')
raw, s2, lf = load('ui/index.html')
if 'air-bg.js?v=2' in s2:
    s2 = s2.replace('air-bg.js?v=2"', 'air-bg.js?v=3"')
    save('ui/index.html', s2, lf)
    print('  ok  index.html -> air-bg.js?v=3')

# ==================== 2) 粒子算法优化（air-bg.js） ====================
print()
print('=== ui/air-bg.js ===')
raw, s, lf = load('ui/air-bg.js')

# 连线：O(N²) -> 空间网格（只测邻近 9 格，且用索引去重）
old_links = """        // 粒子之间的连线
        for (i = 0; i < ps.length; i++) {
            var a1 = ps[i];
            for (j = i + 1; j < ps.length; j++) {
                var q = ps[j];
                var ex = q.x - a1.x, ey = q.y - a1.y, e2 = ex * ex + ey * ey;
                if (e2 < LINK2) {
                    ctx.strokeStyle = 'rgba(104,134,196,' + ((1 - e2 / LINK2) * 0.40).toFixed(3) + ')';
                    ctx.lineWidth = 0.7;
                    ctx.beginPath(); ctx.moveTo(a1.x, a1.y); ctx.lineTo(q.x, q.y); ctx.stroke();
                }
            }
        }"""
new_links = """        // 粒子之间的连线：用空间网格只比较邻近格（原先是全对遍历 O(N²)，260 个粒子时每帧要算 3 万+ 次）
        var CELL = LINK_D, cols = Math.ceil(W / CELL) + 1, cells = linkCells;
        for (i = 0; i < cells.length; i++) { cells[i].length = 0; }
        for (i = 0; i < ps.length; i++) {
            var pp = ps[i];
            var cx = (pp.x / CELL) | 0, cy = (pp.y / CELL) | 0;
            if (cx < 0 || cy < 0) { continue; }
            var key = cy * cols + cx;
            if (!cells[key]) { cells[key] = []; }
            cells[key].push(i);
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
                        if (j <= i) { continue; }        // 每对只画一次
                        var q = ps[j];
                        var ex = q.x - a1.x, ey = q.y - a1.y, e2 = ex * ex + ey * ey;
                        if (e2 < LINK2) {
                            ctx.strokeStyle = 'rgba(104,134,196,' + ((1 - e2 / LINK2) * 0.40).toFixed(3) + ')';
                            ctx.lineWidth = 0.7;
                            ctx.beginPath(); ctx.moveTo(a1.x, a1.y); ctx.lineTo(q.x, q.y); ctx.stroke();
                        }
                    }
                }
            }
        }"""
if s.count(old_links) == 1:
    s = s.replace(old_links, new_links, 1)
    print('  ok  连线改为空间网格（O(N²) -> 邻近格）')
else:
    fails.append('连线锚点 %d' % s.count(old_links))

# 声明网格容器 + 帧率限制
old_decl = "    var LINK2 = 20000, R = 220, R2 = R * R;"
if s.count(old_decl) == 1:
    s = s.replace(old_decl,
                  "    var LINK2 = 20000, LINK_D = Math.sqrt(LINK2), R = 220, R2 = R * R;\n"
                  "    var linkCells = [];\n"
                  "    var FRAME_MS = 1000 / 30;   // 限到 30fps：粒子是慢速漂浮，30 帧看不出差别，但省一半 CPU\n"
                  "    var lastFrame = 0;", 1)
    print('  ok  加入网格容器与 30fps 限制')
else:
    fails.append('声明锚点 %d' % s.count(old_decl))

old_frame = """    function frame(now) {
        var t = (now - t0) / 1000, i, j;
        if (autoMode) {"""
if s.count(old_frame) == 1:
    s = s.replace(old_frame,
                  """    function frame(now) {
        requestAnimationFrame(frame);
        if (now - lastFrame < FRAME_MS) { return; }
        lastFrame = now;
        var t = (now - t0) / 1000, i, j;
        if (autoMode) {""", 1)
    print('  ok  frame() 帧率限制')
else:
    fails.append('frame 锚点 %d' % s.count(old_frame))

# 去掉函数尾部原有的 rAF（避免双重注册）
s = s.replace("""        requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);

    // 页面切到后台时停掉动画""", """    }
    requestAnimationFrame(frame);

    // 页面切到后台时停掉动画""", 1)
print('  ok  去掉重复的 rAF 注册')
save('ui/air-bg.js', s, lf)
print('     air-bg.js: %d -> %d 字节' % (len(raw), len(s)))

if fails:
    print()
    print('!! 有问题：')
    for f in fails:
        print('   -', f)
    sys.exit(1)
print()
print('第一轮改动完成（air-bg.css 布局/透明度 + air-bg.js 性能）')
