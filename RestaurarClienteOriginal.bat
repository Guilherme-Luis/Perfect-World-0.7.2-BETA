@echo off
rem Desfaz as alteracoes feitas no cliente (endereco do servidor, lista de servidores e modo janela).
cd /d "%~dp0pw-2005\element"
if exist dbserver.conf.orig copy /y dbserver.conf.orig dbserver.conf >nul
if exist configs.pck.bak copy /y configs.pck.bak configs.pck >nul
if exist userdata\SystemSettings.ini del userdata\SystemSettings.ini
if exist userdata\currentserver.ini del userdata\currentserver.ini
echo Arquivos originais do cliente restaurados.
pause
