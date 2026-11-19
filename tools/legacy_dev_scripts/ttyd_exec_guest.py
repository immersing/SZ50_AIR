#!/usr/bin/env python3
"""经认证网关(17681)的 ttyd 执行命令 —— 带访客会话 cookie。
用法: py -3.13 ttyd_exec_guest.py "命令"
"""
import asyncio, json, sys
import websockets

COOKIE_KEY = "SZ50_ADMIN_SESSION"
URL = "ws://192.168.0.1:17681/ws"


async def run(cmd, token, wait=8.0):
    headers = {"Cookie": "%s=%s" % (COOKIE_KEY, token)}
    async with websockets.connect(URL, subprotocols=["tty"], max_size=None,
                                  additional_headers=headers,
                                  open_timeout=8, close_timeout=3) as ws:
        await ws.send(json.dumps({"AuthToken": "", "columns": 200, "rows": 50}))
        try:
            first = await asyncio.wait_for(ws.recv(), timeout=8)
            authline = first if isinstance(first, str) else first.decode("utf-8", "replace")
        except Exception as e:
            authline = "no-auth-reply: %s" % e
        try:
            while True:
                await asyncio.wait_for(ws.recv(), timeout=0.7)
        except Exception:
            pass
        await ws.send("0" + cmd + "\nexit\n")
        out = b""
        try:
            while True:
                d = await asyncio.wait_for(ws.recv(), timeout=wait)
                if isinstance(d, str):
                    d = d.encode("utf-8", "replace")
                if d[:1] == b"0":
                    out += d[1:]
        except Exception:
            pass
        return authline, out.decode("utf-8", "replace")


async def main():
    token = sys.argv[1]
    cmd = sys.argv[2] if len(sys.argv) > 2 else "id; uname -a"
    authline, out = await run(cmd, token)
    print("[握手]", (authline or "")[:200])
    print("=" * 60)
    print(out.replace("\r\n", "\n").replace("\r", ""))


asyncio.run(main())
