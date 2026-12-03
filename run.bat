@echo off
cd /d "%~dp0"
rem First run, or requirements.txt changed since the last install: install the libraries
fc /b requirements.txt .venv\requirements.installed >nul 2>&1 || call setup.bat nopause
.venv\Scripts\python.exe overlay_app.py
pause
