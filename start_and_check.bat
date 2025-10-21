@echo off
setlocal ENABLEDELAYEDEXPANSION

cd /d %~dp0

REM Garantir venv
if not exist .venv (
  python -m venv .venv
)

REM Instalar dependencias se necessario
if exist requirements.txt (
  call .venv\Scripts\pip.exe install -r requirements.txt --disable-pip-version-check --no-input
)

REM Variaveis de ambiente padrao (permitem override externo)
if "%HOST%"=="" set HOST=127.0.0.1
if "%PORT%"=="" set PORT=5000
if "%FLASK_ENV%"=="" set FLASK_ENV=dev

echo Finalizando instancias antigas do servidor...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='SilentlyContinue'; Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'test_server.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"

echo Limpando logs anteriores...
del /f /q server_log.txt 2>nul
del /f /q server_err.txt 2>nul
del /f /q server_url.txt 2>nul

REM Rodar lint de i18n (modo não-estrito) para alertar sobre strings soltas
powershell -NoProfile -ExecutionPolicy Bypass -Command ".\.venv\Scripts\python.exe scripts/i18n_lint.py" >nul 2>nul

echo Iniciando servidor (oculto) em http://%HOST%:%PORT% ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$env:STRIPE_API_KEY='%STRIPE_API_KEY%'; $env:STRIPE_PRICE_ID='%STRIPE_PRICE_ID%'; $env:STRIPE_WEBHOOK_SECRET='%STRIPE_WEBHOOK_SECRET%'; Start-Process -FilePath .\\.venv\\Scripts\\python.exe -ArgumentList 'test_server.py' -WindowStyle Hidden -RedirectStandardOutput server_log.txt -RedirectStandardError server_err.txt -WorkingDirectory (Get-Location).Path"

REM Aguardar readiness via /healthz por ate 30s
REM Descobrir URL real (porta pode variar). Aguardar criacao de server_url.txt por ate 10s
set SERVER_URL=http://%HOST%:%PORT%
for /L %%I in (1,1,10) do (
  if exist server_url.txt (
    for /f "usebackq delims=" %%A in (server_url.txt) do set SERVER_URL=%%A
    goto :GOT_URL
  )
  timeout /t 1 >nul
)
:GOT_URL
set READY_URL=%SERVER_URL%/healthz
echo Verificando readiness via PowerShell helper...
powershell -NoProfile -ExecutionPolicy Bypass -File "check.ps1" -HostName %HOST% -Port %PORT%

exit /b 0


