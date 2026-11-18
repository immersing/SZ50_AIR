import os, subprocess, pathlib, json, base64, urllib.request, time

adb = str(next(pathlib.Path('.').glob('*/SZ*/adb.exe')))
os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'
subprocess.run([adb, 'forward', 'tcp:18897', 'tcp:18080'])
out = subprocess.run([adb, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout
c = json.loads(out)
auth = 'Basic ' + base64.b64encode((c['username'] + ':' + c['password']).encode()).decode()

for i in range(4):
    time.sleep(2)
    req = urllib.request.Request('http://127.0.0.1:18897/air-api/traffic', headers={'Authorization': auth})
    traffic = json.loads(urllib.request.urlopen(req).read().decode())
    print(f"--- TICK {i+1} ---")
    for cl in traffic.get('clients', []):
        if cl.get('mac') == 'e0:c2:64:1f:00:bd':
            samples = cl.get('samples', [])
            last = samples[-1] if samples else {}
            print(f"192.168.0.2 (e0:c2:64:1f:00:bd): proxy_down_bytes={cl.get('proxy_down_bytes')}, direct_down_bytes={cl.get('direct_down_bytes')}")
            if last:
                print(f"  Rate: proxy_down_bps={last.get('proxy_down_bps')}, direct_down_bps={last.get('direct_down_bps')}, proxy_up_bps={last.get('proxy_up_bps')}, direct_up_bps={last.get('direct_up_bps')}")

subprocess.run([adb, 'forward', '--remove', 'tcp:18897'])
