@echo off
cd /d "%~dp0"
if not exist .venv (
    echo Creating virtual environment with Python 3.12...
    py -3.12 -m venv .venv
)
echo.
echo Installing libraries...
.venv\Scripts\python.exe -m pip install -r requirements.txt && copy /y requirements.txt .venv\requirements.installed >nul
echo.
.venv\Scripts\python.exe --version
echo Setup finished.
if not "%1"=="nopause" pause
