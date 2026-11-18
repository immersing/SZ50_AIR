@echo off
chcp 65001 >nul
title 正在推送到 GitHub 仓库...
cd /d "%~dp0"
echo ========================================================
echo  SZ50_AIR 项目一键推送到 GitHub
echo ========================================================
echo.
echo 正在执行推送：git push -u origin main
echo 注意：如果是首次推送，屏幕会弹出浏览器登录/授权窗口，
echo 点击【Authorize GitCredentialManager】即可自动完成绑定并上传！
echo.
git push -u origin main
echo.
if %errorlevel% equ 0 (
    echo ========================================================
    echo  推送成功！代码已更新至 GitHub:
    echo  https://github.com/immersing/-SZ50_AIR
    echo ========================================================
) else (
    echo.
    echo [提示] 若推送超时或失败，请检查是否已开启网络代理/加速器。
)
echo.
pause
