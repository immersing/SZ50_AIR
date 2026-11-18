import re

with open('ui/index.html', 'r', encoding='utf-8') as f:
    text = f.read()

matches = re.findall(r'<(?:button|input|select|div|span|p)[^>]*id="([^"]+)"', text)
print('Matched IDs:')
for m in matches:
    if any(k in m.lower() for k in ['reboot', 'power', 'logout', 'clean', 'sfp', 'pwd', 'channel', 'wifi']):
        print(' -', m)
