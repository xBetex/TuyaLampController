@echo off
setlocal
set ROOT=%~dp0
cd /d "%ROOT%"

if not exist ".venv\Scripts\pythonw.exe" (
    echo Ambiente virtual nao encontrado.
    echo Execute setup_venv.bat primeiro.
    pause
    exit /b 1
)

start "" ".venv\Scripts\pythonw.exe" "smart_lamp_controller\main_tray.py"
exit /b 0
