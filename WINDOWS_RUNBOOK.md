# apupojat-vault — Windows-asennus (runbook)

Tama on koneella ajettava ohje. Backend on jo korjattu ja testattu (ks. alla
"Mita korjattiin"). Token on generoitu ja asetettu valmiiksi.

## Pikapolku (suositus)

```
:: 1. Hae korjattu koodi (taman repon branchista) tai pura zip tanne:
::    C:\Users\alert\Desktop\apupojat-vault

:: 2. Aja asennus kerran (luo lokikansion, asentaa riippuvuudet,
::    rekisteroi illan taskit 20:55/21:00, tekee startup-pikakuvakkeen):
cd C:\Users\alert\Desktop\apupojat-vault\windows
powershell -ExecutionPolicy Bypass -File .\setup.ps1

:: 3. Tayta ANTHROPIC_API_KEY tiedostoon backend\start.bat (rivi set ANTHROPIC_API_KEY=...)

:: 4. Kaynnista palvelu:
cd C:\Users\alert\Desktop\apupojat-vault\backend
start.bat

:: 5. Testaa toisessa ikkunassa:
curl http://localhost:4040/health        :: -> {"status":"ok",...}

:: 6. Tailscale-IP appia varten:
tailscale ip -4
```

## Token (jaettu salaisuus backend <-> iOS-appi)

```
KmfcfNBkB0GB_lt3uzAue5YsrxqMKMpwKyPQFT1XUOU
```

Tama on jo asetettu tiedostoihin `backend\start.bat`, `backend\generate.bat` ja
`windows\install_service_nssm.ps1`. Sama arvo menee iOS-appin `App.js` ->
`API_TOKEN`. Jos haluat vaihtaa, generoi uusi:
`py -c "import secrets;print(secrets.token_urlsafe(32))"` ja paivita kaikki kolme.

## Pysyvyys: 2 vaihtoehtoa

- **Startup-pikakuvake** (setup.ps1 tekee taman): kevyt, ei lisaasennuksia,
  nousee kun alert kirjautuu. Riittaa always-on desktopille.
- **NSSM-palvelu** (vakain): auto-restart kaatuessa, nousee ENNEN kirjautumista.
  `winget install nssm`, sitten admin-PowerShellissa
  `powershell -ExecutionPolicy Bypass -File .\windows\install_service_nssm.ps1`.
  Tayta ANTHROPIC_API_KEY skriptin alkuun ennen ajoa. Jos kaytat NSSM:aa, ETA
  rekisteroi startup-pikakuvaketta (tai poista se) etteivat molemmat aja porttia 4040.

## Illan automaatti (setup.ps1 rekisteroi nama)

| Aika  | Task              | Komento                          |
|-------|-------------------|----------------------------------|
| 20:55 | Apupojat-Logger   | `backend\run_logger.bat`         |
| 21:00 | Apupojat-Generate | `backend\generate.bat` (POST /generate) |

Tarkista: `schtasks /Query /TN Apupojat-Logger` ja `schtasks /Query /TN Apupojat-Generate`.

## Mita korjattiin (muuten ei olisi toiminut)

1. **Fatal import-bugi:** `main.py` teki `import claude_code_logs` ja kutsui
   `collect_today()`, mutta tiedosto oli `claude_code_logger.py` eika sellaista
   funktiota ollut. -> uvicorn olisi kaatunut heti, `/health` ei olisi koskaan
   vastannut. Korjattu: lisatty `collect_today()` ja korjattu import.
2. **`start.bat` ei vaihtanut kansiota:** lisatty `cd /d "%~dp0"` jotta `main:app`
   ja `claude_code_logger.py` loytyvat myos kun Task Scheduler kaynnistaa boottauksessa.
3. **`CLAUDE_CONFIG_DIR` pinnattu** -> logger lukee oikean kayttajan (alert)
   `.claude\projects`-sessiot vaikka palvelu ajettaisiin SYSTEM-tililla.

Verifioitu Linux-kontissa (sama Python-koodi): `/health` palautti
`{"status":"ok",...}`, auth toimii, ja logger luki sessiot oikein.
