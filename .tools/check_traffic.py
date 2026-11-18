import os, subprocess, pathlib, json, base64, urllib.request

adb = str(next(pathlib.Path('.').glob('*/SZ*/adb.exe')))
os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'
subprocess.run([adb, 'forward', 'tcp:18898', 'tcp:18080'])
c = json.loads(subprocess.run([adb, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)
auth = 'Basic ' + base64.b64encode((c['username'] + ':' + c['password']).encode()).decode()
req = urllib.request.Request('http://127.0.0.1:18898/air-api/traffic', headers={'Authorization': auth})
traffic = json.loads(urllib.request.urlopen(req).read().decode())
for cl in traffic.get('clients', []):
    name = cl.get('note') or cl.get('mac')
    print(f"{name} ({cl.get('ip')}): down={cl.get('down_bytes')}, up={cl.get('up_bytes')}, direct_up={cl.get('direct_up_bytes')}, proxy_up={cl.get('proxy_up_bytes')}")
    samples = cl.get('samples') or []
    if samples:
        print(f"  Last sample: {samples[-1]}")
subprocess.run([adb, 'forward', '--remove', 'tcp:18898'])
