
# 流量概览卡片（含两个每日趋势图）跨两列 → 卡片宽度 1120，内部两列图表各约 526
# 否则它在半宽 550 里再分两列，每个图表只有 243px（太窄看不清）
p = r'ui/air-page-liuliang.css'
raw = open(p,'rb').read(); crlf = b'\r\n' in raw
t = raw.decode('utf-8').replace('\r\n','\n')
add = ("\n/* 流量概览卡片（含两个每日趋势图）跨两列：图表改成左右并列后，\n"
       "   若卡片仍是半宽，每个图表只剩 ~243px 太窄；跨两列后各约 526px。 */\n"
       "#tfcweb-section .stats-box.stats-box-unified{grid-column:1/-1}\n")
assert 'stats-box-unified{grid-column' not in t
t = t.rstrip('\n') + '\n' + add
open(p,'wb').write((t.replace('\n','\r\n') if crlf else t).encode('utf-8'))
assert 'stats-box-unified{grid-column:1/-1}' in open(p,'rb').read().decode('utf-8')
print('ok  流量概览卡片改为跨两列')

p2 = r'ui/index.html'
t2 = open(p2, encoding='utf-8').read()
assert t2.count('air-page-liuliang.css?v=1.7') == 1
t2 = t2.replace('air-page-liuliang.css?v=1.7', 'air-page-liuliang.css?v=1.8', 1)
open(p2, 'w', encoding='utf-8').write(t2)
print('ok  index.html 版本号 1.7 → 1.8')
