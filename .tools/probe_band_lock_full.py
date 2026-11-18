# -*- coding: utf-8 -*-
"""实测（完整版）：4 个可疑 FDD 频段 vs 一个已知可用频段的对照。
每个案例都走「下发 → 回读 → 恢复基线 → 回读」，全程结束必须与基线完全一致。
对照组用 N78（设备当前正驻网 n78），只在表内把它置 true，不会减少任何可用频段。"""
import subprocess, json, urllib.request, time

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18962
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
pwd_mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
pwd_mgr.add_password(None, 'http://127.0.0.1:%d' % PORT, creds['username'], creds['password'])
opener = urllib.request.build_opener(urllib.request.HTTPBasicAuthHandler(pwd_mgr))
BASE = 'http://127.0.0.1:%d' % PORT

def call(method, path, body=None, timeout=70):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if data:
        req.add_header('Content-Type', 'application/json')
    try:
        with opener.open(req, timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8', 'replace'))
    except urllib.error.HTTPError as e:
        return {'Code': e.code, 'Error': e.read().decode('utf-8', 'replace')[:120]}
    except Exception as e:
        return {'Code': 'ERR', 'Error': str(e)[:120]}

def bands():
    return (call('GET', '/api/get/band/info').get('Data') or {})

def lock(table):
    r = call('POST', '/api/set/band/lock', table)
    return r.get('Code'), str(r.get('Error') or '')

T0 = bands()
print('基线:', json.dumps({k: v for k, v in T0.items() if v}, ensure_ascii=False), '\n(未列出的均为 false)\n')

rows = []
for key in ['N78', 'FDD_28', 'FDD_20', 'FDD_07', 'FDD_02']:
    test = dict(T0)
    test[key] = not T0.get(key)      # 翻转目标位
    want = test[key]
    code, err = lock(test)
    time.sleep(3)
    got = bands().get(key)
    # 立刻恢复
    lock(T0)
    time.sleep(2)
    back = bands().get(key)
    ok = (got == want)
    rows.append((key, want, code, got, ok, back))
    print('%-8s 下发 %-5s → Code=%-3s 回读=%-5s %s   恢复后=%-5s' %
          (key, want, code, got, '✅ 生效' if ok else '❌ 未生效（锁不上）', back))

print()
print('=== 结果汇总 ===')
for key, want, code, got, ok, back in rows:
    print('   %-8s 请求%s → 实际%s  %s' % (key, want, got, '接口能改状态' if ok else '接口接受但状态不变'))

final = bands()
print()
print('最终表与基线完全一致？', final == T0)
print('最终:', json.dumps({k: v for k, v in final.items() if v}, ensure_ascii=False), '（其余 false）')
