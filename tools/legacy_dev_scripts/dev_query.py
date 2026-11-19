import subprocess, os, sys

os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'
adb_bin = r'C:\Users\19835\Desktop\SZ50_AIR_远程工具\原始工具\SZ50_AIR一键破解\adb.exe'

cmd = ' '.join(sys.argv[1:]) if len(sys.argv) > 1 else 'ps'
p = subprocess.run([adb_bin, 'shell', cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
sys.stdout.buffer.write(b'--- STDOUT ---\n')
sys.stdout.buffer.write(p.stdout)
if p.stderr:
    sys.stdout.buffer.write(b'\n--- STDERR ---\n')
    sys.stdout.buffer.write(p.stderr)
