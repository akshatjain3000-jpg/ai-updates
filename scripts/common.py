from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
PUBLIC_DIR = ROOT / "public"
LOG_DIR = ROOT / "logs"
ENV_PATH = ROOT / ".env"


def load_env() -> dict[str, str]:
    values: dict[str, str] = {}
    if ENV_PATH.exists():
        for raw in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    for key, value in os.environ.items():
        values.setdefault(key, value)
    return values


def yesterday(today: date | None = None) -> date:
    current = today or datetime.now(ZoneInfo("Asia/Kolkata")).date()
    return current - timedelta(days=1)


def digest_path(day: date | str) -> Path:
    stamp = day if isinstance(day, str) else day.isoformat()
    return DATA_DIR / f"{stamp}.json"


def load_digest(day: date | str) -> dict:
    path = digest_path(day)
    if not path.exists():
        raise FileNotFoundError(f"No digest found for {path.name}")
    return json.loads(path.read_text(encoding="utf-8"))


def save_digest(digest: dict) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = digest_path(digest["date"])
    path.write_text(json.dumps(digest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def public_url(env: dict[str, str], day: str) -> str:
    base = (env.get("PUBLIC_BASE_URL") or "").rstrip("/")
    if not base:
        port = env.get("SERVE_PORT") or "8765"
        base = f"http://127.0.0.1:{port}"
    return f"{base}/{issue_date(day)}.html"


def issue_date(stamp: str) -> str:
    """Briefings are labelled with the day they are sent, the morning after the news."""
    return (date.fromisoformat(stamp) + timedelta(days=1)).isoformat()


def news_date(stamp: str) -> str:
    """Inverse of issue_date: the day of news covered by a briefing."""
    return (date.fromisoformat(stamp) - timedelta(days=1)).isoformat()


def pretty_date(stamp: str) -> str:
    return datetime.strptime(stamp, "%Y-%m-%d").strftime("%A, %d %B %Y")
