param(
    [string]$HostName = $env:HOST,
    [int]$Port = [int]($env:PORT)
)

$ErrorActionPreference = 'Stop'

# 1) Detectar URL do arquivo gerado pelo servidor
$serverUrl = $null
$serverUrlFile = Join-Path $PSScriptRoot 'server_url.txt'
if (Test-Path $serverUrlFile) {
    $raw = Get-Content $serverUrlFile -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($raw -and $raw.Trim().StartsWith('http')) { $serverUrl = $raw.Trim() }
}

# 2) Fallback para variáveis de ambiente
if (-not $serverUrl) {
    if (-not $HostName) { $HostName = '127.0.0.1' }
    if (-not $Port) { $Port = 5000 }
    $serverUrl = "http://$($HostName):$($Port)"
}

Write-Host "Servidor alvo: $serverUrl"

# 3) Verificar healthz e readyz
function Test-Endpoint($url) {
    try {
        $resp = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 5
        return $resp.StatusCode
    } catch {
        return 0
    }
}

$health = Test-Endpoint "$serverUrl/healthz"
$ready  = Test-Endpoint "$serverUrl/readyz"
Write-Host "healthz: $health; readyz: $ready"

if ($health -ne 200) {
    Write-Warning "healthz não respondeu 200. O servidor pode não estar rodando."
}
if ($ready -ne 200) {
    Write-Warning "readyz não respondeu 200. O banco pode não estar pronto."
}

# 4) Abrir /auth/login
$loginUrl = "$serverUrl/auth/login"
Write-Host "Abrindo: $loginUrl"
Start-Process $loginUrl
