@echo off
setlocal
cd /d "%~dp0"
set "BLENDER="
for /f "delims=" %%B in ('where blender.exe 2^>nul') do if not defined BLENDER set "BLENDER=%%B"
if not defined BLENDER for /d %%D in ("%ProgramFiles%\Blender Foundation\Blender *") do if exist "%%~fD\blender.exe" set "BLENDER=%%~fD\blender.exe"
if not defined BLENDER (
 echo Blender not found. Open Blender, import TISBI_College.glb or run OPEN_IN_BLENDER.py in Scripting.
 pause
 exit /b 1
)
"%BLENDER%" --background --python-exit-code 1 --python "%~dp0OPEN_IN_BLENDER.py" -- "%~dp0TISBI_College.glb"
if errorlevel 1 echo Blender conversion failed. You can import the GLB manually.
 pause
