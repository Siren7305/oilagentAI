[CmdletBinding()]
param(
    [switch]$DryRun,
    [switch]$Resume,
    [switch]$SkipDockerInstall,
    [switch]$NoOpen
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$DeployDirectory = Join-Path $ProjectRoot "deploy"
$ComposeFile = Join-Path $DeployDirectory "compose.oneclick.yml"
$ExampleEnvFile = Join-Path $DeployDirectory ".env.oneclick.example"
$EnvFile = Join-Path $DeployDirectory ".env.oneclick"
$BootstrapFile = Join-Path $ProjectRoot "installer\n8n\bootstrap.mjs"
$AccessFile = Join-Path $PSScriptRoot "LOCAL-ACCESS.txt"
$LogDirectory = Join-Path $PSScriptRoot "logs"
$ProjectName = "oil-agent-one-click"
$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)

function Write-Stage {
    param([Parameter(Mandatory = $true)][string]$Message)
    Write-Host ""
    Write-Host ("=== {0} ===" -f $Message) -ForegroundColor Cyan
}

function Write-Info {
    param([Parameter(Mandatory = $true)][string]$Message)
    Write-Host ("[OK] {0}" -f $Message) -ForegroundColor Green
}

function Write-WarningMessage {
    param([Parameter(Mandatory = $true)][string]$Message)
    Write-Host ("[CANH BAO] {0}" -f $Message) -ForegroundColor Yellow
}

function Test-IsAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Start-ElevatedCopy {
    $argumentLine = "-NoLogo -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`""
    if ($Resume) { $argumentLine += " -Resume" }
    if ($SkipDockerInstall) { $argumentLine += " -SkipDockerInstall" }
    if ($NoOpen) { $argumentLine += " -NoOpen" }
    $process = Start-Process -FilePath "powershell.exe" -Verb RunAs -ArgumentList $argumentLine -Wait -PassThru
    return $process.ExitCode
}

function New-RandomHex {
    param([ValidateRange(16, 128)][int]$ByteCount = 32)
    $bytes = New-Object byte[] $ByteCount
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $rng.GetBytes($bytes)
    }
    finally {
        $rng.Dispose()
    }
    return (($bytes | ForEach-Object { $_.ToString("x2") }) -join "")
}

function Protect-LocalFile {
    param([Parameter(Mandatory = $true)][string]$Path)
    try {
        $identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
        & icacls.exe $Path /inheritance:r /grant:r "${identity}:(F)" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "icacls returned $LASTEXITCODE" }
    }
    catch {
        Write-WarningMessage "Khong dat duoc ACL rieng cho $Path. Khong chia se tep nay."
    }
}

function Read-EnvFile {
    param([Parameter(Mandatory = $true)][string]$Path)
    $result = [ordered]@{}
    if (-not (Test-Path -LiteralPath $Path)) { return $result }
    foreach ($line in [IO.File]::ReadAllLines($Path)) {
        if ($line -match '^\s*#' -or $line -notmatch '=') { continue }
        $separator = $line.IndexOf('=')
        if ($separator -le 0) { continue }
        $name = $line.Substring(0, $separator).Trim()
        $value = $line.Substring($separator + 1)
        if ($name) { $result[$name] = $value }
    }
    return $result
}

function Set-EnvValue {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Name,
        [AllowEmptyString()][string]$Value
    )
    $lines = New-Object System.Collections.Generic.List[string]
    $found = $false
    foreach ($line in [IO.File]::ReadAllLines($Path)) {
        if ($line -match ("^{0}=" -f [Regex]::Escape($Name))) {
            $lines.Add("$Name=$Value")
            $found = $true
        }
        else {
            $lines.Add($line)
        }
    }
    if (-not $found) { $lines.Add("$Name=$Value") }
    [IO.File]::WriteAllLines($Path, $lines, $Utf8NoBom)
    Protect-LocalFile -Path $Path
}

function Test-PortAvailable {
    param([ValidateRange(1024, 65535)][int]$Port)
    $listener = $null
    try {
        $listener = New-Object Net.Sockets.TcpListener([Net.IPAddress]::Loopback, $Port)
        $listener.Start()
        return $true
    }
    catch {
        return $false
    }
    finally {
        if ($null -ne $listener) { $listener.Stop() }
    }
}

function Get-AvailablePort {
    param([ValidateRange(1024, 65515)][int]$PreferredPort)
    foreach ($candidate in $PreferredPort..($PreferredPort + 20)) {
        if (Test-PortAvailable -Port $candidate) { return $candidate }
    }
    throw "Khong tim thay cong trong tu $PreferredPort den $($PreferredPort + 20)."
}

function Initialize-LocalConfiguration {
    if (Test-Path -LiteralPath $EnvFile) {
        Protect-LocalFile -Path $EnvFile
        return Read-EnvFile -Path $EnvFile
    }

    Write-Stage "Tao cau hinh cuc bo"
    $oilPort = Get-AvailablePort -PreferredPort 8510
    $n8nPort = Get-AvailablePort -PreferredPort 5678
    if ($oilPort -eq $n8nPort) { $n8nPort = Get-AvailablePort -PreferredPort ($n8nPort + 1) }

    $ownerPassword = "Oil!" + (New-RandomHex -ByteCount 18)
    $lines = @(
        "# Generated locally by CAI-DAT-OIL-AGENT.bat. Never send or commit this file.",
        "OIL_ONECLICK_ENV_FILE=.env.oneclick",
        "OIL_ENVIRONMENT=production",
        "OIL_BIND_HOST=127.0.0.1",
        "OIL_HTTP_PORT=$oilPort",
        "OIL_POSTGRES_DB=oil_agent",
        "OIL_POSTGRES_USER=oil_agent",
        "OIL_DB_PASSWORD=$(New-RandomHex -ByteCount 32)",
        "OIL_INTERNAL_API_TOKEN=$(New-RandomHex -ByteCount 32)",
        "OIL_EIA_API_KEY=",
        "OIL_EIA_START_DATE=2010-01-01",
        "OIL_BASIC_AUTH_USER=",
        "OIL_BASIC_AUTH_PASSWORD=",
        "OIL_N8N_REPLAY_WEBHOOK_URL=http://n8n:5678/webhook/oil-agent-replay",
        "OIL_N8N_CHAT_WEBHOOK_URL=http://n8n:5678/webhook/oil-agent-gemini",
        "OIL_N8N_GEMINI_CHAT_WEBHOOK_URL=http://n8n:5678/webhook/oil-agent-gemini",
        "OIL_N8N_OPENAI_CHAT_WEBHOOK_URL=http://n8n:5678/webhook/oil-agent-openai",
        "OIL_N8N_GROQ_CHAT_WEBHOOK_URL=http://n8n:5678/webhook/oil-agent-groq",
        "OIL_N8N_WEBHOOK_TOKEN=$(New-RandomHex -ByteCount 32)",
        "OIL_N8N_API_URL=http://n8n:5678/api/v1",
        "OIL_N8N_API_KEY=",
        "OIL_GEMINI_CREDENTIAL_ID=REPLACE_GEMINI_CREDENTIAL",
        "OIL_GEMINI_MODEL_NAME=models/gemini-3.6-flash",
        "OIL_GEMINI_BOOTSTRAP_API_KEY=PENDING_UI_CONFIGURATION",
        "OIL_OPENAI_CREDENTIAL_ID=REPLACE_OPENAI_CREDENTIAL",
        "OIL_OPENAI_MODEL_NAME=gpt-4.1-mini",
        "OIL_OPENAI_BOOTSTRAP_API_KEY=PENDING_UI_CONFIGURATION",
        "OIL_GROQ_CREDENTIAL_ID=REPLACE_GROQ_CREDENTIAL",
        "OIL_GROQ_MODEL_NAME=openai/gpt-oss-120b",
        "OIL_GROQ_BOOTSTRAP_API_KEY=PENDING_UI_CONFIGURATION",
        "OIL_CHAT_RATE_LIMIT_PER_MINUTE=10",
        "OIL_CHAT_TIMEOUT_SECONDS=25",
        "OIL_HTTP_TIMEOUT_SECONDS=30",
        "OIL_LOG_LEVEL=INFO",
        "OIL_WORKBENCH_MAX_UPLOAD_BYTES=10485760",
        "OIL_WORKBENCH_MAX_ROWS=50000",
        "OIL_CPU_THREADS=2",
        "OIL_APP_IMAGE=oil-agent:one-click",
        "N8N_IMAGE=n8nio/n8n:2.27.5",
        "N8N_HTTP_PORT=$n8nPort",
        "N8N_POSTGRES_DB=n8n",
        "N8N_POSTGRES_USER=n8n",
        "N8N_DB_PASSWORD=$(New-RandomHex -ByteCount 32)",
        "N8N_ENCRYPTION_KEY=$(New-RandomHex -ByteCount 32)",
        "N8N_USER_MANAGEMENT_JWT_SECRET=$(New-RandomHex -ByteCount 32)",
        "N8N_OWNER_EMAIL=admin@oil-agent.local",
        "N8N_OWNER_FIRST_NAME=Oil",
        "N8N_OWNER_LAST_NAME=Agent",
        "N8N_OWNER_PASSWORD=$ownerPassword"
    )
    [IO.File]::WriteAllLines($EnvFile, $lines, $Utf8NoBom)
    Protect-LocalFile -Path $EnvFile
    Write-Info "Da tao token va mat khau ngau nhien tren chinh may nay."
    return Read-EnvFile -Path $EnvFile
}

function Assert-RequiredFiles {
    $required = @(
        $ComposeFile,
        $ExampleEnvFile,
        $BootstrapFile,
        (Join-Path $ProjectRoot "deploy\Dockerfile"),
        (Join-Path $ProjectRoot "n8n-workflows\historical-rolling-replay.json"),
        (Join-Path $ProjectRoot "n8n-workflows\daily-live-forecast.json"),
        (Join-Path $ProjectRoot "n8n-workflows\gemini-dashboard-assistant.json"),
        (Join-Path $ProjectRoot "n8n-workflows\openai-dashboard-assistant.json"),
        (Join-Path $ProjectRoot "n8n-workflows\groq-dashboard-assistant.json")
    )
    foreach ($file in $required) {
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
            throw "Thieu tep bat buoc: $file"
        }
    }
}

function Assert-WorkflowSources {
    $expected = [ordered]@{
        "historical-rolling-replay.json" = "Oil Agent | Historical Rolling Replay"
        "daily-live-forecast.json" = "Oil Agent | Daily Live Forecast"
        "gemini-dashboard-assistant.json" = "Oil Agent | Gemini Dashboard Assistant"
        "openai-dashboard-assistant.json" = "Oil Agent | OpenAI Dashboard Assistant"
        "groq-dashboard-assistant.json" = "Oil Agent | Groq Dashboard Assistant"
    }
    foreach ($entry in $expected.GetEnumerator()) {
        $path = Join-Path $ProjectRoot ("n8n-workflows\{0}" -f $entry.Key)
        $workflow = Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($workflow.name -ne $entry.Value) { throw "Sai ten workflow trong $($entry.Key)." }
        if ($workflow.active -ne $false) { throw "Workflow nguon phai inactive: $($entry.Key)." }
    }
}

function Invoke-DockerCompose {
    param([Parameter(Mandatory = $true)][string[]]$Arguments)
    $base = @(
        "compose",
        "--project-name", $ProjectName,
        "--env-file", $EnvFile,
        "-f", $ComposeFile
    )
    & docker @base @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "docker compose failed with exit code ${LASTEXITCODE}: $($Arguments -join ' ')"
    }
}

function Test-DockerEngine {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { return $false }
    & docker info --format '{{.ServerVersion}}' 2>$null | Out-Null
    return $LASTEXITCODE -eq 0
}

function Refresh-ProcessPath {
    $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $user = [Environment]::GetEnvironmentVariable("Path", "User")
    $dockerBin = Join-Path $env:ProgramFiles "Docker\Docker\resources\bin"
    $parts = @($machine, $user)
    if (Test-Path -LiteralPath $dockerBin) { $parts += $dockerBin }
    $env:Path = ($parts | Where-Object { $_ }) -join ";"
}

function Find-Winget {
    $command = Get-Command winget.exe -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    $candidate = Join-Path $env:LOCALAPPDATA "Microsoft\WindowsApps\winget.exe"
    if (Test-Path -LiteralPath $candidate) { return $candidate }
    return $null
}

function Enable-DockerWindowsFeatures {
    $restartNeeded = $false
    foreach ($featureName in @("Microsoft-Windows-Subsystem-Linux", "VirtualMachinePlatform")) {
        $feature = Get-WindowsOptionalFeature -Online -FeatureName $featureName
        if ($feature.State -ne "Enabled") {
            Write-Host "Dang bat Windows feature: $featureName"
            $result = Enable-WindowsOptionalFeature -Online -FeatureName $featureName -All -NoRestart
            if ($result.RestartNeeded) { $restartNeeded = $true }
        }
    }
    return $restartNeeded
}

function Wait-DockerEngine {
    param([ValidateRange(60, 1800)][int]$TimeoutSeconds = 900)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    $attempt = 0
    while ((Get-Date) -lt $deadline) {
        if (Test-DockerEngine) { return }
        $attempt++
        if (($attempt % 6) -eq 0) { Write-Host "Van dang cho Docker Engine khoi dong..." }
        Start-Sleep -Seconds 5
    }
    throw "Docker Engine khong san sang sau $TimeoutSeconds giay. Hay mo Docker Desktop va chay lai file BAT."
}

function Ensure-Docker {
    if (Test-DockerEngine) {
        Write-Info "Docker Engine dang hoat dong."
        return $false
    }
    if ($SkipDockerInstall) {
        throw "Docker Engine chua chay va -SkipDockerInstall da duoc chon."
    }

    Write-Stage "Cai Docker Desktop va WSL 2 neu con thieu"
    $restartNeeded = Enable-DockerWindowsFeatures
    $dockerDesktop = Join-Path $env:ProgramFiles "Docker\Docker\Docker Desktop.exe"

    if (-not (Test-Path -LiteralPath $dockerDesktop)) {
        $winget = Find-Winget
        if (-not $winget) {
            Start-Process "ms-windows-store://pdp/?productid=9NBLGGH4NNS1"
            throw "May chua co winget. Microsoft Store da mo trang App Installer; cai xong roi chay lai file BAT."
        }
        Write-Host "Dang cai Docker Desktop bang winget. Qua trinh nay co the mat vai phut..."
        & $winget install --exact --id Docker.DockerDesktop --accept-package-agreements --accept-source-agreements --silent --disable-interactivity
        $wingetExit = $LASTEXITCODE
        Refresh-ProcessPath
        if (-not (Test-Path -LiteralPath $dockerDesktop)) {
            throw "winget khong cai duoc Docker Desktop (exit $wingetExit)."
        }
        Write-Info "Docker Desktop da duoc cai."
    }

    if (Get-Command wsl.exe -ErrorAction SilentlyContinue) {
        & wsl.exe --update --web-download 2>$null
        if ($LASTEXITCODE -ne 0) {
            Write-WarningMessage "Khong cap nhat duoc WSL ngay luc nay; Docker Desktop se kiem tra lai khi khoi dong."
        }
        & wsl.exe --set-default-version 2 2>$null
    }

    if ($restartNeeded) { return $true }

    Write-Host "Dang mo Docker Desktop..."
    Start-Process -FilePath $dockerDesktop
    Wait-DockerEngine
    Write-Info "Docker Engine da san sang."
    return $false
}

function Request-WindowsRestart {
    Write-WarningMessage "Windows can khoi dong lai mot lan de hoan tat WSL 2."
    $answer = Read-Host "Nhap Y de khoi dong lai ngay va tu dong tiep tuc sau khi dang nhap (Y/N)"
    if ($answer -match '^[Yy]$') {
        $runOncePath = "HKCU:\Software\Microsoft\Windows\CurrentVersion\RunOnce"
        $resumeCommand = "powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Resume"
        New-Item -Path $runOncePath -Force | Out-Null
        New-ItemProperty -Path $runOncePath -Name "OilAgentInstallerResume" -Value $resumeCommand -PropertyType String -Force | Out-Null
        Write-Host "May se khoi dong lai sau 10 giay."
        Start-Sleep -Seconds 10
        Restart-Computer -Force
    }
    return 3010
}

function Wait-HttpEndpoint {
    param(
        [Parameter(Mandatory = $true)][string]$Url,
        [ValidateRange(30, 1800)][int]$TimeoutSeconds = 600
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 400) { return $response }
        }
        catch {
            Start-Sleep -Seconds 5
        }
    }
    throw "Khong nhan duoc phan hoi tu $Url sau $TimeoutSeconds giay."
}

function Open-N8nSession {
    param(
        [Parameter(Mandatory = $true)][string]$BaseUrl,
        [Parameter(Mandatory = $true)][System.Collections.IDictionary]$Configuration
    )
    $setupBody = @{
        email = $Configuration["N8N_OWNER_EMAIL"]
        firstName = $Configuration["N8N_OWNER_FIRST_NAME"]
        lastName = $Configuration["N8N_OWNER_LAST_NAME"]
        password = $Configuration["N8N_OWNER_PASSWORD"]
    } | ConvertTo-Json
    $loginBody = @{
        emailOrLdapLoginId = $Configuration["N8N_OWNER_EMAIL"]
        password = $Configuration["N8N_OWNER_PASSWORD"]
    } | ConvertTo-Json
    $deadline = (Get-Date).AddMinutes(2)
    $lastError = "unknown error"
    while ((Get-Date) -lt $deadline) {
        $session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
        try {
            Invoke-RestMethod -Method Post -Uri "$BaseUrl/rest/owner/setup" -ContentType "application/json" -Body $setupBody -WebSession $session -TimeoutSec 30 | Out-Null
            Write-Info "Da tao tai khoan quan tri n8n cuc bo."
            return $session
        }
        catch {
            $lastError = $_.Exception.Message
        }
        try {
            $session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
            Invoke-RestMethod -Method Post -Uri "$BaseUrl/rest/login" -ContentType "application/json" -Body $loginBody -WebSession $session -TimeoutSec 30 | Out-Null
            Write-Info "Da dang nhap tai khoan quan tri n8n hien co."
            return $session
        }
        catch {
            $lastError = $_.Exception.Message
            Start-Sleep -Seconds 5
        }
    }
    throw "Khong the setup/dang nhap n8n sau 2 phut: $lastError"
}

function Ensure-N8nApiKey {
    param(
        [Parameter(Mandatory = $true)][string]$BaseUrl,
        [Parameter(Mandatory = $true)][System.Collections.IDictionary]$Configuration,
        [Parameter(Mandatory = $true)][Microsoft.PowerShell.Commands.WebRequestSession]$Session
    )
    $existing = [string]$Configuration["OIL_N8N_API_KEY"]
    if ($existing -and $existing -notmatch '^EXAMPLE_') {
        Write-Info "Da co n8n API key rieng cho Oil Agent."
        return $existing
    }

    $body = @{
        label = "Oil Agent credential bridge"
        scopes = @("credential:read", "credential:update")
        expiresAt = $null
    } | ConvertTo-Json
    $response = Invoke-RestMethod -Method Post -Uri "$BaseUrl/rest/api-keys" -ContentType "application/json" -Body $body -WebSession $Session -TimeoutSec 30
    $rawApiKey = $null
    if ($response.PSObject.Properties.Name -contains "rawApiKey") { $rawApiKey = $response.rawApiKey }
    if (-not $rawApiKey -and $response.PSObject.Properties.Name -contains "data") {
        if ($response.data.PSObject.Properties.Name -contains "rawApiKey") { $rawApiKey = $response.data.rawApiKey }
    }
    if (-not $rawApiKey) { throw "n8n khong tra ve raw API key khi tao key." }
    Set-EnvValue -Path $EnvFile -Name "OIL_N8N_API_KEY" -Value ([string]$rawApiKey)
    Write-Info "Da tao n8n API key chi co quyen credential:read/update."
    return [string]$rawApiKey
}

function Write-LocalAccessFile {
    param([Parameter(Mandatory = $true)][System.Collections.IDictionary]$Configuration)
    $content = @(
        "OIL AGENT - THONG TIN TRUY CAP CUC BO",
        "Generated: $((Get-Date).ToString('yyyy-MM-dd HH:mm:ss zzz'))",
        "",
        "Oil Agent: http://127.0.0.1:$($Configuration['OIL_HTTP_PORT'])",
        "Oil Agent login: KHONG CO - trang chi bind localhost",
        "",
        "n8n: http://127.0.0.1:$($Configuration['N8N_HTTP_PORT'])",
        "n8n email: $($Configuration['N8N_OWNER_EMAIL'])",
        "n8n password: $($Configuration['N8N_OWNER_PASSWORD'])",
        "",
        "Gemini API key: nhap tren giao dien Oil Agent > Cai dat Gemini.",
        "EIA API key: neu can du lieu EIA tu dong, dien OIL_EIA_API_KEY trong deploy\.env.oneclick roi bam lai file cai dat.",
        "",
        "KHONG GUI tep nay cho nguoi khac."
    )
    [IO.File]::WriteAllLines($AccessFile, $content, $Utf8NoBom)
    Protect-LocalFile -Path $AccessFile
}

function Assert-FreeDiskSpace {
    $rootItem = Get-Item -LiteralPath $ProjectRoot
    $drive = Get-PSDrive -Name $rootItem.PSDrive.Name
    $minimum = 10GB
    if ($drive.Free -lt $minimum) {
        throw "Can it nhat 10 GiB trong de tai image Docker. Hien con $([Math]::Round($drive.Free / 1GB, 1)) GiB."
    }
    Write-Info "Dung luong trong: $([Math]::Round($drive.Free / 1GB, 1)) GiB."
}

function Assert-WindowsPlatform {
    if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
        throw "Bo cai mot lan bam chi ho tro Windows."
    }
    $os = Get-CimInstance Win32_OperatingSystem
    if ([Version]$os.Version -lt [Version]"10.0") {
        throw "Can Windows 10/11 de chay Docker Desktop va WSL 2."
    }
    if ($env:PROCESSOR_ARCHITECTURE -notin @("AMD64", "ARM64")) {
        throw "Kien truc CPU $($env:PROCESSOR_ARCHITECTURE) chua duoc ho tro."
    }
    if (-not (Test-DockerEngine)) {
        try {
            $processors = @(Get-CimInstance Win32_Processor)
            $knownVirtualization = @($processors | Where-Object {
                $_.PSObject.Properties.Name -contains "VirtualizationFirmwareEnabled" -and
                $null -ne $_.VirtualizationFirmwareEnabled
            })
            if ($knownVirtualization.Count -gt 0 -and -not ($knownVirtualization | Where-Object { $_.VirtualizationFirmwareEnabled })) {
                throw "Hardware virtualization dang tat. Hay bat Intel VT-x/AMD-V trong BIOS/UEFI roi chay lai."
            }
        }
        catch {
            if ($_.Exception.Message -match 'Hardware virtualization') { throw }
            Write-WarningMessage "Khong doc duoc trang thai virtualization tu firmware; Docker Desktop se tu kiem tra."
        }
    }
    Write-Info "Windows $($os.Caption) $($os.Version), $($env:PROCESSOR_ARCHITECTURE)."
}

function Invoke-DryRunChecks {
    Write-Stage "Kiem tra dry-run (khong cai dat)"
    Assert-RequiredFiles
    Assert-WorkflowSources
    Write-Info "Nam workflow nguon hop le va dang inactive."

    $node = Get-Command node -ErrorAction SilentlyContinue
    if ($node) {
        & $node.Source --check $BootstrapFile
        if ($LASTEXITCODE -ne 0) { throw "bootstrap.mjs khong hop le." }
        Write-Info "bootstrap.mjs vuot qua node --check."
    }
    else {
        Write-WarningMessage "May khong co Node.js; bo cai that khong can Node.js tren Windows vi script chay trong container n8n."
    }

    if (Get-Command docker -ErrorAction SilentlyContinue) {
        & docker compose --project-name "$ProjectName-dry-run" --env-file $ExampleEnvFile -f $ComposeFile config --quiet
        if ($LASTEXITCODE -ne 0) { throw "compose.oneclick.yml khong hop le." }
        Write-Info "Docker Compose config hop le."
    }
    else {
        Write-WarningMessage "Docker chua co; bo qua compose config. Lan chay that se cai Docker Desktop."
    }
    Write-Info "Dry-run hoan tat, khong container hay Windows feature nao bi thay doi."
}

function Invoke-Main {
    Assert-RequiredFiles
    Assert-WorkflowSources
    if ($DryRun) {
        Invoke-DryRunChecks
        return 0
    }

    Assert-WindowsPlatform
    Assert-FreeDiskSpace
    $configuration = Initialize-LocalConfiguration
    $restartNeeded = Ensure-Docker
    if ($restartNeeded) { return (Request-WindowsRestart) }

    Refresh-ProcessPath
    Wait-DockerEngine

    Write-Stage "Khoi dong PostgreSQL va n8n"
    Invoke-DockerCompose -Arguments @("up", "-d", "n8n-postgres", "n8n")
    $n8nBaseUrl = "http://127.0.0.1:$($configuration['N8N_HTTP_PORT'])"
    Wait-HttpEndpoint -Url "$n8nBaseUrl/healthz/readiness" -TimeoutSeconds 900 | Out-Null
    Write-Info "n8n da san sang."

    Write-Stage "Khoi tao n8n va import workflow"
    $session = Open-N8nSession -BaseUrl $n8nBaseUrl -Configuration $configuration
    Ensure-N8nApiKey -BaseUrl $n8nBaseUrl -Configuration $configuration -Session $session | Out-Null
    $configuration = Read-EnvFile -Path $EnvFile

    Invoke-DockerCompose -Arguments @("--profile", "tools", "run", "--rm", "--no-deps", "n8n-bootstrap")
    Invoke-DockerCompose -Arguments @("restart", "n8n")
    Wait-HttpEndpoint -Url "$n8nBaseUrl/healthz/readiness" -TimeoutSeconds 900 | Out-Null
    Write-Info "Da import va publish 3 workflow Oil Agent."

    Write-Stage "Build va khoi chay Oil Agent"
    Invoke-DockerCompose -Arguments @("up", "-d", "--build", "oil-postgres", "oil-app")
    $appUrl = "http://127.0.0.1:$($configuration['OIL_HTTP_PORT'])"
    Wait-HttpEndpoint -Url "$appUrl/health" -TimeoutSeconds 1200 | Out-Null
    $page = Wait-HttpEndpoint -Url $appUrl -TimeoutSeconds 120
    if ($page.Headers["WWW-Authenticate"]) {
        throw "Oil Agent van dang yeu cau Basic Auth, trai voi cau hinh local."
    }
    Write-Info "Oil Agent healthy va khong co man hinh dang nhap."

    Write-LocalAccessFile -Configuration $configuration
    Write-Host ""
    Write-Host "CAI DAT HOAN TAT" -ForegroundColor Green
    Write-Host "Oil Agent: $appUrl"
    Write-Host "n8n:       $n8nBaseUrl"
    Write-Host "Thong tin n8n nam trong: $AccessFile"
    Write-Host "Gemini key duoc nhap sau tren giao dien Oil Agent; key khong nam trong goi cai dat."
    if (-not $NoOpen) { Start-Process $appUrl }
    return 0
}

if (-not $DryRun -and -not (Test-IsAdministrator)) {
    Write-Host "Bo cai can quyen Administrator de cai Docker Desktop/WSL 2. Dang mo hop thoai UAC..."
    exit (Start-ElevatedCopy)
}

New-Item -ItemType Directory -Path $LogDirectory -Force | Out-Null
$logPath = Join-Path $LogDirectory ("install-{0}.log" -f (Get-Date -Format "yyyyMMdd-HHmmss"))
$transcriptStarted = $false
$exitCode = 1
try {
    Start-Transcript -Path $logPath -Append | Out-Null
    $transcriptStarted = $true
    $exitCode = Invoke-Main
}
catch {
    Write-Host ""
    Write-Host ("[LOI] {0}" -f $_.Exception.Message) -ForegroundColor Red
    Write-Host "Log: $logPath"
    $exitCode = 1
}
finally {
    if ($transcriptStarted) { Stop-Transcript | Out-Null }
}

exit $exitCode
