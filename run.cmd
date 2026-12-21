@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 --version >nul 2>&1
    if errorlevel 1 (
        echo Python 3.12 is required to run Ronnie.
        echo Please install Python 3.12 from:
        echo https://www.python.org/downloads/windows/
        echo Then run this script again.
        exit /b 1
    )
    py -3.12 -m venv .venv || exit /b 1
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || exit /b 1
)
".venv\Scripts\python.exe" -m app.main
