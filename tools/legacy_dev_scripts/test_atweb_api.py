# -*- coding: utf-8 -*-
"""验证：经网关（18080/18081 同源）能否访问原厂 8080 的全部接口"""
import subprocess, json, urllib.request

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18942
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
U, P = creds['username'], creds['password']
pwd_mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
pwd_mgr.add_password(None, 'http://127.0.0.1:%d' % PORT, U, P)
opener = urllib.request.build_opener(urllib.request.HTTPBasicAuthHandler(pwd_mgr))

BASE = 'http://127.0.0.1:%d' % PORT

def call(method, path, body=None):
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data:
        req.add_header('Content-Type', 'application/json')
    try:
        with opener.open(req, timeout=30) as r:
            raw = r.read().decode('utf-8', 'replace')
            return r.status, raw[:300]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')[:200]
    except Exception as e:
        return 'ERR', str(e)[:200]

tests = [
    ('GET',  '/api/get/network', None),
    ('GET',  '/api/get/band/info', None),
    ('GET',  '/api/get/sysinfo', None),
    ('GET',  '/api/get/reg', None),
    ('POST', '/api/exec/atcmd', {'Method': 'execat', 'Cmd': 'ATI'}),
    ('GET',  '/air-api/speedtest', None),
]
for m, p, b in tests:
    st, body = call(m, p, b)
    print('%-4s %-24s -> %s  %s' % (m, p, st, body.replace('\n', ' ')[:190]))
