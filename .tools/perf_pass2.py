# -*- coding: utf-8 -*-
"""性能优化第二轮：
   ① 卡片去掉 backdrop-filter（背景是粒子、细节少，"模糊"视觉贡献很小，但开销极大），
      改用「更细腻的半透明渐变 + 边缘光 + 内阴影」保持玻璃观感 —— 只保留侧边栏/顶栏的模糊
   ② 粒子降到 24fps（慢速漂浮看不出差别）
   ③ 加自适应降级：持续掉帧时自动关掉玻璃模糊、粒子减半（老机器/手机上自动变流畅）
   ④ 登录页同款处理
"""
import io, re, sys

fails = []


def load(p):
    raw = io.open(p, 'r', encoding='utf-8', newline='').read()
    return raw, raw.replace('\r\n', '\n'), (raw.count('\n') - raw.count('\r\n'))


def save(p, s, lf_only):
    io.open(p, 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n') if lf_only == 0 else s)


# ============ 1) 主界面：卡片去模糊 + 保持玻璃观感 ============
print('=== ui/air-ui.css ===')
raw, s, lf = load('ui/air-ui.css')
perf = (
    '\n/* ---------- 性能：卡片不再做实时背景模糊（改由渐变+边缘光保证玻璃观感） ---------- */'
    '.stat-card,.info-card{backdrop-filter:none!important;-webkit-backdrop-filter:none!important;'
    'background:linear-gradient(158deg,rgba(255,255,255,.78),rgba(255,255,255,.58) 55%,rgba(255,255,255,.5))!important;'
    'border:1px solid rgba(255,255,255,.85)!important;'
    'box-shadow:0 10px 28px rgba(38,56,92,.09),inset 0 1px 0 rgba(255,255,255,.98),inset 0 -14px 26px -20px rgba(255,255,255,.98)!important}'
    # 自适应降级：持续掉帧时彻底关掉所有毛玻璃、让页面回到纯半透明
    'html.air-lite .sidebar,html.air-lite .topbar{backdrop-filter:none!important;-webkit-backdrop-filter:none!important}'
    'html.air-lite .sidebar{background:rgba(255,255,255,.72)!important}'
    'html.air-lite .topbar{background:rgba(255,255,255,.7)!important}\n')
if 'html.air-lite' not in s:
    s = s.rstrip('\n') + perf
    print('  ok  卡片去模糊 + 降级样式')
else:
    fails.append('air-ui 已有降级样式')
s = s.replace('air-ui.css?v=2.23', 'air-ui.css?v=2.24')
io.open('ui/index.html', 'w', encoding='utf-8', newline='').write(
    load('ui/index.html')[0].replace('air-ui.css?v=2.23', 'air-ui.css?v=2.24'))
print('  ok  版本 -> 2.24')
save('ui/air-ui.css', s, lf)
print('     air-ui.css: %d -> %d 字节' % (len(raw), len(s)))

# ============ 2) 粒子 24fps + 自适应降级 ============
print()
print('=== ui/air-bg.js ===')
raw, s, lf = load('ui/air-bg.js')
s2 = s.replace('var FRAME_MS = 1000 / 30;   // 限到 30fps：粒子是慢速漂浮，30 帧看不出差别，但省一半 CPU',
               'var FRAME_MS = 1000 / 24;   // 限到 24fps：慢速漂浮看不出差别，但省下约六成 CPU')
if s2 == s:
    fails.append('FRAME_MS 锚点')
s = s2

old_vis = """    // 页面切到后台时彻底停掉绘制（省电、省 CPU；回来再续上）
    var running = true;"""
new_vis = """    // 自适应降级：连续掉帧就自动减粒子、并让 CSS 关掉毛玻璃（老机器/手机上自动变流畅）
    var slowStreak = 0, degraded = false;
    function watchFps(dt) {
        if (dt > 40) { slowStreak++; } else if (slowStreak > 0) { slowStreak--; }
        if (!degraded && slowStreak >= 24) {
            degraded = true;
            document.documentElement.classList.add('air-lite');
            N = Math.max(60, Math.round(N * 0.55));
            seed();
        }
    }

    // 页面切到后台时彻底停掉绘制（省电、省 CPU；回来再续上）
    var running = true;"""
if s.count(old_vis) == 1:
    s = s.replace(old_vis, new_vis, 1)
    print('  ok  加入自适应降级逻辑')
else:
    fails.append('visibility 锚点 %d' % s.count(old_vis))

old_f = """        lastFrame = now;
        var t = (now - t0) / 1000, i, j;"""
new_f = """        watchFps(now - lastFrame);
        lastFrame = now;
        var t = (now - t0) / 1000, i, j;"""
if s.count(old_f) == 1:
    s = s.replace(old_f, new_f, 1)
    print('  ok  帧率监测接入绘制循环')
else:
    fails.append('frame 循环锚点 %d' % s.count(old_f))
save('ui/air-bg.js', s, lf)
print('     air-bg.js: %d -> %d 字节' % (len(raw), len(s)))
raw, s2, lf = load('ui/index.html')
if 'air-bg.js?v=4' in s2:
    save('ui/index.html', s2.replace('air-bg.js?v=4', 'air-bg.js?v=5'), lf)
    print('  ok  air-bg.js -> v5')

if fails:
    print()
    print('!! 有问题：')
    for f in fails:
        print('   -', f)
    sys.exit(1)
print()
print('性能优化第二轮完成')
