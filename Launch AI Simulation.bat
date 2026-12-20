@echo off
setlocal
cd /d "%~dp0"
set "APPDATA=%CD%\.runtime\appdata"
set "LOCALAPPDATA=%APPDATA%"
set "PYTHON=%CD%\.runtime\python-x86\tools\python.exe"
if not exist "%PYTHON%" (
    echo The 32-bit simulator Python runtime is missing.
    pause
    exit /b 1
)
if "%~1"=="" (
    powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0AI Tester.ps1"
) else (
    "%PYTHON%" -B -u ai_simulation.py %*
)
set "RESULT=%ERRORLEVEL%"
if "%RESULT%"=="0" exit /b 0
pause
exit /b %RESULT%
