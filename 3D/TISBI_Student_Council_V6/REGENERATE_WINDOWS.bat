@echo off
setlocal
cd /d "%~dp0"
set "BLENDER="
for /f "delims=" %%B in ('where blender.exe 2^>nul') do if not defined BLENDER set "BLENDER=%%B"
if not defined BLENDER for /d %%D in ("%ProgramFiles%\Blender Foundation\Blender *") do if exist "%%~fD\blender.exe" set "BLENDER=%%~fD\blender.exe"
if not defined BLENDER (
 echo Blender not found. Use Python with numpy: python build_parallel.py --seed 123 --seconds 780 --out Generated
 pause
 exit /b 1
)
set "SEED=%RANDOM%%RANDOM%"
set /p "SEED=Random seed (digits only, Enter for random): "
set "SECONDS=780"
set /p "SECONDS=Duration in seconds (360-1800, default 780): "
set "OUT=%~dp0Generated_%SEED%"
"%BLENDER%" --background --factory-startup --python-exit-code 1 --python "%~dp0build_parallel.py" -- --seed %SEED% --seconds %SECONDS% --out "%OUT%"
if errorlevel 1 (
 echo Generation failed. Your original V6 files are unchanged.
 pause
 exit /b 1
)
"%BLENDER%" --background --factory-startup --python-exit-code 1 --python "%~dp0OPEN_IN_BLENDER.py" -- "%OUT%\college_demo.glb"
if errorlevel 1 echo Import failed. Open generated GLB manually in Blender.
pause
