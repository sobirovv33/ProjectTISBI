@echo off
cd /d "%~dp0"
call npm install --no-audit --no-fund
if errorlevel 1 echo Three.js installation failed. Offline WebGL2 renderer remains available.
pause
