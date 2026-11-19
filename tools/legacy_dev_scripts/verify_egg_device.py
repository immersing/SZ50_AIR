# -*- coding: utf-8 -*-
"""真机端到端验收（星夜彩蛋 v2）：经 adb forward 打开设备后台，验证
① mp3 的 Content-Type（不是 audio/* 就会播放失败）② 音乐是否真在播
③ 彩蛋期间的采集是否冻结（真机有真实轮询）④ 帧率 ⑤ 退出后恢复 ⑥ 无 JS 报错。"""
import base64, json, subprocess
from playwright.sync_api import sync_playwright

ADB = r"原始工具/SZ50_AIR一键破解/adb.exe"


def adb(*args):
    return subprocess.run([ADB, *args], capture_output=True, text=True).stdout


creds = json.loads(adb("shell", "cat /home/root/admin-auth/credentials.json").replace("\r", ""))
tok = base64.b64encode(("%s:%s" % (creds["username"], creds["password"])).encode()).decode()
print("凭据用户名:", creds["username"])
adb("forward", "tcp:18801", "tcp:18080")
print("forward 已建:", adb("forward", "list").strip())

res = {}
with sync_playwright() as pw:
    br = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    ctx = br.new_context(viewport={"width": 1440, "height": 900},
                         extra_http_headers={"Authorization": "Basic " + tok})
    page = ctx.new_page()
    reqs, mimes, errs = [], {}, []
    page.on("request", lambda r: reqs.append(r.url))
    page.on("response", lambda r: mimes.setdefault(r.url.split("/")[-1], r.headers.get("content-type")))
    page.on("pageerror", lambda e: errs.append(str(e)[:200]))
    page.goto("http://127.0.0.1:18801/", wait_until="load")
    page.wait_for_timeout(4000)
    res["title"] = page.title()

    # 进彩蛋
    page.click("#brand-star")
    page.wait_for_timeout(1500)
    res["egg_state"] = page.evaluate("""() => { const a = document.getElementById('air-egg-audio');
        return { egg: document.body.classList.contains('air-egg'),
                 theme: document.documentElement.getAttribute('data-theme') || '',
                 fs: !!document.fullscreenElement,
                 mainOpacity: getComputedStyle(document.querySelector('.main-content')).opacity,
                 mainVisibility: getComputedStyle(document.querySelector('.main-content')).visibility,
                 hiddenSections: Array.from(document.querySelectorAll('section[id$="-section"]')).filter(s=>s.hidden).length,
                 sidebarAfter: getComputedStyle(document.querySelector('.sidebar'),'::after').display,
                 audio: { paused: a.paused, volume: Math.round(a.volume*100)/100,
                          currentTime: Math.round(a.currentTime*100)/100,
                          readyState: a.readyState, error: a.error && a.error.code, loop: a.loop } }; }""")

    mark = len(reqs)
    page.wait_for_timeout(4000)
    res["requests_during_egg_4s"] = len(reqs) - mark
    res["data_reqs_during_egg_4s"] = len([u for u in reqs[mark:] if "/air-api" in u or "/api/" in u])

    res["fps_and_audio_again"] = page.evaluate("""() => new Promise(r => {
        const cv = document.getElementById('air-bg'), c = cv.getContext('2d');
        let n = 0; const of = c.fillRect.bind(c);
        c.fillRect = function () { n++; return of.apply(this, arguments); };
        const t0 = performance.now();
        setTimeout(() => { c.fillRect = of; const a = document.getElementById('air-egg-audio');
            r({ fps: Math.round(n / ((performance.now()-t0)/1000)), audioTime: Math.round(a.currentTime*100)/100,
                audioPaused: a.paused, volume: Math.round(a.volume*100)/100 }); }, 3000);
    })""")
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/egg_device_on.png")

    # 退出
    page.click("#brand-star")
    page.wait_for_timeout(1500)
    res["after_exit"] = page.evaluate("""() => ({ egg: document.body.classList.contains('air-egg'),
        theme: document.documentElement.getAttribute('data-theme') || '',
        mainOpacity: getComputedStyle(document.querySelector('.main-content')).opacity,
        mainVisibility: getComputedStyle(document.querySelector('.main-content')).visibility,
        visibleSection: (document.querySelector('section:not([hidden])')||{}).id,
        audioPaused: document.getElementById('air-egg-audio').paused })""")
    mark2 = len(reqs)
    page.wait_for_timeout(3500)
    res["requests_after_exit_3_5s"] = len(reqs) - mark2
    page.screenshot(path=r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/.tools/egg_device_after.png")

    res["mp3_content_type"] = mimes.get("StarWish.mp3")
    res["console_errors"] = errs[:6]
    br.close()

print(json.dumps(res, ensure_ascii=False, indent=1))
