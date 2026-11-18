import subprocess, os

os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'
adb_bin = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'

def sh(cmd):
    return subprocess.run([adb_bin, 'shell', cmd], capture_output=True, text=True).stdout

print('=== Country code & regulatory ===')
print(sh('cat /sys/class/net/wlan0/phy80211/country 2>/dev/null || iw reg get 2>/dev/null'))

print('=== Check wpa_cli get_capability channels ===')
print(sh('wpa_cli get_capability channels'))
print(sh('wpa_cli get_capability freq'))
