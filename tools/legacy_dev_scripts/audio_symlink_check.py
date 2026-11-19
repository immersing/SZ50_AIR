# -*- coding: utf-8 -*-
"""验证 /webui/StarWish.mp3 软链（指向 /mnt/userdata/media/）能否被网页服务器正常提供、并被 audio 元素播放。"""
import json, os, subprocess
from playwright.sync_api import sync_playwright

ADB = r"C:/Users/19835/Desktop/SZ50_AIR_远程工具/原始工具/SZ50_AIR一键破解/adb.exe"
env = dict(os.environ, MSYS_NO_PATHCONV="1")
R = {}
subprocess.run([ADB, "forward", "--remove-all"], capture_output=True, env=env)
R["forward"] = subprocess.run([ADB, "forward", "tcp:18080", "tcp:18080"],
                              capture_output=True, text=True, env=env).stdout.strip()

with sync_playwright() as pw:
    br = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    ctx = br.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.goto("http://127.0.0.1:18080/", wait_until="load", timeout=45000)
    page.wait_for_timeout(1200)
    guest = (page.query_selector("button[name='as']") or page.query_selector("button[value='visitor']")
             or page.query_selector("button:has-text('访客')"))
    if guest:
        guest.click()
        page.wait_for_timeout(3500)

    # ① 直接取文件（带 Range，模拟流式播放）
    R["fetch_range"] = page.evaluate("""async () => {
        try {
            const r = await fetch('/StarWish.mp3', {headers: {Range: 'bytes=0-2047'}});
            const buf = await r.arrayBuffer();
            return { status: r.status, bytes: buf.byteLength,
                     type: r.headers.get('content-type'),
                     len: r.headers.get('content-length'),
                     range: r.headers.get('content-range'),
                     acceptRanges: r.headers.get('accept-ranges') };
        } catch (e) { return { error: String(e) }; }
    }""")

    # ② 让 audio 元素真的加载并播放（彩蛋里就是这样播的）
    R["audio"] = page.evaluate("""async () => {
        const a = document.getElementById('air-egg-audio');
        if (!a) return { error: 'no audio element' };
        a.currentTime = 0;
        try { await a.play(); } catch (e) { return { playError: String(e) }; }
        await new Promise(r => setTimeout(r, 2500));
        return { paused: a.paused, t: +a.currentTime.toFixed(2),
                 duration: Number.isFinite(a.duration) ? +a.duration.toFixed(1) : null,
                 err: a.error && a.error.code,
                 src: a.currentSrc.split('/').pop() };
    }""")
    br.close()

subprocess.run([ADB, "forward", "--remove-all"], capture_output=True, env=env)
print(json.dumps(R, ensure_ascii=False, indent=1))
