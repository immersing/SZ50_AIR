#!/usr/bin/env bash
# 部署：顶栏「全屏 / 退出全屏」按钮 + 深浅色渐变过渡（2026-09-30）
# 推 air-fullscreen.js（新）、air-dark.css、air-role.css、index.html
# 跑法（项目根目录）： MSYS_NO_PATHCONV=1 bash .tools/deploy_theme_fullscreen.sh
set -eu
ADB="原始工具/SZ50_AIR一键破解/adb.exe"
export MSYS_NO_PATHCONV=1

echo "== 0) 设备空间与连接 =="
"$ADB" shell 'df -h / /mnt/userdata | grep -v Filesystem'
"$ADB" devices

echo "== 1) 推送（先落 .new，内容相同就不动原文件）=="
for f in air-fullscreen.js air-dark.css air-role.css; do
  "$ADB" push "ui/$f" "/webui/$f.new"
  "$ADB" shell "cmp -s /webui/$f /webui/$f.new && echo '$f 无变化' || mv -f /webui/$f.new /webui/$f"
done
"$ADB" push ui/index.html /webui/index.html.new
"$ADB" shell 'cmp -s /webui/index.html /webui/index.html.new && echo "index.html 无变化" || mv -f /webui/index.html.new /webui/index.html'

echo "== 2) 回读校验 =="
"$ADB" shell 'ls -l /webui/air-fullscreen.js /webui/air-dark.css /webui/air-role.css /webui/index.html'
echo "--- index.html 里的引用与元素 ---"
"$ADB" shell 'grep -o "air-fullscreen.js?v=[0-9.]*\|air-dark.css?v=[0-9.]*\|air-role.css?v=[0-9.]*\|fullscreen-toggle-btn\|i-compress" /webui/index.html | sort -u'
echo "--- md5（应与本地一致）---"
"$ADB" shell 'md5sum /webui/air-fullscreen.js /webui/air-dark.css /webui/air-role.css /webui/index.html'
md5sum ui/air-fullscreen.js ui/air-dark.css ui/air-role.css ui/index.html

echo "== 3) 网关端口自检（401 = 网关正常、未登录）=="
curl -s -o /dev/null -w " :18080 -> %{http_code}\n" --max-time 6 http://192.168.0.1:18080/
echo "完成。浏览器里 Ctrl+F5 强刷后台（index.html 与 css 常被缓存）。"
