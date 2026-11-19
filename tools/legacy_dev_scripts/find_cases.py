# -*- coding: utf-8 -*-
with open(r"C:\Users\19835\Desktop\SZ50_AIR_远程工具\admin-auth\proxy.go", "r", encoding="utf-8") as f:
    lines = f.readlines()

for i, line in enumerate(lines):
    if line.strip().startswith('case "'):
        print(f"{i+1}: {line.strip()}")
