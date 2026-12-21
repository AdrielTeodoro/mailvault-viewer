@echo off
title Compilador MailVault Viewer Desktop com Icone
echo ========================================================
echo      COMPILADOR MAILVAULT VIEWER - BUILD COM ICONE
echo ========================================================
echo.

echo 1. Verificando dependencias (PyInstaller / Pillow)...
python -m pip install pyinstaller pillow --quiet

echo.
echo 2. Verificando/Gerando icone personalizado...
python gerar_icone.py

echo.
echo 3. Limpando builds anteriores...
if exist "dist\MailVaultViewer" rmdir /s /q "dist\MailVaultViewer"
if exist "build" rmdir /s /q "build"

echo.
echo 4. Compilando o executavel com PyInstaller (--onedir e --icon)...
echo    (Aguarde cerca de 1 a 2 minutos...)
echo.
pyinstaller --noconsole --onedir --name "MailVaultViewer" --icon="icone.ico" --add-data "index.html;." --add-data "static;static" --add-data "icone.ico;." main.py

echo.
if exist "dist\MailVaultViewer\MailVaultViewer.exe" (
    echo ========================================================
    echo [SUCESSO] Build concluido com icone personalizado!
    echo Arquivos prontos em: dist\MailVaultViewer\
    echo.
    echo PROXIMO PASSO - GERAR INSTALADOR (Inno Setup):
    echo 1. Abra o programa Inno Setup Compiler.
    echo 2. Abra o arquivo 'installer.iss' deste projeto.
    echo 3. Clique no menu 'Build' -> 'Compile' (ou aperte Ctrl+F9).
    echo O arquivo 'Instalador_MailVaultViewer.exe' sera criado na pasta installer_output\
    echo ========================================================
) else (
    echo [ERRO] A compilacao falhou. Verifique as mensagens de erro acima.
)
echo.
pause
