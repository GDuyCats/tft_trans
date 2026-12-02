@echo off
cd /d "%~dp0"
.venv\Scripts\python.exe build_game_data.py
pause
