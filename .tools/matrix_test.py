# -*- coding: utf-8 -*-
"""代理开关矩阵测试（分批版）
用法: python .tools/matrix_test.py A|B|C
  A = 智能分流 6 组   B = 全局代理 6 组   C = 排除名单对照 2 组
每组测量：境外出口 / 国内出口 / DNS 解析器回显 / IPv6 直连 / 连通性与耗时
客户端请求强制走随身 WiFi（USB RNDIS 192.168.0.200）。
"""
import subprocess, json, base64, time, re, os, sys
from datetime import datetime

BASE = r"C:\Users\19835\Desktop\SZ50_AIR_远程工具"
ADB = os.path.join(BASE, "原始工具", "SZ50_AIR一键破解", "adb.exe")
API = "http://192.168.0.1:18080/air-api/proxy"
RNDIS4 = "192.168.0.200"
OUT = os.path.join(BASE, ".tools", "matrix_result.json")
LOG = os.path.join(BASE, ".tools", "matrix_progress.log")

BATCH = (sys.argv[1] if len(sys.argv) > 1 else "A").upper()


def log(msg):
    line = "%s %s" % (datetime.now().strftime("%H:%M:%S"), msg)
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def adb(*a):
    return subprocess.run([ADB, *a], capture_output=True, text=True).stdout


creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json"))
U, P = creds["username"], creds["password"]


def api(method, path, body=None, timeout=200):
    cmd = ["curl", "-s", "-m", str(timeout), "-u", U + ":" + P, "-X", method, API + path]
    if body is not None:
        cmd += ["-H", "Content-Type: application/json", "-d", json.dumps(body)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        return json.loads(r.stdout)
    except Exception:
        return {"raw": (r.stdout or "")[:150]}


def wait_ready(expect_mode=None, timeout=200):
    """轮询直到网关报告 running 且模式符合预期"""
    t0 = time.time()
    while time.time() - t0 < timeout:
        st = api("GET", "", timeout=20)
        if st.get("running") and (expect_mode is None or st.get("routing_mode") == expect_mode):
            return st
        time.sleep(3)
    return api("GET", "", timeout=20)


def set_state(mode=None, ipv6_reject="skip", ipv6_udp="skip", quic="skip", bypass="skip"):
    if mode:
        api("POST", "/mode", {"mode": mode})
    body = {}
    if ipv6_reject != "skip":
        body["ipv6_reject"] = ipv6_reject
    if ipv6_udp != "skip":
        body["ipv6_udp_block"] = ipv6_udp
    if quic != "skip":
        body["quic_block"] = quic
    if body:
        api("POST", "/udp", body)
    if bypass != "skip":
        api("POST", "/bypass", {"bypass_enabled": bypass})
    return wait_ready(mode)


def curl(args, timeout=15):
    return subprocess.run(["curl", "-s", "-m", str(timeout), "--interface", RNDIS4] + args,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def v6_addr():
    out = subprocess.run(["ipconfig"], capture_output=True, timeout=30).stdout.decode("gbk", "replace")
    # 以 RNDIS 的 IPv4 地址为锚点向上找同段的全局 IPv6（避免正则在适配器之间的空行处误匹配）
    idx = out.find("192.168.0.200")
    if idx < 0:
        return None
    seg = out[max(0, idx - 900):idx]
    for m in re.finditer(r"IPv6 地址[^:]*:\s*([0-9a-fA-F:]+)", seg):
        a = m.group(1).strip()
        if not a.lower().startswith("fe80"):
            return a
    return None


def measure(extra_bilibili=False):
    r = {}
    o = curl(["-4", "https://www.cloudflare.com/cdn-cgi/trace"]).stdout or ""
    m = re.search(r"^ip=(.+)$", o, re.M)
    r["exit_v4"] = m.group(1).strip() if m else "(fail)"
    m = re.search(r"^loc=(.+)$", o, re.M)
    r["exit_loc"] = m.group(1).strip() if m else "-"

    o2 = curl(["-4", "http://ip.3322.net"], timeout=12).stdout.strip()
    r["exit_cn"] = o2[:39] if o2 else "(fail)"

    dns = subprocess.run(["nslookup", "-timeout=6", "-type=txt", "o-o.myaddr.l.google.com", "192.168.0.1"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    m = re.search(r'"([0-9]{1,3}(?:\.[0-9]{1,3}){3})"', dns)
    r["dns_resolver"] = m.group(1) if m else "(timeout)"

    a6 = v6_addr()
    if a6:
        o6 = subprocess.run(["curl", "-s", "-m", "10", "--interface", a6, "https://api64.ipify.org"],
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
        val = (o6.stdout or "").strip()
        r["v6"] = val[:44] if val else "(blocked)"
    else:
        r["v6"] = "(no-v6-addr)"

    for name, url in (("google", "https://www.google.com/generate_204"),
                      ("chatgpt", "https://chatgpt.com/cdn-cgi/trace"),
                      ("baidu", "https://www.baidu.com")):
        t = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}|%{time_total}", "-m", "15",
                            "--interface", RNDIS4, "-4", url], capture_output=True, text=True)
        r[name] = t.stdout.strip() or "(fail)"
    if extra_bilibili:
        b = subprocess.run(["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}|%{time_total}", "-m", "15",
                            "--interface", RNDIS4, "-4", "https://www.bilibili.com"], capture_output=True, text=True)
        r["bilibili"] = b.stdout.strip() or "(fail)"
    return r


A_GROUPS = [
    ("分流·v6跟随", dict(mode="bypass_cn", ipv6_reject=None, ipv6_udp="skip", quic=False)),
    ("分流·v6跟随·QUIC收口", dict(mode="bypass_cn", ipv6_reject=None, ipv6_udp="skip", quic=True)),
    ("分流·v6拒止(TCP+UDP)", dict(mode="bypass_cn", ipv6_reject=True, ipv6_udp=True, quic=False)),
    ("分流·v6拒止(TCP+UDP)·QUIC收口", dict(mode="bypass_cn", ipv6_reject=True, ipv6_udp=True, quic=True)),
    ("分流·v6拒止(仅TCP)", dict(mode="bypass_cn", ipv6_reject=True, ipv6_udp=False, quic=False)),
    ("分流·v6拒止(仅TCP)·QUIC收口", dict(mode="bypass_cn", ipv6_reject=True, ipv6_udp=False, quic=True)),
]
B_GROUPS = [
    ("全局·v6跟随(TCP+UDP)", dict(mode="global", ipv6_reject=None, ipv6_udp=True, quic=False)),
    ("全局·v6跟随(TCP+UDP)·QUIC收口", dict(mode="global", ipv6_reject=None, ipv6_udp=True, quic=True)),
    ("全局·v6跟随(仅TCP)", dict(mode="global", ipv6_reject=None, ipv6_udp=False, quic=False)),
    ("全局·v6跟随(仅TCP)·QUIC收口", dict(mode="global", ipv6_reject=None, ipv6_udp=False, quic=True)),
    ("全局·v6放行", dict(mode="global", ipv6_reject=False, ipv6_udp="skip", quic=False)),
    ("全局·v6放行·QUIC收口", dict(mode="global", ipv6_reject=False, ipv6_udp="skip", quic=True)),
]

log("=== 批次 %s 开始 ===" % BATCH)
existing = []
if os.path.exists(OUT):
    try:
        existing = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        existing = []

if BATCH in ("A", "B"):
    groups = A_GROUPS if BATCH == "A" else B_GROUPS
    for idx, (label, cfg) in enumerate(groups, 1):
        log("[%d/%d] %s 切换中…" % (idx, len(groups), label))
        st = set_state(**cfg)
        log("    生效: mode=%s ipv6_reject=%s ipv6_udp=%s quic=%s running=%s err=%s" % (
            st.get("routing_mode"), st.get("ipv6_reject"), st.get("ipv6_udp_block"),
            st.get("quic_block"), st.get("running"), st.get("last_error") or "-"))
        m = measure()
        log("    测量: %s" % json.dumps(m, ensure_ascii=False))
        existing.append({"group": label, "batch": BATCH,
                         "effective": {k: st.get(k) for k in ("routing_mode", "ipv6_reject", "ipv6_udp_block", "quic_block")},
                         "measured": m})
        json.dump(existing, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
else:  # C 批：排除名单对照
    for flag in (True, False):
        label = "全局·排除名单%s" % ("开" if flag else "关")
        log("[*] %s 切换中…" % label)
        st = set_state(mode="global", ipv6_reject=None, ipv6_udp=True, quic=False, bypass=flag)
        log("    生效: bypass_enabled=%s running=%s" % (st.get("bypass_enabled"), st.get("running")))
        m = measure(extra_bilibili=True)
        log("    测量: %s" % json.dumps(m, ensure_ascii=False))
        existing.append({"group": label, "batch": "C",
                         "effective": {"bypass_enabled": st.get("bypass_enabled")}, "measured": m})
        json.dump(existing, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

log("=== 批次 %s 完成 ===" % BATCH)
print("RESULT_FILE=" + OUT, flush=True)
