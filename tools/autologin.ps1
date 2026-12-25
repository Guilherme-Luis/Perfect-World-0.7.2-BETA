# Dev helper: start the client and log in automatically (window mode 1024x768 assumed).
param([string]$user = "teste", [string]$pass = "teste", [string]$shot = "$env:TEMP\pw_login.png")
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $PSScriptRoot "venv\Scripts\python.exe"
$u = Join-Path $PSScriptRoot "uinput.py"
Get-Process elementclient -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 1
Start-Process -FilePath "$root\pw-2005\element\elementclient.exe" -ArgumentList "game:pw" -WorkingDirectory "$root\pw-2005\element"
Start-Sleep 14
& $py $u click 512 542          # dismiss notice (OK)
Start-Sleep 2
if (-not (Test-Path "$root\pw-2005\element\userdata\currentserver.ini")) {
  & $py $u click 512 215        # pick first server
  & $py $u click 462 587        # select
  Start-Sleep 2
}
& $py $u click 555 366; & $py $u type $user
& $py $u click 555 397; & $py $u type $pass
& $py $u click 510 434          # enter game
Start-Sleep 5
& (Join-Path $PSScriptRoot "screen.ps1") $shot | Out-Null
