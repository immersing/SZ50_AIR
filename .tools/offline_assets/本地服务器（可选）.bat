@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在本文件夹启动本地预览服务（端口 8080）...
echo 关闭这个窗口即停止服务。
echo.
start "" http://127.0.0.1:8080/index.html
python -m http.server 8080 2>nul
if errorlevel 1 py -3.13 -m http.server 8080 2>nul
if errorlevel 1 (
  echo.
  echo 没找到 Python。请直接双击 index.html 打开（Chrome / Edge 都可以）。
  pause
)
