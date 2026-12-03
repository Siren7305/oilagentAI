[CmdletBinding()]
param(
    [string]$EnvFile = "",
    [switch]$RequireRunning
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$deployDir = Split-Path -Parent $PSScriptRoot
$composeFile = Join-Path $deployDir "compose.customer.yml"
if ([string]::IsNullOrWhiteSpace($EnvFile)) {
    $EnvFile = Join-Path $deployDir ".env.customer"
} elseif (-not [System.IO.Path]::IsPathRooted($EnvFile)) {
    $EnvFile = Join-Path (Get-Location) $EnvFile
}

function Write-Check([string]$Message) {
    Write-Host "[OK] $Message" -ForegroundColor Green
}

function Fail([string]$Message) {
    Write-Host "[LOI] $Message" -ForegroundColor Red
    exit 1
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Fail "Khong tim thay Docker trong PATH."
}

if (-not (Test-Path -LiteralPath $composeFile -PathType Leaf)) {
    Fail "Khong tim thay $composeFile"
}

if (-not (Test-Path -LiteralPath $EnvFile -PathType Leaf)) {
    Fail "Chua co $EnvFile. Hay sao chep .env.customer.example thanh .env.customer."
}

$env:OIL_CUSTOMER_ENV_FILE = $EnvFile

& docker compose version | Out-Null
if ($LASTEXITCODE -ne 0) { Fail "Docker Compose plugin khong san sang." }
Write-Check "Docker Compose san sang"

$envText = Get-Content -LiteralPath $EnvFile -Raw
if ($envText -match "REPLACE_WITH_|CHANGE_ME") {
    Fail "Tep moi truong van con placeholder. Hay tao mat khau/token rieng truoc khi kiem tra."
}

& docker compose --env-file $EnvFile -f $composeFile config --quiet
if ($LASTEXITCODE -ne 0) { Fail "Compose config khong hop le." }
Write-Check "Compose config hop le"

& docker info --format "{{.ServerVersion}}" | Out-Null
if ($LASTEXITCODE -ne 0) { Fail "Docker daemon khong phan hoi." }
Write-Check "Docker daemon dang hoat dong"

$running = @(& docker compose --env-file $EnvFile -f $composeFile ps --status running --services)
$appRunning = $running -contains "app"
$dbRunning = $running -contains "postgres"

if (-not ($appRunning -and $dbRunning)) {
    if ($RequireRunning) {
        Fail "app/postgres chua cung o trang thai running. Chay docker compose up -d truoc."
    }
    Write-Warning "Kiem tra cau hinh dat; bo qua health runtime vi app/postgres chua chay. Dung -RequireRunning de bat buoc kiem tra live."
    exit 0
}

& docker compose --env-file $EnvFile -f $composeFile exec -T postgres sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"' | Out-Null
if ($LASTEXITCODE -ne 0) { Fail "PostgreSQL chua ready." }
Write-Check "PostgreSQL ready"

$envMap = @{}
Get-Content -LiteralPath $EnvFile | ForEach-Object {
    if ($_ -match '^\s*([^#=\s]+)=(.*)$') {
        $envMap[$matches[1]] = $matches[2].Trim()
    }
}
$bindHost = if ($envMap.ContainsKey("OIL_BIND_HOST")) { $envMap["OIL_BIND_HOST"] } else { "127.0.0.1" }
$port = if ($envMap.ContainsKey("OIL_HTTP_PORT")) { $envMap["OIL_HTTP_PORT"] } else { "8510" }
if ($bindHost -eq "0.0.0.0") { $bindHost = "127.0.0.1" }
$health = Invoke-RestMethod -Uri "http://${bindHost}:${port}/health" -TimeoutSec 10
if ($health.status -ne "ok" -or $health.database -ne "ok") {
    Fail "Health endpoint khong tra ve status/database=ok."
}
Write-Check "Ung dung va ket noi database healthy"

Write-Host "Xac minh goi customer hoan tat."
