@echo off
rem Perfect World 0.7.2 BETA build 1137: passo 1 de 2. Instala o cliente em pw-2005 (a partir do zip ou dos CDs) na primeira vez,
rem valida todos os arquivos contra a lista SHA-256 e prepara o cliente para o servidor local.
rem Depois use o IniciarServidor.bat (passo 2), que abre o servidor e o jogo.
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
  echo [1/2] Instalando e validando o cliente
  %PY% tools\install_client.py
) else (
  echo [1/2] Validando o cliente ja instalado em pw-2005
  %PY% tools\install_client.py --verify
)
if errorlevel 1 (
  pause
  exit /b 1
)
echo [2/2] Preparando o cliente para o servidor local
%PY% tools\setup_client.py
if errorlevel 1 (
  pause
  exit /b 1
)
echo.
echo Pronto. Agora abra o IniciarServidor.bat: ele inicia o servidor e o jogo.
pause
