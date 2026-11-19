import subprocess, os

os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'
adb_bin = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'

def sh(cmd):
    p = subprocess.run([adb_bin, 'shell', cmd], capture_output=True, text=True, errors='replace')
    return p.stdout

print('=== GREP CONNMAN STRINGS ===')
print(sh('strings /usr/sbin/connmand | grep -i -E "(tethering|channel|5gchannel|freq)" | head -n 40'))

print('=== WPA_CLI LIST_NETWORKS / GET_NETWORK ===')
print(sh('wpa_cli list_networks'))
print(sh('wpa_cli get_network 0 ssid'))
print(sh('wpa_cli get_network 0 frequency'))
print(sh('wpa_cli get_network 0 mode'))
