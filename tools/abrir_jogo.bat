@echo off
rem Abre o jogo quando o servidor local (porta 29000) ja estiver escutando; usado pelo IniciarServidor.bat.
rem Nao faz nada se o jogo ja estiver aberto. Com --checar, so confere se o cliente esta instalado e preparado.
setlocal
for %%I in ("%~dp0..") do set "ROOT=%%~fI"
set "EXE=elementclient.exe"
set "FIND=%SystemRoot%\System32\find.exe"
if not exist "%ROOT%\pw-2005\element\%EXE%" (
  echo O cliente 0.7.2 BETA build 1137 ainda nao esta instalado: rode antes o IniciarInstalador.bat.
  exit /b 1
)
if not exist "%ROOT%\pw-2005\element\dbserver.conf.orig" (
  echo O cliente ainda nao foi preparado para o servidor local: rode antes o IniciarInstalador.bat.
  exit /b 1
)
if "%~1"=="--checar" exit /b 0
rem jogo desta pasta ja aberto? (pelo caminho: o cliente da outra versao tem o mesmo nome de executavel)
powershell -NoProfile -Command "if (Get-Process -Name '%EXE:~0,-4%' -ErrorAction SilentlyContinue | Where-Object { $_.Path -like '%ROOT%\pw-2005\*' }) { exit 0 } else { exit 1 }"
if not errorlevel 1 (
  echo O jogo ja esta aberto.
  exit /b 0
)
rem espera o servidor abrir a porta (ate 60 s); "ping" faz a pausa de 1 s mesmo sem console proprio,
rem onde o "timeout" do Windows falha na hora
set /a N=0
:espera
netstat -an | "%FIND%" "127.0.0.1:29000" | "%FIND%" "LISTENING" >nul
if not errorlevel 1 goto abre
set /a N+=1
if %N% geq 60 (
  echo O servidor nao abriu a porta 29000 em 60 segundos; o jogo nao foi aberto. Veja a janela do servidor.
  exit /b 1
)
"%SystemRoot%\System32\PING.EXE" -n 2 127.0.0.1 >nul
goto espera
:abre
rem "game:pw" e o argumento que o launcher original passa; sem ele o cliente pede para abrir o Launcher
start "" /d "%ROOT%\pw-2005\element" "%ROOT%\pw-2005\element\%EXE%" game:pw
echo Jogo aberto.
exit /b 0
