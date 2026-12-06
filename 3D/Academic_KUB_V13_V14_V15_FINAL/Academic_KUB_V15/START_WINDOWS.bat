@echo off
cd /d "%~dp0"
chcp 65001 >nul
where py >nul 2>nul
if not errorlevel 1 (
  py -3 server.py --open
) else (
  python server.py --open
)
if errorlevel 1 echo Error. Install Python 3.10+ or check whether port 8000 is busy.
pause
