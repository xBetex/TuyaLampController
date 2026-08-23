@echo off
setlocal

set ROOT=%~dp0
cd /d "%ROOT%"

echo ============================================================
echo  Smart Lamp Controller - Update Script
echo ============================================================
echo.

echo [1/3] Pulling latest changes from git...
git pull
echo.

echo [2/3] Activating virtual environment and updating dependencies...
if exist .venv\Scripts\activate.bat (
    call .venv\Scripts\activate.bat
    python -m pip install --upgrade pip
    pip install -r requirements.txt
) else (
    echo [WARNING] Virtual environment not found. Skip updating dependencies.
    echo           Please run setup_venv.bat if you haven't yet.
)
echo.

echo [3/3] Updating configuration files if needed...
python -c "import sys; sys.path.append('.'); from smart_lamp_controller.utils.config import Config; c = Config(); c.save(); print('Config validated and updated with any new default fields.')"
echo.

echo ============================================================
echo  Update complete!
echo ============================================================
echo.
pause
