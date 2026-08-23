@echo off
setlocal

set ROOT=%~dp0
cd /d "%ROOT%"

echo ============================================================
echo  Smart Lamp Controller - Virtual Environment Setup
echo ============================================================
echo.

:: Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Please install Python 3.7+ and add it to PATH.
    pause
    exit /b 1
)

echo [1/3] Creating virtual environment in .venv ...
python -m venv .venv
if errorlevel 1 (
    echo [ERROR] Failed to create virtual environment.
    pause
    exit /b 1
)
echo       Done.
echo.

echo [2/3] Activating virtual environment ...
call .venv\Scripts\activate.bat
echo.

echo [3/3] Installing dependencies from requirements.txt ...
pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
    echo [WARNING] Some packages may have failed to install.
    echo           Optional packages (pyaudio, opencv) may require extra system dependencies.
)
echo.

echo ============================================================
echo  Setup complete! Run any of the run_*.bat scripts to start.
echo ============================================================
echo.
pause
