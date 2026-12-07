@echo off
setlocal
cd /d "%~dp0"
set "BLENDER="
for /f "delims=" %%B in ('where blender.exe 2^>nul') do if not defined BLENDER set "BLENDER=%%B"
if not defined BLENDER for /d %%D in ("%ProgramFiles%\Blender Foundation\Blender *") do if exist "%%~fD\blender.exe" set "BLENDER=%%~fD\blender.exe"
if not defined BLENDER (
 echo Blender not found. Open Blender, then Scripting, OPEN_IN_BLENDER.py, Run Script.
 pause
 exit /b 1
)
set "MODEL=college_demo.glb"
if /i "%~1"=="library" set "MODEL=college_runtime.glb"
if /i "%~1"=="parallel" set "MODEL=college_parallel_tracks.glb"
"%BLENDER%" --background --factory-startup --python-exit-code 1 --python "%~dp0OPEN_IN_BLENDER.py" -- "%~dp0%MODEL%"
if errorlevel 1 echo Conversion failed. Import the GLB manually in Blender.
pause
