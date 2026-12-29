from __future__ import annotations

import argparse
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import PUBLIC_DIR, issue_date, load_digest, load_env, pretty_date, public_url, yesterday
from render import render_email, write_issue


def send(day: str, dry_run: bool = False) -> None:
    env = load_env()
    write_issue(day)
    digest = load_digest(day)
    page = public_url(env, day)
    html = render_email(digest, page)
    (PUBLIC_DIR / f"{day}-email.html").write_text(html, encoding="utf-8")

    sender = env.get("GMAIL_USER") or "akshatjain3000@gmail.com"
    recipient = env.get("MAIL_TO") or "akshatjain2403@gmail.com"
    password = (env.get("GMAIL_APP_PASSWORD") or "").replace(" ", "")

    message = EmailMessage()
    message["Subject"] = f"AI Updates · {pretty_date(issue_date(day))}"
    message["From"] = sender
    message["To"] = recipient
    message.set_content(
        "Hi Akshat Jain,\n\n"
        "Your AI briefing is ready.\n"
        "Please use the hyperlink below to open the updates page.\n\n"
        f"Open the briefing: {page}\n\n"
        "Have a great day.\n"
    )
    message.add_alternative(html, subtype="html")

    preview = PUBLIC_DIR / f"{day}-email.html"
    if dry_run:
        print(f"Dry run. Preview written to {preview}")
        print(f"Would send from {sender} to {recipient}")
        print(page)
        return

    if not password:
        raise SystemExit(
            "Missing GMAIL_APP_PASSWORD in .env. Create a Google App Password for "
            f"{sender} and put it in .env, then rerun."
        )

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as smtp:
        smtp.starttls()
        smtp.login(sender, password)
        smtp.send_message(message)
    print(f"Sent {day} briefing from {sender} to {recipient}")
    print(page)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("day", nargs="?", default=yesterday().isoformat())
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    send(args.day, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
