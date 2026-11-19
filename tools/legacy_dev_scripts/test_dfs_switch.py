# -*- coding: utf-8 -*-
"""决定性验证：切到 DFS 信道 56，看热点能否在等足 CAC 后自动恢复。
修复前：约 11.6 秒就误判失败 → disable wifi 打断 CAC → connman 卡死、热点永久丢失。
修复后：耐心轮询最长 100 秒 → CAC 完成后热点应自行恢复（carrier=1 且信道=56）。"""
import subprocess, json, time, urllib.request

ADB = './原始工具/SZ50_AIR一键破解/adb.exe'
PORT = 18931
subprocess.run([ADB, 'forward', 'tcp:%d' % PORT, 'tcp:18080'], capture_output=True)
creds = json.loads(subprocess.run([ADB, 'shell', 'cat /home/root/admin-auth/credentials.json'],
                                  capture_output=True, text=True).stdout)
pwd = urllib.request.HTTPPasswordMgrWithDefaultRealm()
pwd.add_password(None, 'http://127.0.0.1:%d' % PORT, creds['username'], creds['password'])
opener = urllib.request.build_opener(urllib.request.HTTPBasicAuthHandler(pwd))


def api(path, data=None):
    req = urllib.request.Request('http://127.0.0.1:%d%s' % (PORT, path))
    if data is not None:
        req.add_header('Content-Type', 'application/json')
        req.data = json.dumps(data).encode()
    try:
        with opener.open(req, timeout=40) as r:
            return r.status, json.loads(r.read().decode('utf-8'))
    except Exception as e:
        return 'ERR', {'error': str(e)[:60]}


def sh(cmd):
    return subprocess.run([ADB, 'shell', cmd], capture_output=True, text=True).stdout.strip()


DFS_CH = 56          # DFS 段（52-64），需要雷达检测 CAC

print('=== 起点 ===')
st, d0 = api('/air-api/wifi/power')
car0 = sh('cat /sys/class/net/wlan0/carrier')
print('  %s | carrier=%s' % (json.dumps(d0, ensure_ascii=False), car0))

print('\n=== 切到 DFS 信道 %d ===' % DFS_CH)
t0 = time.time()
code, body = api('/air-api/wifi/channel', {'channel': DFS_CH, 'mode': '5G'})
print('  接口返回 http=%s %s（异步重启，热点在后台等 CAC）' % (code, json.dumps(body, ensure_ascii=False)))

recovered = None
worst = ''
for i in range(60):                      # 最多 180 秒
    time.sleep(3)
    el = time.time() - t0
    _, d = api('/air-api/wifi/power')
    car = sh('cat /sys/class/net/wlan0/carrier 2>/dev/null || echo 0')
    check = sh('wpa_cli -i wlan0 status 2>/dev/null | grep -E "^(mode|freq)" | tr "\\n" " "')
    line = '  [%5.1fs] carrier=%s enabled=%s mode=%s ch=%s | %s' % (
        el, car, d.get('enabled'), d.get('mode'), d.get('channel'), check.strip()[:46])
    if i < 6 or (car == '1' and d.get('channel') == DFS_CH and not recovered):
        print(line)
    if car == '1' and d.get('enabled') and d.get('channel') == DFS_CH:
        recovered = el
        print(line + '   ← ★ 热点已在 DFS 信道恢复广播')
        break
    if 'Not supported' in json.dumps(d):
        worst = d

print('\n=== 结论 ===')
if recovered:
    print('  ✓ 切到 DFS 信道 %d 后，热点在 %.0f 秒自动恢复（修复前会永久丢失）' % (DFS_CH, recovered))
else:
    print('  ✗ 180 秒内未恢复，最终状态: %s' % json.dumps(api('/air-api/wifi/power')[1], ensure_ascii=False))
print('  connmand 进程: %s' % sh('pidof connmand'))
print('  hostapd 进程 : %s' % sh('pidof hostapd'))
