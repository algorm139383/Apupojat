@echo off
REM Pakottaa tuoreen paivayhteenvedon. Task Scheduler ajaa taman klo 21:00.
REM Token on sama kuin start.bat:ssa (APUPOJAT_API_TOKEN).
curl -s -X POST http://localhost:4040/generate -H "Authorization: Bearer KmfcfNBkB0GB_lt3uzAue5YsrxqMKMpwKyPQFT1XUOU"
