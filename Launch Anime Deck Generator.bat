@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=%CD%\.runtime\python-x86\tools\python.exe"
if not exist "%PYTHON%" (
    echo The simulator Python runtime is missing. Install it through the normal simulator launcher first.
    pause
    exit /b 1
)
chcp 65001 >nul
set "PYTHONUTF8=1"
"%PYTHON%" -B -u anime_deck_generator.py %*
set "RESULT=%ERRORLEVEL%"
pause
exit /b %RESULT%
