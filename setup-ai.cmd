@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run start.cmd once to install the dependencies first.
  exit /b 1
)
".venv\Scripts\python.exe" -m scripts.setup_ai
exit /b %errorlevel%
