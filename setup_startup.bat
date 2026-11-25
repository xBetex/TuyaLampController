@echo off
setlocal
set ROOT=%~dp0
cd /d "%ROOT%"

if not exist ".venv\Scripts\python.exe" (
    echo Ambiente virtual nao encontrado.
    echo Execute setup_venv.bat primeiro.
    pause
    exit /b 1
)

:menu
cls
echo ========================================================
echo   Smart Lamp Controller - Gerenciador de Inicializacao
echo ========================================================
echo.
.venv\Scripts\python.exe smart_lamp_controller\scripts\manage_shortcuts.py --status
echo.
echo   1. Iniciar automaticamente com o Windows (shell:startup)
echo   2. Remover da inicializacao do Windows
echo   3. Criar atalho na Area de Trabalho (Desktop)
echo   0. Voltar
echo.
set /p choice="Escolha uma opcao: "

if "%choice%"=="1" (
    .venv\Scripts\python.exe smart_lamp_controller\scripts\manage_shortcuts.py --add-startup
    pause
    goto menu
)
if "%choice%"=="2" (
    .venv\Scripts\python.exe smart_lamp_controller\scripts\manage_shortcuts.py --remove-startup
    pause
    goto menu
)
if "%choice%"=="3" (
    .venv\Scripts\python.exe smart_lamp_controller\scripts\manage_shortcuts.py --desktop
    pause
    goto menu
)
if "%choice%"=="0" exit /b 0

goto menu
