import subprocess, os

os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'
adb_bin = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'

def sh(cmd):
    p = subprocess.run([adb_bin, 'shell', cmd], capture_output=True, text=True, errors='replace')
    return p.stdout

print('=== STRINGS IN TRAFFIC.CGI (channel/wifi) ===')
print(sh('strings /webui/cgi-bin/traffic.cgi | grep -i -E "(channel|tether|wifi|5g)"'))
