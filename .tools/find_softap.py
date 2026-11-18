import subprocess, os

os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'
adb_bin = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'

p = subprocess.run([adb_bin, 'shell', 'ls -la /data/vendor/ /data/vendor/wifi/ 2>/dev/null; find /etc /data /vendor -name "*softap*" 2>/dev/null'], capture_output=True)
print(p.stdout.decode('utf-8', errors='replace'))
