# =====================================================================
# apupojat-vault — NSSM-palvelu (vakain "always-on", auto-restart, ei vaadi login)
#
#   1. Asenna NSSM:  winget install nssm    (tai lataa https://nssm.cc/download)
#   2. Aja PowerShell ADMININA:
#        powershell -ExecutionPolicy Bypass -File .\install_service_nssm.ps1
#
# Tekee Windows-palvelun "apupojat-vault" joka:
#   - ajaa uvicornin portissa 4040
#   - kaynnistyy automaattisesti boottauksessa (ennen kirjautumista)
#   - kaynnistyy uudelleen jos kaatuu
#
# Poisto:  nssm remove apupojat-vault confirm
# =====================================================================

$ErrorActionPreference = "Stop"

$VaultRoot = Split-Path -Parent $PSScriptRoot
$Backend   = Join-Path $VaultRoot "backend"
$LogsDir   = Join-Path ([Environment]::GetFolderPath("Desktop")) "apupojat-logs"
$StateDir  = Join-Path $VaultRoot "state"
$SvcLog    = Join-Path $VaultRoot "service.log"

# TAYTA omalla Anthropic-avaimellasi:
$AnthropicKey = "sk-ant-..."
# Sama token kuin start.bat / iOS-appi:
$ApiToken     = "KmfcfNBkB0GB_lt3uzAue5YsrxqMKMpwKyPQFT1XUOU"

$Py = (Get-Command py -ErrorAction SilentlyContinue).Source
if (-not $Py) { throw "py-launcheria ei loytynyt PATH:sta." }

New-Item -ItemType Directory -Force -Path $LogsDir  | Out-Null
New-Item -ItemType Directory -Force -Path $StateDir | Out-Null

# Poista vanha jos on
& nssm remove apupojat-vault confirm 2>$null

& nssm install apupojat-vault $Py "-m" "uvicorn" "main:app" "--host" "0.0.0.0" "--port" "4040"
& nssm set apupojat-vault AppDirectory $Backend
& nssm set apupojat-vault AppStdout $SvcLog
& nssm set apupojat-vault AppStderr $SvcLog
& nssm set apupojat-vault Start SERVICE_AUTO_START
& nssm set apupojat-vault AppExit Default Restart

# Ymparistomuuttujat (CLAUDE_CONFIG_DIR pinnattu jotta logger lukee alertin sessiot)
$envBlock = @(
  "APUPOJAT_LOGS_DIR=$LogsDir",
  "APUPOJAT_STATE_DIR=$StateDir",
  "APUPOJAT_API_TOKEN=$ApiToken",
  "ANTHROPIC_API_KEY=$AnthropicKey",
  "APUPOJAT_MODEL=claude-opus-4-8",
  "CLAUDE_CONFIG_DIR=C:\Users\alert\.claude"
) -join "`r`n"
& nssm set apupojat-vault AppEnvironmentExtra $envBlock

& nssm start apupojat-vault

Write-Host "Palvelu 'apupojat-vault' asennettu ja kaynnistetty."
Write-Host "Testaa:  curl http://localhost:4040/health"
Write-Host "Logi:    $SvcLog"
