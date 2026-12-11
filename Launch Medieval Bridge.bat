@echo off
cd /d "%~dp0"
if exist ".runtime\python-x86\tools\python.exe" (
  ".runtime\python-x86\tools\python.exe" -B medieval_bridge.py %*
) else (
  py -3 medieval_bridge.py %*
)
pause
