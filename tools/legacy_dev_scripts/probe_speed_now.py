# -*- coding: utf-8 -*-
"""跑一次现有测速拿基准（含原始字段值），用来量化单位换算问题"""
import subprocess, json, urllib.request, time

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18970
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
pwd_mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
pwd_mgr.add_password(None, 'http://127.0.0.1:%d' % PORT, creds['username'], creds['password'])
opener = urllib.request.build_opener(urllib.request.HTTPBasicAuthHandler(pwd_mgr))
BASE = 'http://127.0.0.1:%d' % PORT

def call(method, path, body=None, timeout=90):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if data:
        req.add_header('Content-Type', 'application/json')
    try:
        with opener.open(req, timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8', 'replace'))
    except Exception as e:
        return {'_err': str(e)[:200]}

print('设备网络自检:')
for cmd in ['ip -o addr show sipa_eth0 | grep -o "inet [0-9.]*" || echo "无 IP"',
            'ping -c 2 -W 3 223.5.5.5 | tail -n 2']:
    r = subprocess.run([ADB, 'shell', cmd], capture_output=True, text=True)
    print('  ', r.stdout.strip().replace('\n', ' | ')[:150])

print()
print('启动测速（会消耗约 100MB 流量）...')
r = call('POST', '/air-api/speedtest', {'confirm': True})
print('  POST ->', json.dumps(r, ensure_ascii=False)[:200])
for i in range(40):
    time.sleep(4)
    s = call('GET', '/air-api/speedtest')
    st = s.get('state')
    print('  [%02ds] state=%-9s phase=%-8s bytes=%-10s down=%s up=%s lat=%s node=%s' % (
        i * 4, st, s.get('phase'), s.get('bytes'), s.get('download_mbps'),
        s.get('upload_mbps'), s.get('latency_ms'), s.get('node')))
    if st in ('done', 'failed', 'cancelled', 'idle'):
        print()
        print('最终原始返回:')
        print(json.dumps(s, ensure_ascii=False, indent=1))
        break
