import os, subprocess, pathlib, json, base64, urllib.request, time

adb = str(next(pathlib.Path('.').glob('*/SZ*/adb.exe')))
os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'
subprocess.run([adb, 'forward', 'tcp:18896', 'tcp:18080'])
out = subprocess.run([adb, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout
c = json.loads(out)
auth = 'Basic ' + base64.b64encode((c['username'] + ':' + c['password']).encode()).decode()

req = urllib.request.Request('http://127.0.0.1:18896/air-api/traffic', headers={'Authorization': auth})
traffic = json.loads(urllib.request.urlopen(req).read().decode())
for cl in traffic.get('clients', []):
    samples = cl.get('samples', [])
    last = samples[-1] if samples else {}
    print(f"MAC: {cl.get('mac')}, IP: {cl.get('ip')}, proxy_enabled: {cl.get('proxy_enabled')}, proxy_down_bytes: {cl.get('proxy_down_bytes')}, direct_down_bytes: {cl.get('direct_down_bytes')}")
    if last:
        print(f"  Latest rate: total_down={last.get('down_bps')}, proxy_down={last.get('proxy_down_bps')}, direct_down={last.get('direct_down_bps')}, proxy_up={last.get('proxy_up_bps')}, direct_up={last.get('direct_up_bps')}")

subprocess.run([adb, 'forward', '--remove', 'tcp:18896'])
