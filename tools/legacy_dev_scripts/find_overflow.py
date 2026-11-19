import re
from pathlib import Path

content = Path('ui/templates/settings/sim.html').read_text(encoding='utf-8')

# Find where proxyHint and directHint are used after line 903
lines = content.split('\n')
for i, line in enumerate(lines, 1):
    if i >= 900 and ('proxyHint' in line or 'directHint' in line):
        print(f"Line {i}: {line.strip()}")
