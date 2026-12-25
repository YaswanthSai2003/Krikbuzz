@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run start.cmd in another terminal first.
  exit /b 1
)
".venv\Scripts\python.exe" -m unittest discover -v
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m scripts.release_check --local --base http://127.0.0.1:8000
exit /b %errorlevel%
