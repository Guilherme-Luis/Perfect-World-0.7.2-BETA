@echo off
rem Instala o cliente (a partir do zip ou dos CDs, so na primeira vez), prepara-o, abre o servidor numa
rem janela propria e depois o jogo.
cd /d "%~dp0"
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
  echo Python 3 nao encontrado. Instale o Python 3.10 ou mais novo: https://www.python.org/downloads/
  pause
  exit /b 1
)
if not exist "pw-2005\element\elementclient.exe" (
  %PY% tools\install_client.py
  if errorlevel 1 (
    pause
    exit /b 1
  )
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
rem "game:pw" e o argumento que o launcher original passa; sem ele o cliente pede para abrir o Launcher
start "" /d "%~dp0pw-2005\element" "%~dp0pw-2005\element\elementclient.exe" game:pw
