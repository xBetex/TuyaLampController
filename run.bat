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
echo ========================================================
echo   Smart Lamp Controller
echo ========================================================
echo.
echo   1. Iniciar o controlador (GUI principal completa)
echo   2. Modo Rapido (janela: branco/cor/efeitos)
echo   3. Modo Bandeja / Taskbar (segundo plano, 0%% CPU, Ctrl+Alt+L)
echo   4. Modo Minimo (so ligar/desligar, branco e cor)
echo   5. Screen Color Analyzer (tuning de ambilight)
echo   6. Parear um novo dispositivo
echo   7. Tinytuya wizard (obter local_key via cloud)
echo   8. Buscar local_key via Cloud API (lampada configurada)
echo   9. Auto-detectar IP da lampada na rede local (scan 6668)
echo   10. Diagnostico de rede
echo   11. Configurar Inicializacao com Windows / Atalhos
echo   12. Rodar testes
echo   13. Build do executavel (.exe)
echo   0. Sair
echo.
set /p choice="Escolha uma opcao: "

if "%choice%"=="1" (python smart_lamp_controller\main.py & goto end)
if "%choice%"=="2" (python smart_lamp_controller\main_fast.py & goto end)
if "%choice%"=="3" (start "" ".venv\Scripts\pythonw.exe" "smart_lamp_controller\main_tray.py" & goto end)
if "%choice%"=="4" (python smart_lamp_controller\main_minimal.py & goto end)
if "%choice%"=="5" (python screen_color_analyzer.py & goto end)
if "%choice%"=="6" (python smart_lamp_controller\scripts\pair_lamp.py & goto end)
if "%choice%"=="7" (python -m tinytuya wizard & goto end)
if "%choice%"=="8" (python smart_lamp_controller\scripts\get_local_key.py & goto end)
if "%choice%"=="9" (python smart_lamp_controller\scripts\scan_lamp_ip.py & goto end)
if "%choice%"=="10" (python smart_lamp_controller\scripts\network_diagnostic.py & goto end)
if "%choice%"=="11" (call setup_startup.bat & goto menu)
if "%choice%"=="12" (python -m pytest smart_lamp_controller\tests\ -v & goto end)
if "%choice%"=="13" (python smart_lamp_controller\scripts\build.py & goto end)
if "%choice%"=="0" exit /b 0

echo.
echo Opcao invalida.
pause
goto menu

:end
pause
