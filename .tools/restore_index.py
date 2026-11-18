# -*- coding: utf-8 -*-
"""恢复被清空的 ui/index.html：
   来源 = Downloads/SZ50-AIR-v2.13/index.html（9/21 打包版，12 个入口全齐）
   然后重新应用本次改动：粒子 canvas + air-bg.js 引用 + 资源版本号统一
   ⚠️ 教训：上一版脚本写成 io.open(p,'w').write(load(p)...) —— Python 先截断文件再求值参数，
      导致把文件清空。这里严格「先读、后写」，并留一份备份。
"""
import io, re, shutil, os

SRC = r'C:\Users\19835\Downloads\SZ50-AIR-v2.13\index.html'
DST = 'ui/index.html'
BACKUP_DIR = '.tools/backups'
os.makedirs(BACKUP_DIR, exist_ok=True)

# 先读（绝不在同一表达式里读写同一文件）
s = io.open(SRC, 'r', encoding='utf-8', newline='').read()
print('源文件: %s 字节' % len(s))

# 备份一份原始 v2.13（以后万一还要用）
shutil.copyfile(SRC, os.path.join(BACKUP_DIR, 'index.html.v2.13-origin'))
print('已备份到 %s/index.html.v2.13-origin' % BACKUP_DIR)

# 1) 统一资源版本号（击穿缓存）
s = re.sub(r'(air-[a-z-]+\.css)\?v=[0-9.]+', r'\1?v=2.25', s)
s = re.sub(r'(air-[a-z-]+\.js)\?v=[0-9.]+', r'\1?v=2.15', s)
print('资源版本号已统一')

# 2) 重新插入粒子 canvas（body 第一个元素）
before = s
s = s.replace('<body><svg class="symbol-library"', '<body><canvas id="air-bg"></canvas><svg class="symbol-library"', 1)
assert s != before, 'canvas 插入失败（body 结构不匹配）'
print('粒子 canvas 已插入')

# 3) 重新插入 air-bg.js 引用（在 air-ui.js 之前）
before = s
s = s.replace('<script src="/air-ui.js?v=2.15">', '<script src="/air-bg.js?v=5"></script><script src="/air-ui.js?v=2.15">', 1)
assert s != before, 'air-bg.js 引用插入失败'
print('air-bg.js 引用已插入')

# 校验
assert len(s) > 30000, '结果异常小'
assert '<canvas id="air-bg">' in s and 'air-bg.js?v=5' in s
for sec in ('dashboard', 'monitor', 'clashweb', 'usbmodeweb', 'devices', 'tfcweb',
            'proxyweb', 'chargeweb', 'atweb', 'terminalweb', 'atcommand', 'clashui'):
    assert 'data-section="%s"' % sec in s, '缺导航项 %s' % sec
print('12 个导航项校验通过')

# 后写
io.open(DST, 'w', encoding='utf-8', newline='').write(s)
print()
print('ui/index.html 已恢复: %d 字节' % len(s))
