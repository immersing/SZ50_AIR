import subprocess, os

os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'
adb_bin = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'

def sh(cmd):
    p = subprocess.run([adb_bin, 'shell', cmd], capture_output=True, text=True, errors='replace')
    return p.stdout + p.stderr

print('=== PS WIFI PROCESSES ===')
print(sh('ps | grep -E "(wpa|hostapd|connman)"'))

print('=== WPA STATUS ===')
print(sh('wpa_cli status'))

print('=== CONNMAN SETTINGS ===')
print(sh('cat /var/lib/connman/settings'))

print('=== CONNMAN TECHNOLOGIES ===')
print(sh('dbus-send --system --print-reply --dest=net.connman / net.connman.Manager.GetTechnologies'))
