import sys

with open(r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\ui\air-proxy.js', 'r', encoding='utf-8') as f:
    text = f.read()

idx = text.find('isFolded')
if idx != -1:
    sys.stdout.buffer.write(text[idx+1300:idx+3000].encode('utf-8'))
