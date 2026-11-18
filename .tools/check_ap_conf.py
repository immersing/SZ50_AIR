import subprocess, os

os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'
adb_bin = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'

def sh(cmd):
    p = subprocess.run([adb_bin, 'shell', cmd], capture_output=True, text=True, errors='replace')
    return p.stdout

print('=== WPA_SUPPLICANT CONF / RUNTIME ===')
print(sh('ls -la /etc/wpa_supplicant* /var/run/wpa_supplicant* /tmp/wpa* 2>/dev/null'))
print(sh('ps -ef | grep wpa'))

print('=== CONNMAN LOGS / DMESG ===')
print(sh('dmesg | tail -n 30'))
