@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在运行自动测试...
where python >nul 2>nul
if %errorlevel%==0 (
  python -m unittest discover -s tests -v
  goto :end
)
py -3 -m unittest discover -s tests -v
:end
pause
