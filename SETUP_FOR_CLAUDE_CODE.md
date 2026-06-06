# OHJEET CLAUDE CODELLE — lue tämä ja suorita

Käyttäjä (Masa) antoi sinulle zipin `apupojat-vault.zip`. Tee seuraavat asiat Windows-koneella.
Käytä `py` Pythonille (EI `python`) ja `npx` Claude Code CLI:lle — PATH vaatii tämän.

## 1. Pura zip työpöydälle
Pura `apupojat-vault.zip` polkuun:
    C:\Users\alert\Desktop\apupojat-vault

Rakenteen pitäisi olla:
    C:\Users\alert\Desktop\apupojat-vault\backend\
    C:\Users\alert\Desktop\apupojat-vault\app\
    C:\Users\alert\Desktop\apupojat-vault\README.md

## 2. Luo lokikansio (botit kirjoittavat tänne myöhemmin)
    mkdir C:\Users\alert\Desktop\apupojat-logs

## 3. Asenna backendin riippuvuudet
    cd C:\Users\alert\Desktop\apupojat-vault\backend
    py -m pip install -r requirements.txt

## 4. Konfiguroi start.bat
Avaa `backend\start.bat` ja aseta:
- APUPOJAT_API_TOKEN  = generoi pitkä satunnainen merkkijono (esim. py -c "import secrets;print(secrets.token_urlsafe(32))")
- ANTHROPIC_API_KEY   = Masan Anthropic-avain (kysy häneltä jos ei tiedossa)
- Muut polut ovat jo oikein.

TALLENNA tuo token talteen — sitä tarvitaan myös iOS-appiin.

## 5. Käynnistä palvelu
    cd C:\Users\alert\Desktop\apupojat-vault\backend
    start.bat

Testaa että toimii (toisessa ikkunassa):
    curl http://localhost:4040/health

Pitäisi palauttaa: {"status":"ok",...}

## 6. Selvitä koneen Tailscale-IP (appia varten)
    tailscale ip -4
Anna tämä IP Masalle — hän laittaa sen iOS-appin App.js:ään (API_BASE).

## 7. Claude Code -lokien lukija (TÄRKEÄ — tämä on "mitä tänään tehtiin")
Tiedosto: backend\claude_code_logger.py
Se lukee C:\Users\alert\.claude\projects\ sessiot, poimii tämän päivän
aktiviteetin (promptit, muokatut tiedostot, ajetut komennot, aktiiviminuutit)
ja kirjoittaa claude-code.json apupojat-logs-kansioon.

Testaa kerran:
    cd C:\Users\alert\Desktop\apupojat-vault\backend
    py claude_code_logger.py

Pitäisi tulostaa lista projekteista joissa oli aktiviteettia tänään.

HUOM: Claude Code poistaa sessiot oletuksena 30 päivän jälkeen. Jos Masa
haluaa pidemmän historian, nosta cleanupPeriodDays-asetusta Claude Coden
settingsissä. Päiväyhteenvetoon 30 pv riittää hyvin.

## 8. (Valinnainen) Illan automaatti
Windows Task Scheduler, kaksi taskia:
    20:55  py C:\Users\alert\Desktop\apupojat-vault\backend\claude_code_logger.py
    21:00  curl -X POST http://localhost:4040/generate -H "Authorization: Bearer <TOKEN>"
Näin yhteenveto on valmis aamulla kun Masa avaa appin.

## TÄRKEÄÄ — kerro Masalle
- Palvelu lukee `apupojat-logs`-kansion .json-tiedostoja JA Claude Code -sessiot
  (claude_code_logger.py kirjoittaa ne samaan kansioon).
- Execution-data (mitä tiedostoja muokattiin, mitä komentoja ajettiin, paljonko
  aikaa meni) tulee Claude Code -sessioista. Tämä on luotettavin "mitä tehtiin" -lähde.
- Tämä EI lue Claude.ai-web-chatteja — niihin ei ole API-pääsyä. Suunnittelu jonka
  teet web-chatissa ei näy tässä; vain Codella tehty execution.
- iOS-appi buildataan erikseen Masan toimesta (eas build --profile testflight).
