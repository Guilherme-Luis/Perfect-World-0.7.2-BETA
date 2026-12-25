@echo off
rem Servidor local do Perfect World (beta 2005, cliente 0.7.2 build 1137). Use -v para registrar cada pacote.
title Servidor PW local
netstat -an | find "127.0.0.1:29000" | find "LISTENING" >nul
if not errorlevel 1 (
  echo O servidor ja esta rodando em outra janela.
  timeout /t 5 >nul
  exit /b
)
cd /d "%~dp0server"
if exist "%~dp0tools\venv\Scripts\python.exe" (
  "%~dp0tools\venv\Scripts\python.exe" -m pwserver.main %*
) else (
  where py >nul 2>nul && (py -3 -m pwserver.main %*) || (python -m pwserver.main %*)
)
if errorlevel 1 pause
