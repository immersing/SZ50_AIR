import os, subprocess, pathlib, json, base64, urllib.request

adb = str(next(pathlib.Path('.').glob('*/SZ*/adb.exe')))
os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'
subprocess.run([adb, 'forward', 'tcp:18898', 'tcp:18080'])
c = json.loads(subprocess.run([adb, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)
auth = 'Basic ' + base64.b64encode((c['username'] + ':' + c['password']).encode()).decode()
req = urllib.request.Request('http://127.0.0.1:18898/air-api/traffic', headers={'Authorization': auth})
traffic = json.loads(urllib.request.urlopen(req).read().decode())
for cl in traffic.get('clients', []):
    print(f"{cl.get('note') or cl.get('mac')} ({cl.get('ip')}): iface={cl.get('iface')}, classID={cl.get('classID')}")
subprocess.run([adb, 'forward', '--remove', 'tcp:18898'])
