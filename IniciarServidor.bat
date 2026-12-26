@echo off
rem Perfect World 0.7.2 BETA build 1137: passo 2 de 2. Inicia o servidor local (porta 29000) e abre o jogo quando o
rem servidor estiver pronto. Se o servidor ja estiver rodando, so abre o jogo. Use -v para registrar cada pacote.
rem O cliente precisa ter sido instalado e preparado pelo IniciarInstalador.bat (passo 1).
title Servidor PW local
netstat -an | "%SystemRoot%\System32\find.exe" "127.0.0.1:29000" | "%SystemRoot%\System32\find.exe" "LISTENING" >nul
if not errorlevel 1 (
  echo O servidor ja esta rodando em outra janela.
  call "%~dp0tools\abrir_jogo.bat"
  "%SystemRoot%\System32\timeout.exe" /t 5 >nul
  exit /b
)
call "%~dp0tools\abrir_jogo.bat" --checar
if errorlevel 1 (
  pause
  exit /b 1
)
rem o jogo e aberto em segundo plano, quando este servidor abrir a porta (tools\abrir_jogo.bat espera por ela)
start "" /b cmd /c ""%~dp0tools\abrir_jogo.bat""
cd /d "%~dp0server"
rem escolhe o Python uma vez so: "py ... || python ..." abria um segundo servidor quando o primeiro terminava com erro
set "PY="
if exist "%~dp0tools\venv\Scripts\python.exe" set PY="%~dp0tools\venv\Scripts\python.exe"
if not defined PY where py >nul 2>nul && set "PY=py -3"
if not defined PY set "PY=python"
%PY% -m pwserver.main %*
if errorlevel 1 pause
