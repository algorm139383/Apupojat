@echo off
REM Ajaa Claude Code -sessiolukijan ja kirjoittaa claude-code.json lokikansioon.
REM Task Scheduler ajaa taman illalla klo 20:55 (ennen /generate-kutsua 21:00).
cd /d "%~dp0"

set APUPOJAT_LOGS_DIR=C:\Users\alert\Desktop\apupojat-logs
set CLAUDE_CONFIG_DIR=C:\Users\alert\.claude

py claude_code_logger.py
