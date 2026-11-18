#!/usr/bin/env bash
# 星夜彩蛋部署：把 ui/index.html + air-egg.js + air-egg.css + air-bg.js + StarWish.mp3 推到设备 /webui/
# 跑法（项目根目录）：MSYS_NO_PATHCONV=1 bash .tools/deploy_egg.sh
# 前置：设备已插 USB 且 `adb devices` 能看到设备（默认 5037，与「一键破解」工具共用）
set -eu
ADB="原始工具/SZ50_AIR一键破解/adb.exe"
export MSYS_NO_PATHCONV=1

echo "== 0) 设备空间（音乐 3.1 MiB，先看清余量）=="
"$ADB" shell 'df -h /webui /mnt/data 2>/dev/null | grep -v "^Filesystem" || df -h | head -5'

echo "== 1) 设备状态 =="
"$ADB" devices

echo "== 2) 推送（index.html 先落临时名，再原子替换）=="
"$ADB" push ui/air-egg.js    /webui/air-egg.js
"$ADB" push ui/air-egg.css   /webui/air-egg.css
"$ADB" push ui/air-bg.js     /webui/air-bg.js
# 音乐放 /mnt/userdata（根分区只剩几 MB），/webui/ 里只留一个指向它的软链
"$ADB" shell 'mkdir -p /mnt/userdata/media'
"$ADB" push ui/StarWish.mp3  /mnt/userdata/media/StarWish.mp3
"$ADB" shell 'rm -f /webui/StarWish.mp3; ln -sf /mnt/userdata/media/StarWish.mp3 /webui/StarWish.mp3'
"$ADB" push ui/index.html    /webui/index.html.new
"$ADB" shell 'cmp -s /webui/index.html /webui/index.html.new && echo "index.html 无变化" || mv -f /webui/index.html.new /webui/index.html'

echo "== 3) 回读校验 =="
"$ADB" shell 'ls -l /webui/air-egg.js /webui/air-egg.css /webui/air-bg.js /webui/StarWish.mp3'
"$ADB" shell 'echo "--- 根分区余量（音乐在 userdata，根分区不该再被它占）---"; df -h / /mnt/userdata'
"$ADB" shell 'grep -o "air-egg[^\"]*\|air-bg\.js?v=[0-9.]*\|StarWish.mp3" /webui/index.html | sort -u'
"$ADB" shell 'grep -c "brand-star" /webui/index.html || true'

echo "== 4) 网关与音乐静态文件 =="
curl -s -o /dev/null -w "后台 :18080 -> %{http_code}（401 = 网关正常、未登录）\n" --max-time 6 http://192.168.0.1:18080/
curl -s -o /dev/null -w "StarWish.mp3 -> %{http_code} %{size_download} 字节（需登录，401 也算文件在位）\n" --max-time 8 http://192.168.0.1:18080/StarWish.mp3

echo "完成。浏览器里 Ctrl+F5 强制刷新后台（index.html 自身常被缓存），再点左上角星星。"
