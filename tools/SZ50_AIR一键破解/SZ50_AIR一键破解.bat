@echo off
title 蔡徐坤刷坤
mode con cols=70 lines=12
adb shell exit >nul 2>nul
if %errorlevel% equ 0 (
    set ADB=设备已连接
) else (
    set ADB=无ADB设备
) 

:home
cls
echo.  %ADB%
echo.
echo.
echo.
echo.     1.adb备份镜像   2.一键破解   3.恢复刷机包    4.刷新页面
echo.
echo.
echo.
echo.
set /p n=请选择
if "%n%"=="1" call :bak
if "%n%"=="2" call :z50
if "%n%"=="3" call :z50_huifu
goto:home

:bak
adb shell exit >nul 2>nul
if %errorlevel% equ 0 (
    goto :bak_ok
) else (
    echo:无ADB设备,请插入设备
    timeout 3 >nul 2>nul
    goto :home
) 
:bak_ok
echo.
echo.--------------------------------------------
set /p ml=请输入保存的目录名：
md %ml%
adb pull /dev/ubi0_system %ml%\system
adb pull /dev/ubi0_userdata %ml%\userdata
adb pull /usr/bin/v510_startup_shell.sh %ml%\v510_startup_shell.sh
adb pull /usr/bin/mgsleep_pre.sh %ml%\mgsleep_pre.sh
echo ok
start %ml%
timeout 3 >nul 2>nul
goto :home

:z50_huifu
echo.
echo.--------------------------------------------
set /p bak=请拖入备份包所在的文件夹：
if exist "%bak%\system" (
    if exist "%bak%\userdata" (
        spd_dump --wait 600 skip_confirm 1 exec_addr 0x3f28 fdl fdl\udx710_fdl1 0x28007000 fdl fdl\udx710_fdl2 0x9efffe00 exec write_part system %bak%\system write_part userdata %bak%\userdata reset
        timeout 3 >nul 2>nul
        goto :home
    )
)
echo 镜像不存在
timeout 3 >nul 2>nul
goto :home


:z50
adb shell exit >nul 2>nul
if %errorlevel% equ 0 (
    goto :INSS
) else (
    echo:无ADB设备,请插入设备
    timeout 3 >nul 2>nul
    goto :home
) 
:INSS
adb shell mount -o remount,rw /
adb shell rm -rf /home/root/*
adb shell rm -rf /webui
adb push file\home\root /home/
adb push file\sbin\atcmd /sbin/ & adb shell chmod 777 /sbin/atcmd
adb push file\sbin\test /sbin/ & adb shell chmod 777 /sbin/test
adb push file\usr\bin\mgsleep_pre.sh /usr/bin/ & adb shell chmod 777 /usr/bin/mgsleep_pre.sh
adb push file\usr\bin\v510_startup_shell.sh /usr/bin/ & adb shell chmod 777 /usr/bin/v510_startup_shell.sh
adb push file\etc\init.d\hostname.sh /etc/init.d/hostname.sh & adb shell chmod 777 /etc/init.d/hostname.sh
adb push file\etc\init.d\hostname.sh /etc/rcS.d/S39hostname.sh & adb shell chmod 777 /etc/rcS.d/S39hostname.sh
adb push file\webui / & adb shell chmod 777 /webui/* & adb shell chmod 777 /webui/cgi-bin/*
echo ok
adb shell reboot
pause
goto:home