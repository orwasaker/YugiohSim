@echo off
cd /d "%~dp0"
setlocal
set "BRIDGE_ARGS=%*"
if "%~1"=="" set "BRIDGE_ARGS=--hotkey"
if exist ".runtime\python-x86\tools\python.exe" (
  ".runtime\python-x86\tools\python.exe" -B medieval_bridge.py %BRIDGE_ARGS%
) else (
  py -3 medieval_bridge.py %BRIDGE_ARGS%
)
pause
