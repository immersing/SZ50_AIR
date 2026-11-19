#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SZ50 认证网关 —— 第二段：爆破速率 / 限速 / 会话伪造"""
import http.client, base64, time, threading, statistics, sys

HOST = "192.168.0.1"

def one(user, pwd, path="/webui/index.html", cookie=None, timeout=15):
    c = http.client.HTTPConnection(HOST, 80, timeout=timeout)
    try:
        c.putrequest("GET", path, skip_host=True)
        c.putheader("Host", HOST)
        tok = base64.b64encode(("%s:%s" % (user, pwd)).encode()).decode()
        c.putheader("Authorization", "Basic " + tok)
        if cookie:
            for ck in cookie:
                c.putheader("Cookie", ck)
        c.endheaders()
        r = c.getresponse()
        r.read(200)
        return r.status
    except Exception as e:
        return "ERR:%s" % type(e).__name__
    finally:
        c.close()

def phase_seq(n=15):
    print("\n=== A. 顺序爆破（单连接串行）%d 次 ===" % n)
    t0 = time.time()
    lat = []
    for i in range(n):
        s = time.time()
        st = one("admin", "wrong%d" % i)
        lat.append(time.time() - s)
    dt = time.time() - t0
    print("总耗时 %.2fs  有效速率 %.1f 次/秒  单次延迟 min/中位/最大 = %.3f/%.3f/%.3f s"
          % (dt, n / dt, min(lat), statistics.median(lat), max(lat)))
    return n / dt

def phase_conc(n=200, workers=32):
    print("\n=== B. 并发爆破 %d 次 / %d 并发 ===" % (n, workers))
    idx = [0]
    lock = threading.Lock()
    res = []
    def worker():
        while True:
            with lock:
                if idx[0] >= n:
                    return
                i = idx[0]; idx[0] += 1
            res.append(one("admin", "pw%d" % i))
    t0 = time.time()
    ths = [threading.Thread(target=worker) for _ in range(workers)]
    for t in ths: t.start()
    for t in ths: t.join()
    dt = time.time() - t0
    from collections import Counter
    print("总耗时 %.2fs  有效速率 %.1f 次/秒" % (dt, n / dt))
    print("状态分布:", dict(Counter(res)))
    return n / dt

def phase_session():
    print("\n=== C. 会话 cookie 伪造 ===")
    cases = [
        ("无 cookie", None),
        ("伪造 expires+假HMAC", ["SZ50_ADMIN_SESSION=99999999999.AAAA"]),
        ("只给时间戳", ["SZ50_ADMIN_SESSION=99999999999"]),
        ("空值", ["SZ50_ADMIN_SESSION="]),
        ("超长过期(年3000)", ["SZ50_ADMIN_SESSION=32503680000.AAAA"]),
        ("负时间戳", ["SZ50_ADMIN_SESSION=-1.AAAA"]),
        ("三点", ["SZ50_ADMIN_SESSION=1.a.b"]),
        ("正确格式坏签名(64位)", ["SZ50_ADMIN_SESSION=%d.%s" % (int(time.time()) + 3600, "A" * 43)]),
    ]
    for name, ck in cases:
        st = one("x", "y", cookie=ck)
        print("  %-26s -> %s" % (name, st))

def phase_limits():
    print("\n=== D. 资源限制 ===")
    # 大 body
    try:
        c = http.client.HTTPConnection(HOST, 80, timeout=20)
        c.putrequest("POST", "/air-api/proxy/toggle", skip_host=True)
        c.putheader("Host", HOST)
        c.putheader("Content-Length", str(20 << 20))
        c.endheaders()
        r = c.getresponse(); r.read(100)
        print("  20MB body -> %s (期望 401，未认证先被拦)" % r.status)
        c.close()
    except Exception as e:
        print("  20MB body -> 异常 %s" % type(e).__name__)
    # 并发槽耗尽（48）
    print("  并发槽 48：开 80 连接同时发未完成请求，看是否出现 503")
    socks = []
    codes = []
    def hold(i):
        try:
            s = __import__("socket").create_connection((HOST, 80), timeout=8)
            s.sendall(b"GET /webui/index.html HTTP/1.1\r\nHost: " + HOST.encode() + b"\r\n")
            socks.append(s)
        except Exception as e:
            codes.append(type(e).__name__)
    ts = [threading.Thread(target=hold, args=(i,)) for i in range(80)]
    for t in ts: t.start()
    for t in ts: t.join()
    print("  半开连接建立: %d / 80，异常: %s" % (len(socks), set(codes)))
    st = one("admin", "admin")
    print("  半开连接占位时的正常请求 -> %s (503=并发槽生效)" % st)
    for s in socks:
        try: s.close()
        except: pass
    time.sleep(1)

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "a"): phase_seq()
    if which in ("all", "c"): phase_session()
    if which in ("all", "d"): phase_limits()
    if which in ("all", "b"): phase_conc()
