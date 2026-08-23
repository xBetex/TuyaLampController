@echo off
:: Use the root-level run.bat instead — this file is kept for backwards compatibility.
set ROOT=%~dp0..
cd /d "%ROOT%"

if not exist ".venv\Scripts\activate.bat" (
    echo [ERROR] Virtual environment not found.
    echo         Run setup_venv.bat (in project root) first.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat
echo Starting Smart Lamp Controller (main GUI) ...
python smart_lamp_controller\main.py
pause
