@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
python -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 goto launcher
python -m venv .venv
if errorlevel 1 goto fail
goto install
:launcher
py -3 -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 goto fail
py -3 -m venv .venv
if errorlevel 1 goto fail
:install
".venv\Scripts\python.exe" -c "import sys; print(sys.version); sys.exit(sys.version_info < (3,11))"
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip --version >nul 2>&1
if not errorlevel 1 goto dependencies
echo Repairing pip in the virtual environment...
".venv\Scripts\python.exe" -m ensurepip --upgrade
if errorlevel 1 goto fail
:dependencies
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r backend/requirements-extra.txt
if errorlevel 1 goto fail
if exist "frontend\dist\index.html" goto run
echo Building React for the first time. Node.js 22.14 or newer is required for a source build.
call npm --prefix frontend ci
if errorlevel 1 goto fail
call npm --prefix frontend run build
if errorlevel 1 goto fail
:run
echo Open http://127.0.0.1:8000 after the server starts.
".venv\Scripts\python.exe" dev.py
exit /b %errorlevel%
:fail
echo Startup failed. Check the error above and confirm Python 3.11 or newer is installed.
exit /b 1
