@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul

where python >nul 2>nul
if errorlevel 1 goto nopython

python -X utf8 "%~dp0tools\launch_desk.py" %*
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" pause
exit /b %RC%

:nopython
echo.
echo Python 3.9+ was not found.
echo Install Python and enable "Add Python to PATH".
echo Download: https://www.python.org/downloads/
echo.
pause
exit /b 1
