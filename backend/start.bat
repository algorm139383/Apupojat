@echo off
REM apupojat-vault startup (Windows)
REM Asenna riippuvuudet kerran:  py -m pip install -r requirements.txt
REM
REM TARKEAA: aja TASTA kansiosta (backend\), tai kaynnista tama .bat suoraan.
REM "cd /d %~dp0" varmistaa etta uvicorn loytaa main:app ja claude_code_logger.py
REM myos kun Task Scheduler kaynnistaa taman muualta (esim. boottauksessa).
cd /d "%~dp0"

set APUPOJAT_LOGS_DIR=C:\Users\alert\Desktop\apupojat-logs
set APUPOJAT_STATE_DIR=C:\Users\alert\Desktop\apupojat-vault\state

REM Pinnataan Claude Coden sessiokansio eksplisiittisesti, jotta logger lukee
REM oikean kayttajan (alert) sessiot myos jos palvelu ajetaan SYSTEM-tililla.
set CLAUDE_CONFIG_DIR=C:\Users\alert\.claude

REM Jaettu salaisuus jolla iOS-appi autentikoituu. TAMA TOKEN menee myos appiin (API_TOKEN).
set APUPOJAT_API_TOKEN=KmfcfNBkB0GB_lt3uzAue5YsrxqMKMpwKyPQFT1XUOU

REM Anthropic-avain yhteenvedon generointiin. TAYTA TAMA omalla avaimellasi:
set ANTHROPIC_API_KEY=sk-ant-...

set APUPOJAT_MODEL=claude-opus-4-8

py -m uvicorn main:app --host 0.0.0.0 --port 4040
