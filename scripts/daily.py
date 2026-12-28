from __future__ import annotations

import os
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import LOG_DIR, yesterday

SCRIPTS = Path(__file__).resolve().parent


def run(script: str, *args: str) -> None:
    cmd = [sys.executable, str(SCRIPTS / script), *args]
    subprocess.check_call(cmd, cwd=str(SCRIPTS))


def main() -> None:
    day = sys.argv[1] if len(sys.argv) > 1 else yesterday().isoformat()
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    run("collect.py", day)
    try:
        run("narrate.py", day)
    except subprocess.CalledProcessError as exc:
        print(f"Narration failed: {exc}")
    run("render.py", day)
    try:
        run("publish.py")
    except subprocess.CalledProcessError as exc:
        print(f"Public publish failed: {exc}")
        if os.environ.get("GITHUB_ACTIONS") == "true":
            raise
    try:
        run("send_email.py", day)
        status = "sent"
    except subprocess.CalledProcessError as exc:
        print(f"Email send failed: {exc}")
        status = "page-ready-email-failed"
        if os.environ.get("GITHUB_ACTIONS") == "true":
            (LOG_DIR / "last-run.txt").write_text(
                f"{date.today().isoformat()} {status} {day}\n", encoding="utf-8"
            )
            raise
    (LOG_DIR / "last-run.txt").write_text(f"{date.today().isoformat()} {status} {day}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
