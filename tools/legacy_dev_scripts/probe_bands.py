# -*- coding: utf-8 -*-
"""只读侦察：设备到底支持哪些频段（band/info 原始值 + AT 查询）"""
import subprocess, json, urllib.request

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18960
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
pwd_mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
pwd_mgr.add_password(None, 'http://127.0.0.1:%d' % PORT, creds['username'], creds['password'])
opener = urllib.request.build_opener(urllib.request.HTTPBasicAuthHandler(pwd_mgr))
BASE = 'http://127.0.0.1:%d' % PORT

def call(method, path, body=None, timeout=40):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if data:
        req.add_header('Content-Type', 'application/json')
    try:
        with opener.open(req, timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8', 'replace'))
    except Exception as e:
        return {'_err': str(e)[:160]}

print('=== 1) /api/get/band/info 原始值 ===')
d = call('GET', '/api/get/band/info')
data = (d or {}).get('Data') or {}
for k, v in data.items():
    print('   %-8s %s' % (k, v))

print()
print('=== 2) AT 查询（只读命令） ===')
for cmd in ['AT+SBAND?', 'AT+SPBAND?', 'AT+ECBAND?', 'AT+CGMM', 'AT+CGMR', 'AT+COPS?', 'AT+CEREG?']:
    r = call('POST', '/api/exec/atcmd', {'Method': 'execat', 'Cmd': cmd})
    code = r.get('Code')
    out = (r.get('Data') if code == 0 else r.get('Error'))
    print('   %-14s Code=%-5s %s' % (cmd, code, str(out).replace('\r', '').replace('\n', ' | ')[:200]))

print()
print('=== 3) 当前驻网小区（看实际在用哪些频段） ===')
n = call('GET', '/api/get/network')
print('   Technology =', ((n or {}).get('Data') or {}).get('Technology'))
for c in (((n or {}).get('Data') or {}).get('Network') or []):
    print('   Band=%-4s ARFCN=%-8s PCI=%-5s RSRP=%s' % (c.get('Band'), c.get('ARFCN'), c.get('PCI'), c.get('RSRP')))
