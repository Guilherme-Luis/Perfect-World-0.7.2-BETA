@echo off
rem Prepara o cliente (so na primeira vez), abre o servidor numa janela propria e depois o jogo.
cd /d "%~dp0"
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
  echo Python 3 nao encontrado. Instale o Python 3.10 ou mais novo: https://www.python.org/downloads/
  pause
  exit /b 1
)
%PY% tools\setup_client.py
if errorlevel 1 (
  pause
  exit /b 1
)
netstat -an | find "127.0.0.1:29000" | find "LISTENING" >nul
if errorlevel 1 (
  start "Servidor PW local" cmd /c ""%~dp0IniciarServidor.bat""
  timeout /t 5 /nobreak >nul
)
start "" /d "%~dp0pw-2005\element" "%~dp0pw-2005\element\elementclient.exe"
