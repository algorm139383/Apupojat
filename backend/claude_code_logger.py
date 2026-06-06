"""
claude_code_logger.py — lukee Claude Coden paikalliset sessiolokit ja kirjoittaa
tiivistetyn JSONin apupojat-logs-kansioon, josta FastAPI poimii sen.

Claude Code tallentaa sessiot tänne:
    ~/.claude/projects/<enkoodattu-projektipolku>/<session-id>.jsonl
Jokainen rivi = yksi JSON-objekti (viesti / työkalukutsu / metadata).

Aja koneella esim. illalla ennen yhteenvedon generointia:
    py claude_code_logger.py

Windows Task Scheduler: aja tämä klo 20:55, ja /generate klo 21:00.
"""

import os
import json
import glob
import datetime as dt
from pathlib import Path
from collections import defaultdict

# Mihin botti-lokit kirjoitetaan (sama kuin FastAPI:n APUPOJAT_LOGS_DIR)
LOGS_DIR = Path(os.environ.get("APUPOJAT_LOGS_DIR", r"C:\Users\alert\Desktop\apupojat-logs"))

# Claude Coden sessiokansio. CLAUDE_CONFIG_DIR voi muuttaa tämän.
CLAUDE_DIR = Path(os.environ.get("CLAUDE_CONFIG_DIR", str(Path.home() / ".claude")))
PROJECTS_DIR = CLAUDE_DIR / "projects"


def decode_project_path(encoded: str) -> str:
    """'-Users-alert-Desktop-funded-bot' -> luettava nimi. Enkoodaus on lossy
    (- ja / eivät erotu), joten tämä on vain näyttöä varten."""
    name = encoded.lstrip("-").replace("-", "/")
    # Näytä vain viimeinen pari osaa jotta nimi pysyy lyhyenä
    parts = [p for p in name.split("/") if p]
    return "/".join(parts[-2:]) if len(parts) >= 2 else name


def is_today(ts: str) -> bool:
    if not ts:
        return False
    try:
        # ISO 8601, voi olla Z-päätteinen
        d = dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return d.date() == dt.date.today()
    except ValueError:
        return False


def parse_session(path: str) -> dict:
    """Käy läpi yhden .jsonl-session ja poimi tämän päivän aktiviteetti."""
    user_prompts = []
    tools = defaultdict(int)
    files_touched = set()
    bash_cmds = []
    timestamps = []

    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue

                ts = row.get("timestamp") or row.get("created_at") or ""
                if ts and is_today(ts):
                    timestamps.append(ts)

                msg = row.get("message", row)
                role = msg.get("role") or row.get("type")
                content = msg.get("content")

                # Käyttäjän tekstipromptit
                if role == "user" and isinstance(content, str) and is_today(ts):
                    user_prompts.append(content[:200])
                elif role == "user" and isinstance(content, list):
                    for block in content:
                        if isinstance(block, dict) and block.get("type") == "text" and is_today(ts):
                            user_prompts.append(block.get("text", "")[:200])

                # Työkalukutsut (assistant-viestien sisällä)
                if isinstance(content, list):
                    for block in content:
                        if not isinstance(block, dict):
                            continue
                        if block.get("type") == "tool_use":
                            tname = block.get("name", "tool")
                            tools[tname] += 1
                            inp = block.get("input", {}) or {}
                            fp = inp.get("file_path") or inp.get("path") or inp.get("notebook_path")
                            if fp:
                                files_touched.add(str(fp))
                            if tname == "Bash" and inp.get("command"):
                                bash_cmds.append(inp["command"][:120])
    except OSError:
        return {}

    if not timestamps:
        return {}  # ei tämän päivän aktiviteettia

    timestamps.sort()
    try:
        start = dt.datetime.fromisoformat(timestamps[0].replace("Z", "+00:00"))
        end = dt.datetime.fromisoformat(timestamps[-1].replace("Z", "+00:00"))
        active_minutes = max(1, round((end - start).total_seconds() / 60))
    except ValueError:
        active_minutes = None

    return {
        "user_prompts": user_prompts[:15],
        "tool_counts": dict(tools),
        "files_touched": sorted(files_touched)[:40],
        "bash_commands": bash_cmds[:25],
        "active_minutes": active_minutes,
        "message_timestamps": len(timestamps),
    }


def collect_today() -> dict:
    """Käy läpi kaikki Claude Code -projektit ja palauta tämän päivän aktiviteetti
    yhtenä dictinä. main.py kutsuu tätä augmentoidakseen yhteenvedon; main() alla
    kirjoittaa saman datan claude-code.json-tiedostoon."""
    by_project: dict = {}
    if not PROJECTS_DIR.exists():
        return {
            "bot": "claude-code",
            "date": dt.date.today().isoformat(),
            "source": str(PROJECTS_DIR),
            "projects": {},
            "note": f"Claude Code -kansiota ei löydy: {PROJECTS_DIR}. "
                    "Onko Claude Code asennettu ja ajettu tällä koneella?",
        }

    for proj_dir in PROJECTS_DIR.iterdir():
        if not proj_dir.is_dir():
            continue
        proj_name = decode_project_path(proj_dir.name)
        session_files = glob.glob(str(proj_dir / "*.jsonl")) + glob.glob(str(proj_dir / "**" / "*.jsonl"), recursive=True)

        agg = {
            "user_prompts": [],
            "tool_counts": defaultdict(int),
            "files_touched": set(),
            "bash_commands": [],
            "active_minutes": 0,
            "sessions_today": 0,
        }
        for sf in set(session_files):
            parsed = parse_session(sf)
            if not parsed:
                continue
            agg["sessions_today"] += 1
            agg["user_prompts"].extend(parsed["user_prompts"])
            for k, v in parsed["tool_counts"].items():
                agg["tool_counts"][k] += v
            agg["files_touched"].update(parsed["files_touched"])
            agg["bash_commands"].extend(parsed["bash_commands"])
            if parsed["active_minutes"]:
                agg["active_minutes"] += parsed["active_minutes"]

        if agg["sessions_today"] > 0:
            by_project[proj_name] = {
                "sessions_today": agg["sessions_today"],
                "active_minutes": agg["active_minutes"],
                "tool_counts": dict(agg["tool_counts"]),
                "files_touched": sorted(agg["files_touched"])[:40],
                "bash_commands": agg["bash_commands"][:25],
                "user_prompts": agg["user_prompts"][:20],
            }

    return {
        "bot": "claude-code",
        "date": dt.date.today().isoformat(),
        "source": "~/.claude/projects",
        "projects": by_project,
        "note": "Execution-data Claude Code -sessioista. Tyhjä jos ei aktiviteettia tänään.",
    }


def main() -> None:
    output = collect_today()
    by_project = output.get("projects", {})

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = LOGS_DIR / "claude-code.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    n = len(by_project)
    print(f"Kirjoitettu {out_path}")
    print(f"Projekteja joissa aktiviteettia tänään: {n}")
    for name, d in by_project.items():
        print(f"  - {name}: {d['sessions_today']} sessiota, ~{d['active_minutes']} min, "
              f"{len(d['files_touched'])} tiedostoa")


if __name__ == "__main__":
    main()
