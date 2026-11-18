import subprocess, os

os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'
adb_bin = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'

def sh(cmd):
    p = subprocess.run([adb_bin, 'shell', cmd], capture_output=True, text=True, errors='replace')
    return p.stdout + p.stderr

print('=== PS ===')
print(sh('ps'))

print('=== LIGHTTPD / WEB SERVER ===')
print(sh('ls -la /etc/lighttpd* /etc/nginx* /etc/uhttpd* 2>/dev/null'))
print(sh('cat /etc/lighttpd.conf 2>/dev/null'))

print('=== CGI DIR ===')
print(sh('ls -la /www/ /var/www/ /webui/ 2>/dev/null'))
