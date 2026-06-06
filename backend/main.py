"""
apupojat-vault — FastAPI personal-assistant service
Reads per-bot JSON logs from a folder, summarizes the day with the Claude API,
and serves endpoints the iOS app consumes (summary + planned calendar events).

Run on the always-on Windows machine:
    py -m uvicorn main:app --host 0.0.0.0 --port 4040

Reachable over Tailscale at http://<tailscale-ip>:4040
"""

import os
import json
import glob
import datetime as dt
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import claude_code_logger

# ---------------------------------------------------------------------------
# Config (override via environment variables)
# ---------------------------------------------------------------------------
LOGS_DIR = Path(os.environ.get("APUPOJAT_LOGS_DIR", r"C:\Users\alert\Desktop\apupojat-logs"))
STATE_DIR = Path(os.environ.get("APUPOJAT_STATE_DIR", r"C:\Users\alert\Desktop\apupojat-vault\state"))
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
API_TOKEN = os.environ.get("APUPOJAT_API_TOKEN", "change-me")  # simple shared-secret auth
MODEL = os.environ.get("APUPOJAT_MODEL", "claude-opus-4-8")

STATE_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="apupojat-vault")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
def check_auth(authorization: str | None) -> None:
    expected = f"Bearer {API_TOKEN}"
    if authorization != expected:
        raise HTTPException(status_code=401, detail="Unauthorized")


# ---------------------------------------------------------------------------
# Log loading
# ---------------------------------------------------------------------------
def load_bot_logs() -> dict[str, Any]:
    """Each bot writes its own <name>.json into LOGS_DIR. We read them all,
    then add Claude Code session activity as a fallback/augmentation source."""
    bots: dict[str, Any] = {}
    for path in glob.glob(str(LOGS_DIR / "*.json")):
        name = Path(path).stem
        try:
            with open(path, "r", encoding="utf-8") as f:
                bots[name] = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            bots[name] = {"error": f"could not read log: {e}"}

    # Augment with Claude Code session activity (what was actually coded today)
    try:
        cc = claude_code_logger.collect_today()
        if cc:
            bots["_claude_code_activity"] = cc
    except Exception as e:  # never let log-reading crash a summary
        bots["_claude_code_activity"] = {"error": str(e)}

    return bots


def today_str() -> str:
    return dt.date.today().isoformat()


# ---------------------------------------------------------------------------
# Claude API
# ---------------------------------------------------------------------------
SUMMARY_SYSTEM = (
    "Olet Masan henkilökohtainen projektiassistentti. Saat raakana JSON-dataa "
    "useilta automaatiobotilta ja projekteilta (trading, masasites-engine, "
    "Fridge Swipe, dashboardit). Tehtäväsi: (1) tiivistä mitä tänään tapahtui "
    "projekteittain selkeästi ja lyhyesti suomeksi, (2) arvioi jokaisen "
    "projektin edistyminen, (3) ehdota huomisen tärkeimmät taskit aikabudjeteilla. "
    "Vastaa AINOASTAAN validilla JSON:lla ilman markdownia, tätä skeemaa noudattaen:\n"
    "{\n"
    '  "date": "YYYY-MM-DD",\n'
    '  "summary": "1-3 lauseen yleiskatsaus",\n'
    '  "projects": [{"name": str, "did_today": str, "status": "on_track|stalled|blocked|done", "progress_note": str}],\n'
    '  "tomorrow_plan": [{"title": str, "project": str, "estimate_minutes": int, "priority": "high|medium|low"}]\n'
    "}"
)


def empty_summary() -> dict[str, Any]:
    return {
        "date": today_str(),
        "summary": "Ei lokeja vielä. Laita botit kirjoittamaan .json-tiedostonsa lokikansioon.",
        "projects": [],
        "tomorrow_plan": [],
    }


async def summarize_with_claude(bot_logs: dict[str, Any]) -> dict[str, Any]:
    if not bot_logs:
        return empty_summary()
    if not ANTHROPIC_API_KEY:
        raise HTTPException(status_code=500, detail="ANTHROPIC_API_KEY not set")

    user_content = (
        f"Tämän päivän ({today_str()}) bottien lokit JSON-muodossa:\n\n"
        + json.dumps(bot_logs, ensure_ascii=False, indent=2)
    )

    payload = {
        "model": MODEL,
        "max_tokens": 2000,
        "system": SUMMARY_SYSTEM,
        "messages": [{"role": "user", "content": user_content}],
    }

    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json=payload,
        )
    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Claude API error: {resp.text}")

    data = resp.json()
    text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
    text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        raise HTTPException(status_code=502, detail=f"Claude returned non-JSON: {text[:500]}")


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------
def save_summary(summary: dict[str, Any]) -> None:
    out = STATE_DIR / f"summary-{today_str()}.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)


def load_saved_summary(date: str) -> dict[str, Any] | None:
    path = STATE_DIR / f"summary-{date}.json"
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class GenerateResponse(BaseModel):
    generated: bool
    summary: dict[str, Any]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "logs_dir": str(LOGS_DIR), "model": MODEL}


@app.post("/generate", response_model=GenerateResponse)
async def generate(authorization: str | None = Header(default=None)) -> GenerateResponse:
    """Force a fresh summary from current logs. Call this from a daily scheduled task."""
    check_auth(authorization)
    bot_logs = load_bot_logs()
    summary = await summarize_with_claude(bot_logs)
    summary.setdefault("date", today_str())
    save_summary(summary)
    return GenerateResponse(generated=True, summary=summary)


@app.get("/summary")
async def get_summary(
    date: str | None = None,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    """Return today's summary, generating it if it doesn't exist yet."""
    check_auth(authorization)
    target = date or today_str()
    cached = load_saved_summary(target)
    if cached:
        return cached
    if target != today_str():
        raise HTTPException(status_code=404, detail="No summary for that date")
    bot_logs = load_bot_logs()
    summary = await summarize_with_claude(bot_logs)
    summary.setdefault("date", today_str())
    save_summary(summary)
    return summary


@app.get("/calendar")
async def calendar(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """
    Turn tomorrow_plan into draft calendar events the iOS app writes into
    Apple Calendar. Times are scheduled sequentially starting 09:00 local.
    """
    check_auth(authorization)
    summary = load_saved_summary(today_str())
    if not summary:
        bot_logs = load_bot_logs()
        summary = await summarize_with_claude(bot_logs)
        save_summary(summary)

    tomorrow = dt.date.today() + dt.timedelta(days=1)
    cursor = dt.datetime.combine(tomorrow, dt.time(9, 0))
    events = []
    for task in summary.get("tomorrow_plan", []):
        minutes = int(task.get("estimate_minutes", 60))
        start = cursor
        end = start + dt.timedelta(minutes=minutes)
        events.append({
            "title": f"[{task.get('project', '?')}] {task.get('title', '')}",
            "notes": f"Priority: {task.get('priority', 'medium')}",
            "start": start.isoformat(),
            "end": end.isoformat(),
            "priority": task.get("priority", "medium"),
        })
        cursor = end + dt.timedelta(minutes=15)  # 15 min buffer between blocks
    return {"date": tomorrow.isoformat(), "events": events}
