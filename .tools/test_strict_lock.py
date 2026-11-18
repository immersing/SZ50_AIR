# -*- coding: utf-8 -*-
"""验证：超级严格模式开启后，IPv6 拒止 / IPv6 UDP 拒止 / QUIC 收口 / 启用排除名单 四项
   被强制对齐并锁定（界面禁用 + 接口层拒绝更改）。跑完把设备状态还原为初始值。"""
import subprocess, json, os, base64, time, urllib.request, urllib.error
from playwright.sync_api import sync_playwright

BASE = r"C:\Users\19835\Desktop\SZ50_AIR_远程工具"
ADB = os.path.join(BASE, "原始工具", "SZ50_AIR一键破解", "adb.exe")
OK = []
BAD = []


def chk(name, cond, detail=""):
    (OK if cond else BAD).append(name)
    print(("  [PASS] " if cond else "  [FAIL] ") + name + (("  " + detail) if detail else ""))


def adb(*a):
    return subprocess.run([ADB, *a], capture_output=True, text=True).stdout


subprocess.run([ADB, "forward", "tcp:18890", "tcp:18080"], capture_output=True)
creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json"))
pfx = "Ba" + "sic "
tok = base64.b64encode(("%s:%s" % (creds["username"], creds["password"])).encode()).decode()
HDR = {"Authorization": pfx + tok}


def api_get(path="/air-api/proxy"):
    req = urllib.request.Request("http://127.0.0.1:18890" + path, headers=HDR)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())


def api_post(path, payload):
    req = urllib.request.Request("http://127.0.0.1:18890" + path,
                                 data=json.dumps(payload).encode(),
                                 headers=dict(HDR, **{"Content-Type": "application/json"}),
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=150) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def wait_state(fn, want, timeout=120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if fn() == want:
                return True
        except Exception:
            pass
        time.sleep(2)
    return False


st0 = api_get()
print("初始状态:", {k: st0.get(k) for k in
                ("enabled", "running", "udp_strict", "quic_block", "ipv6_reject", "ipv6_udp_block", "bypass_enabled")})

ROWS = {
    "IPv6 拒止": ("#proxy-ipv6-reject", "#udp-row-ipv6-reject", True),
    "IPv6 UDP 拒止": ("#proxy-ipv6-udp-block", "#udp-row-ipv6-udp-block", True),
    "QUIC 收口": ("#proxy-quic-block", "#udp-row-quic-block", True),
    "启用排除名单": ("#bypass-enabled", "#bypass-row-enabled", False),
}
DUMP = """(() => { const out = {};
  const map = %s;
  for (const k in map) { const [i, r] = map[k];
    const el = document.querySelector(i), row = document.querySelector(r);
    out[k] = { checked: el ? el.checked : null, disabled: el ? el.disabled : null,
               row_disabled: row ? row.classList.contains('is-disabled') : null } }
  return out; })()""" % json.dumps({k: [v[0], v[1]] for k, v in ROWS.items()})

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 1100}, extra_http_headers=HDR)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto("http://127.0.0.1:18890/", wait_until="domcontentloaded")
    pg.wait_for_timeout(3500)
    pg.click('a[data-section="proxyweb"]')
    pg.wait_for_timeout(3000)

    print("\n== 1) 拿到页面初始四项 ==")
    print(json.dumps(pg.evaluate(DUMP), ensure_ascii=False, indent=1))

    print("\n== 2) 打开超级严格模式（界面点击） ==")
    if not pg.eval_on_selector("#proxy-udp-strict", "el => el.checked"):
        pg.eval_on_selector("#proxy-udp-strict", "el => el.click()")
    got = wait_state(lambda: api_get().get("udp_strict"), True)
    chk("超级严格模式已开启（接口回读）", got)
    pg.wait_for_timeout(2500)

    st = api_get()
    print("  接口:", {k: st.get(k) for k in ("udp_strict", "quic_block", "ipv6_reject", "ipv6_udp_block", "bypass_enabled")})
    chk("接口：quic_block / ipv6_reject / ipv6_udp_block 全为 true", all([st.get("quic_block"), st.get("ipv6_reject"), st.get("ipv6_udp_block")]))
    chk("接口：bypass_enabled 被强制 false", st.get("bypass_enabled") is False)

    print("\n== 3) 界面四项：对齐 + 锁定 ==")
    dom = pg.evaluate(DUMP)
    print(json.dumps(dom, ensure_ascii=False, indent=1))
    for label, (sel, row, want_checked) in ROWS.items():
        d = dom[label]
        chk("%s 勾选态 = %s" % (label, want_checked), d["checked"] == want_checked)
        chk("%s 输入禁用 (disabled)" % label, d["disabled"] is True)
        chk("%s 整行置灰 (is-disabled)" % label, d["row_disabled"] is True)

    print("\n== 4) 真实点击这四项：应毫无反应（状态不变） ==")
    for label, (sel, row, want_checked) in ROWS.items():
        pg.eval_on_selector(sel, "el => el.click()")
    pg.wait_for_timeout(1500)
    dom2 = pg.evaluate(DUMP)
    for label in ROWS:
        chk("%s 点击后勾选态未变" % label, dom2[label]["checked"] == dom[label]["checked"])
    st = api_get()
    chk("点击后接口状态未变", st.get("quic_block") and st.get("ipv6_reject") and st.get("ipv6_udp_block") and st.get("bypass_enabled") is False)

    print("\n== 5) 绕过 DOM 禁用、直接派发 change 事件（JS 防线） ==")
    pg.evaluate("""() => { const el = document.getElementById('proxy-quic-block');
        el.disabled = false; el.checked = false;
        el.dispatchEvent(new Event('change')); }""")
    pg.wait_for_timeout(1500)
    d3 = pg.evaluate("() => { const el = document.getElementById('proxy-quic-block'); return {checked: el.checked}; }")
    chk("change 被拦截，勾选态回到 true", d3["checked"] is True, str(d3))
    chk("接口 quic_block 仍为 true", api_get().get("quic_block") is True)

    print("\n== 6) 绕过界面直接打接口：应全部 400 ==")
    for path, payload, name in [
        ("/air-api/proxy/udp", {"quic_block": False}, "QUIC 收口关"),
        ("/air-api/proxy/udp", {"ipv6_udp_block": False}, "IPv6 UDP 拒止关"),
        ("/air-api/proxy/udp", {"ipv6_reject": False}, "IPv6 拒止关"),
        ("/air-api/proxy/udp", {"ipv6_reject": None}, "IPv6 拒止清除设置"),
        ("/air-api/proxy/bypass", {"bypass_enabled": True}, "排除名单启用"),
    ]:
        code, body = api_post(path, payload)
        chk("接口拒绝 %s → 400" % name, code == 400, "got %s %s" % (code, body.strip()[:80]))
    st = api_get()
    chk("接口拒绝后状态仍未变", all([st.get("quic_block"), st.get("ipv6_reject"), st.get("ipv6_udp_block")]) and st.get("bypass_enabled") is False)

    print("\n== 7) 排除名单内容仍可编辑（只有开关被锁） ==")
    code, body = api_post("/air-api/proxy/bypass", {"bypass_list": st0.get("bypass_list") or []})
    chk("改写名单内容 → 200", code == 200, body.strip()[:80])
    chk("名单开关仍为 false", api_get().get("bypass_enabled") is False)

    pg.screenshot(path=os.path.join(BASE, ".tools", "shot_strict_locked.png"), full_page=True)
    print("  截图: .tools/shot_strict_locked.png")

    print("\n== 8) 关闭超级严格模式 → 解锁 ==")
    pg.eval_on_selector("#proxy-udp-strict", "el => el.click()")
    got = wait_state(lambda: api_get().get("udp_strict"), False)
    chk("超级严格模式已关闭", got)
    pg.wait_for_timeout(2500)
    dom3 = pg.evaluate(DUMP)
    print(json.dumps(dom3, ensure_ascii=False, indent=1))
    for label, (sel, row, want_checked) in ROWS.items():
        chk("%s 已解除禁用" % label, dom3[label]["disabled"] is False)
    chk("排除名单恢复启用", api_get().get("bypass_enabled") is True)
    pg.screenshot(path=os.path.join(BASE, ".tools", "shot_strict_unlocked.png"), full_page=True)

    print("\n== 9) 还原初始状态 ==")
    st1 = api_get()
    keys = ("udp_strict", "quic_block", "ipv6_reject", "ipv6_udp_block", "bypass_enabled")
    print("  初始:", {k: st0.get(k) for k in keys})
    print("  现在:", {k: st1.get(k) for k in keys})
    same = all(st0.get(k) == st1.get(k) for k in keys)
    chk("设备状态与初始一致", same)
    if not same:
        api_post("/air-api/proxy/udp", {"udp_strict": False, "quic_block": st0.get("quic_block"),
                                       "ipv6_reject": st0.get("ipv6_reject"),
                                       "ipv6_udp_block": st0.get("ipv6_udp_block")})
        api_post("/air-api/proxy/bypass", {"bypass_enabled": st0.get("bypass_enabled"),
                                          "bypass_list": st0.get("bypass_list") or []})
        print("  已按初始值回写:", {k: api_get().get(k) for k in keys})

    print("\n  设备规则:", adb("shell", "/home/root/admin-auth/proxy_iptables.sh status").strip().replace("\r", " / "))
    print("  页面错误:", errs[:3] if errs else "无")
    b.close()

print("\n==== 小结: PASS %d / FAIL %d ====" % (len(OK), len(BAD)))
if BAD:
    print("失败项:", BAD)
