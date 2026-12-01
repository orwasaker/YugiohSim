@echo off
setlocal
cd /d "%~dp0"
set "APPDATA=%CD%\.runtime\appdata"
set "LOCALAPPDATA=%APPDATA%"
set "PYTHON=%CD%\.runtime\python-x86\tools\python.exe"
if not exist "%PYTHON%" (
    echo The 32-bit simulator Python runtime is missing.
    echo Open the normal simulator workspace and install its runtime first.
    pause
    exit /b 1
)
if "%~1"=="" (
    "%PYTHON%" -B -u ai_simulation.py --interactive
) else (
    "%PYTHON%" -B -u ai_simulation.py %*
)
set "RESULT=%ERRORLEVEL%"
if "%RESULT%"=="0" exit /b 0
echo.
echo Simulation failed with exit code %RESULT%.
pause
exit /b %RESULT%
