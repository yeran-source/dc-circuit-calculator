@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在启动直流电路计算器...
echo.

where python >nul 2>nul
if %errorlevel%==0 (
  python app.py
  goto :end
)

where py >nul 2>nul
if %errorlevel%==0 (
  py -3 app.py
  goto :end
)

echo 没有找到 Python。请先安装 Python 3，并勾选 Add python.exe to PATH。
echo 下载地址：https://www.python.org/downloads/
pause
exit /b 1

:end
pause
