@echo off
cd /d "%~dp0"
setlocal
set "BRIDGE_SCRIPT=medieval_bridge.py"
if "%~1"=="" set "BRIDGE_SCRIPT=medieval_battle_controller.py"
if exist ".runtime\python-x86\tools\python.exe" (
  ".runtime\python-x86\tools\python.exe" -B %BRIDGE_SCRIPT% %*
) else (
  py -3 %BRIDGE_SCRIPT% %*
)
pause
