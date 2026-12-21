@echo off
title MailVault Viewer - Leitor de E-mails Offline
echo ========================================================
echo         MAILVAULT VIEWER - LEITOR OFFLINE LOCAL
echo ========================================================
echo.
echo Iniciando servidor FastAPI local...
echo O navegador sera aberto automaticamente na porta disponivel.
echo.
echo Pressione Ctrl+C para encerrar o servidor.
echo ========================================================
echo.
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import fastapi" >nul 2>&1
    if not errorlevel 1 (
        ".venv\Scripts\python.exe" main.py
        goto :end
    )
)
python main.py
:end
pause
