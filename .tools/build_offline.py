# -*- coding: utf-8 -*-
"""
构建「SZ50_AIR 后台离线演示版」：把 ui/ 的主界面与内嵌页复制成可离线（file:// 双击即开）的副本。
- 所有绝对路径资源引用改为相对路径
- 内嵌页资源改名平铺
- index.html / at.html / speedtest.html / terminal.html 注入 mock 数据层
- 离线适配：iframe 通信放宽同源判断、退出登录改提示、伪终端页
运行：py -3.13 .tools/build_offline.py
"""
import pathlib, re, shutil, sys

SRC = pathlib.Path(r"C:\Users\19835\Desktop\SZ50_AIR_远程工具\ui")
DST = pathlib.Path(r"C:\Users\19835\Desktop\SZ50_AIR_后台离线版")
MOCK_SRC = pathlib.Path(r"C:\Users\19835\Desktop\SZ50_AIR_远程工具\.tools\offline_assets")

# 平铺复制的文件（ui/ 根目录下）
FLAT = [
    "air-at.css", "air-bg.js", "air-charge.css", "air-charge.js", "air-consistency.css",
    "air-dark.css", "air-devices.css", "air-devices.js", "air-embed.js", "air-inner.css",
    "air-monitor.css", "air-monitor.js", "air-overview.css", "air-overview.js",
    "air-page-liuliang.css", "air-page-liuliang.js", "air-page-sim.css", "air-page-sim.js",
    "air-page-wifi.css", "air-page-wifi.js", "air-proxy.css", "air-proxy.js",
    "air-security.js", "air-share.js", "air-signal.js", "air-speedtest.css", "air-speedtest.js",
    "air-system.css", "air-system.js", "air-trend.css", "air-trend.js", "air-ui.css", "air-ui.js",
    "air-wifi-radar.css", "air-wifi-radar.js",
    "at-app.css", "at-app.js", "at-vendors.css", "at-vendors.js",
]
DIRS = ["layui", "vendor"]

# 内嵌页：源 -> 目标名
PAGES = {
    "inner-pages/at-index.html": "at.html",
    "inner-pages/speedtest.html": "speedtest.html",
}

# 资源重命名（内嵌页引用 -> 平铺后的本地名）
RES_MAP = [
    ("/js/chunk-vendors.907bf020.js", "at-vendors.js"),
    ("/js/app.e4a615bb.js", "at-app.js"),
    ("/css/chunk-vendors.2c686ef2.css", "at-vendors.css"),
    ("/css/app.54fd2b3f.css", "at-app.css"),
]


def rewrite_html(t: str, is_main: bool) -> str:
    for a, b in RES_MAP:
        t = t.replace(a, b)
    t = t.replace('<link rel="icon" href="favicon.ico" />', "")
    # 绝对路径 -> 相对路径（href/src/data-src）
    t = re.sub(r'\b(href|src|data-src)="/', r'\1="', t)
    # index.html：iframe 目标端口改为本地页面
    if is_main:
        old = ("document.querySelectorAll('iframe[data-target]').forEach(frame=>{const target=frame.dataset.target;"
               "if(target.startsWith('/')){frame.dataset.src=target}else{const url=new URL(window.location.origin);"
               "url.port=target;frame.dataset.src=url.origin+'/';}});")
        new = ("document.querySelectorAll('iframe[data-target]').forEach(function(frame){"
               "var map={'8080':'at.html','7681':'terminal.html'};var t=frame.dataset.target;"
               "frame.dataset.src=map[t]||(t.charAt(0)==='/'?t.slice(1):t);});")
        assert old in t, "iframe src 计算脚本未找到"
        t = t.replace(old, new)
    return t


def rewrite_js(t: str, name: str) -> str:
    # 动态加载脚本：sc.src = "/" + src  ->  相对路径
    t = t.replace('sc.src="/"+src;', 'sc.src=src;')
    t = t.replace('sc.src="/"+airPageJs[k];', 'sc.src=airPageJs[k];')
    if name == "at-app.js":
        t = t.replace('"/speedtest.html?v=2.15"', '"speedtest.html?v=2.15"')
    if name == "air-ui.js":
        # 内嵌页高度回传：file:// 下 origin 为 "null"，不再比较 origin
        t = t.replace("if(frame.contentWindow!==event.source||!frame.src||new URL(frame.src).origin!==event.origin)continue;",
                      "if(frame.contentWindow!==event.source)continue;")
    if name == "air-embed.js":
        # postMessage 目标固定为 *（file:// 下 referrer 可能为空或 file://）
        t = t.replace("let target;try{target=new URL(document.referrer).origin;}catch(e){}\n  if(!target)target='*';",
                      "let target='*';")
        t = t.replace("let target;try{target=new URL(document.referrer).origin;}catch(e){}if(!target)target='*';",
                      "let target='*';")
    if name == "air-system.js":
        # 退出登录：离线版没有登录服务，改为提示（不影响其它逻辑）
        old = """            const target = '/air-login';
            try {
                if (window.top && window.top !== window.self) {
                    window.top.location.replace(target);
                } else {
                    window.location.replace(target);
                }
            } catch (e) {
                window.location.replace(target);
            }"""
        new = """            // 离线演示版：没有登录服务，退出登录只做提示，不跳转
            window.alert('离线演示版：此处不执行退出登录，仅展示界面样式。');"""
        assert old in t, "air-system.js 退出登录片段未找到"
        t = t.replace(old, new)
    return t


def build_login(dst: pathlib.Path):
    """从 admin-auth/login_page.go 里抽出登录页模板，做成离线登录页。"""
    src = pathlib.Path(r"C:\Users\19835\Desktop\SZ50_AIR_远程工具\admin-auth\login_page.go").read_text(encoding="utf-8")
    a = src.index("const loginPageHTML = `") + len("const loginPageHTML = `")
    b = src.index("</html>", a) + len("</html>")
    html = src[a:b]
    html = html.replace("{{ERROR}}", "").replace("{{NEXT}}", "index.html").replace("{{USERNAME}}", "admin")
    html = html.replace('src="/air-bg.js"', 'src="air-bg.js"')
    html = html.replace('action="/air-login"', 'action="index.html"')
    start = "                fetch('/air-login', {"
    end = "                })['catch'](function () { form.submit(); });"
    i, j = html.index(start), html.index(end) + len(end)
    html = html[:i] + (
        "                // 离线演示版：不校验账号密码，直接播离场动画后进入后台\n"
        "                document.body.classList.add('leaving');\n"
        "                if (window.__airBgBoost) { window.__airBgBoost(3.2, 1100); }\n"
        "                setTimeout(function () { window.location.href = 'index.html'; }, 640);"
    ) + html[j:]
    (dst / "login.html").write_text(html, encoding="utf-8")


def main():
    if DST.exists():
        shutil.rmtree(DST)
    DST.mkdir(parents=True)
    (DST / "mock").mkdir()
    (DST / "pages").mkdir()

    copied = []
    for f in FLAT:
        src = SRC / f
        if not src.exists():
            print("!! 缺少", f); continue
        shutil.copy2(src, DST / f); copied.append(f)
    for d in DIRS:
        shutil.copytree(SRC / d, DST / d)
    for src_rel, dst_name in PAGES.items():
        shutil.copy2(SRC / src_rel, DST / dst_name); copied.append(dst_name)

    # 主界面
    t = (SRC / "index.html").read_text(encoding="utf-8")
    t = rewrite_html(t, is_main=True)
    head_inject = ('<script src="mock/mock-data.js"></script><script src="mock/air-mock.js"></script>')
    assert t.startswith("<!DOCTYPE html><html lang=\"zh-CN\"><head>")
    t = t.replace('<head>', '<head>' + head_inject, 1)
    (DST / "index.html").write_text(t, encoding="utf-8")

    # 内嵌页
    for _, dst_name in PAGES.items():
        t = (DST / dst_name).read_text(encoding="utf-8")
        t = rewrite_html(t, is_main=False)
        if "<head>" in t:
            t = t.replace("<head>", "<head>" + head_inject, 1)
        else:
            t = re.sub(r"(<head[^>]*>)", r"\1" + head_inject, t, count=1)
        (DST / dst_name).write_text(t, encoding="utf-8")

    # JS 重写
    for f in list(DST.glob("*.js")):
        t = f.read_text(encoding="utf-8", errors="surrogateescape")
        t2 = rewrite_js(t, f.name)
        if t2 != t:
            f.write_text(t2, encoding="utf-8", errors="surrogateescape")
            print("  改写", f.name)

    # 离线资源（mock 层、伪终端、说明）
    for f in MOCK_SRC.iterdir():
        if f.is_file():
            target = DST / "mock" / f.name if f.suffix == ".js" else DST / f.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target)

    # 登录页（从网关源码里的模板抽出来，离线化）
    build_login(DST)

    print("已构建 ->", DST)
    print("平铺文件", len(copied), "个")


if __name__ == "__main__":
    main()
