# -*- coding: utf-8 -*-
"""实测：FDD_28（及其它 3 个）到底能不能锁上。
设计成最小风险：先原样重发做基线 → 只翻转 FDD_28 一个 → 回读 → 立刻恢复原表 → 再回读。
锁定表语义是「允许的频段集」，多一个不支持的频段不会减少可用频段，且全程跑完即还原。"""
import subprocess, json, urllib.request, time

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18961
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

def lock(table, label):
    r = call('POST', '/api/set/band/lock', table)
    print('   %-26s -> Code=%s Error=%r' % (label, r.get('Code'), str(r.get('Error'))[:90]))

TARGETS = ['FDD_28', 'FDD_20', 'FDD_07', 'FDD_02']

T0 = bands()
print('① 当前锁定表（基线）:')
print('   ' + json.dumps(T0, ensure_ascii=False))

print()
print('② 原样重发同一张表（零副作用对照，验证接口/表可写）:')
lock(T0, '原样重发')
time.sleep(2)
T1 = bands()
print('   回读一致？', T1 == T0, '| FDD_28 =', T1.get('FDD_28'))

print()
print('③ 只把 FDD_28 翻成 true，其它保持原样，下发:')
test = dict(T0); test['FDD_28'] = True
lock(test, 'FDD_28=true')
time.sleep(3)
T2 = bands()
print('   回读 FDD_28 =', T2.get('FDD_28'), '（仍为 false ⇒ 后端/基带拒收该频段）')
print('   表是否与原样重发后相同：', T2 == T1)

print()
print('④ 恢复原表:')
lock(T0, '恢复基线')
time.sleep(2)
T3 = bands()
print('   恢复成功？', T3 == T0, '| FDD_28 =', T3.get('FDD_28'))
print('   最终表:', json.dumps(T3, ensure_ascii=False))

print()
print('⑤ 逐一下发（仅在③证明「后端接受」时才需要逐个试）：已省略，见上方结果')
print()
print('=== 结论数据 ===')
print('   目标 4 个频段在基线表中的值:', {k: T0.get(k) for k in TARGETS})
