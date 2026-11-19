import os, subprocess, pathlib, time
adb = str(next(pathlib.Path('.').glob('*/SZ*/adb.exe')))
os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'

subprocess.run([adb, 'shell', 'iptables -t filter -F AIR_CLIENT_PROXY_STATS'])
subprocess.run([adb, 'shell', 'iptables -t filter -A AIR_CLIENT_PROXY_STATS -p tcp --dport 12345 -j LOG --log-prefix "P_UP: "'])
subprocess.run([adb, 'shell', 'iptables -t filter -A AIR_CLIENT_PROXY_STATS -p tcp --sport 12345 -j LOG --log-prefix "P_DN: "'])
print("Waiting for packets...")
time.sleep(4)
out = subprocess.run([adb, 'shell', 'dmesg | grep P_ | tail -n 20'], capture_output=True, text=True).stdout
print("Logs:\n", out)
subprocess.run([adb, 'shell', 'iptables -t filter -F AIR_CLIENT_PROXY_STATS'])
