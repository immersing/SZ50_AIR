@echo off
cd /d "%~dp0"
echo ==============================================
echo Pushing to GitHub: https://github.com/immersing/SZ50_AIR.git
echo ==============================================
git push -u origin main
git push origin --tags
echo.
pause
