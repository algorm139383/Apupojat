# =====================================================================
# apupojat-vault — Windows-asennus (aja KERRAN PowerShellissa)
#
#   cd C:\Users\alert\Desktop\apupojat-vault\windows
#   powershell -ExecutionPolicy Bypass -File .\setup.ps1
#
# Tekee:
#   1. Luo lokikansion (apupojat-logs)
#   2. Asentaa backendin riippuvuudet (py -m pip install)
#   3. Rekisteroi 2 paivittaista Task Scheduler -taskia:
#        20:55  run_logger.bat   (lukee Claude Code -sessiot)
#        21:00  generate.bat     (pakottaa paivayhteenvedon)
#   4. Tekee Startup-pikakuvakkeen start.bat:iin (palvelu nousee boottauksessa)
#   5. Tulostaa Tailscale-IP:n appia varten
#
# Vaihtoehto kohdalle 4: vakaampi NSSM-palvelu -> windows\install_service_nssm.ps1
# =====================================================================

$ErrorActionPreference = "Stop"

# --- Polut (johdetaan taman skriptin sijainnista) ---
$VaultRoot = Split-Path -Parent $PSScriptRoot          # ...\apupojat-vault
$Backend   = Join-Path $VaultRoot "backend"
$LogsDir   = Join-Path ([Environment]::GetFolderPath("Desktop")) "apupojat-logs"

$StartBat   = Join-Path $Backend "start.bat"
$LoggerBat  = Join-Path $Backend "run_logger.bat"
$GenerateBat= Join-Path $Backend "generate.bat"

Write-Host "VaultRoot : $VaultRoot"
Write-Host "Backend   : $Backend"
Write-Host "LogsDir   : $LogsDir"
Write-Host ""

# --- 1. Lokikansio ---
New-Item -ItemType Directory -Force -Path $LogsDir | Out-Null
Write-Host "[1/5] Lokikansio OK: $LogsDir"

# --- 2. Riippuvuudet ---
Write-Host "[2/5] Asennetaan riippuvuudet (py -m pip install)..."
Push-Location $Backend
& py -m pip install -r (Join-Path $Backend "requirements.txt")
Pop-Location
Write-Host "      Riippuvuudet OK"

# --- 3. Paivittaiset taskit ---
Write-Host "[3/5] Rekisteroidaan Task Scheduler -taskit..."

# run_logger 20:55
& schtasks /Create /F /SC DAILY /ST 20:55 /TN "Apupojat-Logger" /TR "`"$LoggerBat`""
# generate 21:00
& schtasks /Create /F /SC DAILY /ST 21:00 /TN "Apupojat-Generate" /TR "`"$GenerateBat`""
Write-Host "      Taskit OK: Apupojat-Logger (20:55), Apupojat-Generate (21:00)"

# --- 4. Startup-pikakuvake start.bat:iin ---
Write-Host "[4/5] Luodaan Startup-pikakuvake (palvelu nousee kirjautumisessa)..."
$StartupDir = [Environment]::GetFolderPath("Startup")
$Shortcut   = Join-Path $StartupDir "apupojat-vault.lnk"
$ws = New-Object -ComObject WScript.Shell
$sc = $ws.CreateShortcut($Shortcut)
$sc.TargetPath       = $StartBat
$sc.WorkingDirectory = $Backend
$sc.WindowStyle      = 7   # minimoituna
$sc.Description       = "apupojat-vault FastAPI (port 4040)"
$sc.Save()
Write-Host "      Pikakuvake OK: $Shortcut"
Write-Host "      (Vakaampi vaihtoehto: windows\install_service_nssm.ps1)"

# --- 5. Tailscale-IP ---
Write-Host "[5/5] Tailscale-IP (anna tama Masalle iOS-appin API_BASE:ksi):"
try {
    $ip = (& tailscale ip -4) 2>$null
    if ($ip) { Write-Host "      http://$($ip):4040" } else { Write-Host "      (tailscale-komento ei palauttanut IP:ta — aja: tailscale ip -4)" }
} catch {
    Write-Host "      (tailscale ei loytynyt PATH:sta — aja erikseen: tailscale ip -4)"
}

Write-Host ""
Write-Host "VALMIS. Kaynnista palvelu nyt kasin:  $StartBat"
Write-Host "Testaa:  curl http://localhost:4040/health"
