import os, subprocess, pathlib, json, base64, urllib.request

adb = str(next(pathlib.Path('.').glob('*/SZ*/adb.exe')))
os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'

def run(cmd):
    return subprocess.run([adb, 'shell', cmd], capture_output=True, text=True).stdout

print('=== PS XRAY ===')
print(run('ps -ef | grep -E "xray|proxy"'))

print('=== IPTABLES NAT ===')
print(run('iptables -t nat -L -nv --line-numbers'))

print('=== IPTABLES FILTER ===')
print(run('iptables -t filter -L -nv --line-numbers'))

subprocess.run([adb, 'forward', 'tcp:18897', 'tcp:18080'])
try:
    out = run('cat /home/root/admin-auth/credentials.json')
    c = json.loads(out)
    auth = 'Basic ' + base64.b64encode((c['username'] + ':' + c['password']).encode()).decode()
    req = urllib.request.Request('http://127.0.0.1:18897/air-api/proxy', headers={'Authorization': auth})
    res = urllib.request.urlopen(req)
    print('=== PROXY CONFIG ===')
    print(res.read().decode())
finally:
    subprocess.run([adb, 'forward', '--remove', 'tcp:18897'])
