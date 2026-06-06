# apupojat-vault

Henkilökohtainen assistentti: botit → FastAPI → Claude-yhteenveto → iOS-appi → Apple-kalenteri.

## 1. Backend (Windows, always-on)

```
cd apupojat-vault\backend
py -m pip install -r requirements.txt
```

Muokkaa `start.bat`:
- `APUPOJAT_API_TOKEN` = pitkä satunnainen merkkijono
- `ANTHROPIC_API_KEY` = sun avain
- `APUPOJAT_LOGS_DIR` = kansio johon botit kirjoittaa JSONinsa

Käynnistä:
```
start.bat
```
Palvelu kuuntelee portissa 4040. Tavoitettavissa Tailscalen yli: `http://<tailscale-ip>:4040`.

### Botti-lokien formaatti
Jokainen botti kirjoittaa oman tiedostonsa `APUPOJAT_LOGS_DIR`-kansioon, esim. `funded-bot.json`:
```json
{
  "bot": "funded-bot",
  "date": "2026-06-06",
  "trades": 3,
  "pnl": 120.5,
  "notes": "S4 tournament leg, PF 1.12"
}
```
Sisältö on vapaamuotoinen — Claude lukee mitä ikinä laitatkin. Yksi tiedosto per projekti/botti.

### Päivittäinen automaatti (valinnainen)
Tee Windows Task Scheduler -taski joka ajaa illalla:
```
curl -X POST http://localhost:4040/generate -H "Authorization: Bearer <TOKEN>"
```
Näin yhteenveto on valmiina kun avaat appin aamulla.

## 2. iOS-appi (TestFlight)

```
cd apupojat-vault\app
npm install
npx eas-cli@latest init        # luo projectId -> päivitä app.json extra.eas.projectId
```

Muokkaa `App.js`:
- `API_BASE` = Tailscale-IP (esim. `http://100.x.y.z:4040`)
- `API_TOKEN` = sama kuin backendissa

Buildaa ja lähetä TestFlightiin (ei koskaan julkiseen reviewiin):
```
npx eas-cli build --platform ios --profile testflight
npx eas-cli submit --platform ios --profile testflight
```

Koska distribuutio menee vain TestFlightin internal-testereille, sitä ei tarvitse ikinä julkaista App Storeen. Saat pushit ja voit avata dashboardin missä vain Tailscalen kautta.

## Endpointit
- `GET  /health` — status
- `GET  /summary?date=YYYY-MM-DD` — päivän yhteenveto (generoi jos puuttuu)
- `POST /generate` — pakota tuore yhteenveto
- `GET  /calendar` — huomisen taskit kalenteritapahtumina (09:00 alkaen, 15 min puskurit)
