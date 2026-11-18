import subprocess, os

os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'
adb_bin = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'

# Pull connmand to local
subprocess.run([adb_bin, 'pull', '/usr/sbin/connmand', '.tools/connmand'], check=True)
print('connmand pulled successfully!')
