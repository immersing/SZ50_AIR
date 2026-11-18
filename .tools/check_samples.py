import os, subprocess, pathlib, json, base64, urllib.request

adb = str(next(pathlib.Path('.').glob('*/SZ*/adb.exe')))
os.environ['ANDROID_ADB_SERVER_PORT'] = '5038'
subprocess.run([adb, 'forward', 'tcp:18898', 'tcp:18080'])
c = json.loads(subprocess.run([adb, 'shell', 'cat /home/root/admin-auth/credentials.json'], capture_output=True, text=True).stdout)
auth = 'Basic ' + base64.b64encode((c['username'] + ':' + c['password']).encode()).decode()
req = urllib.request.Request('http://127.0.0.1:18898/air-api/traffic', headers={'Authorization': auth})
traffic = json.loads(urllib.request.urlopen(req).read().decode())
for cl in traffic.get('clients', []):
    if cl.get('mac') in ['12:c4:6a:d2:17:d6', '22:85:6b:95:c1:be']:
        name = cl.get('note') or cl.get('mac')
        print(f"=== {name} ({cl.get('ip')}) ===")
        print("Down:", cl.get('down_bytes'), "Up:", cl.get('up_bytes'), "DirectUp:", cl.get('direct_up_bytes'), "ProxyUp:", cl.get('proxy_up_bytes'))
        print("IPv6 Addresses:", cl.get('ipv6_addresses'))
        samples = cl.get('samples') or []
        max_up = max([s.get('up_bps', 0) for s in samples] or [0])
        max_down = max([s.get('down_bps', 0) for s in samples] or [0])
        print(f"Recent {len(samples)} samples: Max Down={max_down} bps, Max Up={max_up} bps")
        for s in samples[-5:]:
            print(" ", s)
subprocess.run([adb, 'forward', '--remove', 'tcp:18898'])
