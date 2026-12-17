@echo off
REM Gera dist\IPED-WebAPI-Launcher.exe (executavel portatil, um arquivo).
REM Requisito: Python 3.10 ou superior instalado (python.org), com "Add to PATH".
setlocal
cd /d "%~dp0"

if not exist .venv (
    python -m venv .venv || goto :erro
)
call .venv\Scripts\activate.bat || goto :erro
python -m pip install --upgrade pip || goto :erro
pip install -r requirements-dev.txt || goto :erro

echo.
echo === Testes ===
set QT_QPA_PLATFORM=offscreen
python -m pytest -q || goto :erro
set QT_QPA_PLATFORM=

echo.
echo === Gerando o .exe ===
pyinstaller --noconfirm --clean --onefile --windowed ^
    --name IPED-WebAPI-Launcher ^
    --icon assets\icon.ico ^
    --paths src ^
    run.py || goto :erro

echo.
echo Pronto: dist\IPED-WebAPI-Launcher.exe
exit /b 0

:erro
echo.
echo ERRO: o build falhou. Veja as mensagens acima.
exit /b 1
