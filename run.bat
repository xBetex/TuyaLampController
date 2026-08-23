@echo off
setlocal
set ROOT=%~dp0
cd /d "%ROOT%"

if not exist ".venv\Scripts\activate.bat" (
    echo Ambiente virtual nao encontrado.
    echo Execute setup_venv.bat primeiro.
    pause
    exit /b 1
)
call .venv\Scripts\activate.bat

:menu
cls
echo ============================================
echo   Smart Lamp Controller
echo ============================================
echo.
echo   1. Iniciar o controlador (GUI principal)
echo   2. Screen Color Analyzer (tuning de ambilight)
echo   3. Parear um novo dispositivo
echo   4. Tinytuya wizard (obter local_key via cloud)
echo   5. Diagnostico de rede
echo   6. Rodar testes
echo   7. Build do executavel (.exe)
echo   0. Sair
echo.
set /p choice="Escolha uma opcao: "

if "%choice%"=="1" (python smart_lamp_controller\main.py & goto end)
if "%choice%"=="2" (python screen_color_analyzer.py & goto end)
if "%choice%"=="3" (python smart_lamp_controller\scripts\pair_lamp.py & goto end)
if "%choice%"=="4" (python -m tinytuya wizard & goto end)
if "%choice%"=="5" (python smart_lamp_controller\scripts\network_diagnostic.py & goto end)
if "%choice%"=="6" (python -m pytest smart_lamp_controller\tests\ -v & goto end)
if "%choice%"=="7" (python smart_lamp_controller\scripts\build.py & goto end)
if "%choice%"=="0" exit /b 0

echo.
echo Opcao invalida.
pause
goto menu

:end
pause
