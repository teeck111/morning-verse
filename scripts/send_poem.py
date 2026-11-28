#!/usr/bin/env python3
"""Fetch a daily poem from PoetryDB, update site JSON files, and text via email-to-SMS."""

from __future__ import annotations

import argparse
from datetime import datetime
from email.message import EmailMessage
import json
import os
from pathlib import Path
import smtplib
import sys
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

MOUNTAIN_TZ = ZoneInfo("America/Denver")
POETRYDB_URL = "https://poetrydb.org/random/1"
ROOT_DIR = Path(__file__).resolve().parent.parent
TODAY_PATH = ROOT_DIR / "data" / "today.json"
ARCHIVE_PATH = ROOT_DIR / "data" / "archive.json"


def load_archive() -> list[dict]:
    if not ARCHIVE_PATH.exists():
        return []
    try:
        data = json.loads(ARCHIVE_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def fetch_poem(seen_titles: set[str], max_lines: int = 28, max_attempts: int = 8) -> dict:
    """Fetch a readable poem from PoetryDB, preferring unseen poems of SMS-friendly length."""
    fallback_candidate = None
    headers = {"User-Agent": "MorningVerseBot/1.0 (GitHub Actions)"}

    for _ in range(max_attempts):
        req = urllib.request.Request(POETRYDB_URL, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8"))

        if not isinstance(payload, list) or not payload:
            continue

        poem = payload[0]
        title = str(poem.get("title", "Untitled")).strip()
        author = str(poem.get("author", "Unknown")).strip()
        lines = [str(line) for line in poem.get("lines", [])]

        if not lines:
            continue

        candidate = {
            "title": title,
            "author": author,
            "lines": lines,
            "source": "PoetryDB",
        }

        if fallback_candidate is None and title not in seen_titles:
            fallback_candidate = candidate

        if title not in seen_titles and 2 <= len(lines) <= max_lines:
            return candidate

    if fallback_candidate is not None:
        return fallback_candidate

    raise RuntimeError("Could not fetch a suitable poem from PoetryDB.")


def format_sms_body(poem: dict, max_chars: int = 1200, site_url: str = "") -> str:
    """Format poem for email-to-SMS/MMS gateways."""
    header = f"{poem['title']} — {poem['author']}\n\n"
    body = "\n".join(poem["lines"]).strip()
    footer = f"\n\nRead more: {site_url}" if site_url else ""

    full_message = f"{header}{body}{footer}"
    if len(full_message) <= max_chars:
        return full_message

    # Truncate cleanly on a line boundary if the poem exceeds max_chars
    ellipsis = "\n..."
    available = max_chars - len(header) - len(ellipsis) - len(footer)
    kept_lines: list[str] = []
    used = 0
    for line in poem["lines"]:
        addition = len(line) + (1 if kept_lines else 0)
        if used + addition > available:
            break
        kept_lines.append(line)
        used += addition

    if not kept_lines:
        snippet = body[: max(40, available)].rstrip()
        return f"{header}{snippet}{ellipsis}{footer}"

    return f"{header}" + "\n".join(kept_lines) + f"{ellipsis}{footer}"


def send_ntfy(poem: dict, body: str, site_url: str = "") -> None:
    topic = (os.environ.get("NTFY_TOPIC") or "").strip()
    base_url = (os.environ.get("NTFY_URL") or "https://ntfy.sh").strip().rstrip("/")
    if not topic:
        raise RuntimeError("NTFY_TOPIC is not set.")

    url = f"{base_url}/{topic}"
    title_raw = f"{poem['title']} - {poem['author']}"
    safe_title = title_raw.encode("latin-1", errors="ignore").decode("latin-1").strip() or "Morning Verse"

    headers = {
        "Title": safe_title,
        "Tags": "sunny,scroll",
        "Content-Type": "text/plain; charset=utf-8",
    }
    if site_url:
        headers["Click"] = site_url

    req = urllib.request.Request(
        url,
        data=body.encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        if resp.status >= 400:
            raise RuntimeError(f"ntfy returned HTTP {resp.status}")


def send_email(subject: str, body: str) -> None:
    smtp_host = (os.environ.get("SMTP_HOST") or "smtp.gmail.com").strip()
    smtp_port = int((os.environ.get("SMTP_PORT") or "587").strip())
    smtp_user = (os.environ.get("SMTP_USER") or "").strip()
    smtp_pass = (os.environ.get("SMTP_PASS") or "").strip()
    recipient_raw = (os.environ.get("RECIPIENT_EMAIL") or "").strip()
    sender = (os.environ.get("SENDER_EMAIL") or smtp_user).strip()

    if not all([smtp_user, smtp_pass, recipient_raw]):
        raise RuntimeError(
            "Missing required environment variables: SMTP_USER, SMTP_PASS, RECIPIENT_EMAIL"
        )

    recipients = [r.strip() for r in recipient_raw.split(",") if r.strip()]

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    if subject:
        msg["Subject"] = subject
    msg.set_content(body)

    try:
        if smtp_port == 465:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=20) as server:
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
    except smtplib.SMTPException as exc:
        raise RuntimeError(
            f"SMTP error connecting to {smtp_host}:{smtp_port} as '{smtp_user}': {exc}. "
            "If using Gmail, ensure SMTP_USER is your full email address and SMTP_PASS is a "
            "16-character Gmail App Password (not your regular account password)."
        ) from exc


def main() -> int:
    parser = argparse.ArgumentParser(description="Send daily 5am MT poem via email-to-SMS.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the formatted message without sending email or writing files.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Run even if current America/Denver hour is not 5 AM or today's poem was already sent.",
    )
    parser.add_argument(
        "--no-fetch",
        action="store_true",
        help="Use existing data/today.json instead of fetching a new poem from PoetryDB.",
    )
    args = parser.parse_args()

    now_mt = datetime.now(MOUNTAIN_TZ)
    today_str = now_mt.strftime("%Y-%m-%d")
    force_env = os.environ.get("FORCE_SEND", "").lower() in {"1", "true", "yes"}
    force = args.force or force_env

    if not force and now_mt.hour != 5:
        print(
            f"Skipping: current Mountain Time is {now_mt.strftime('%Y-%m-%d %H:%M %Z')} "
            "(waiting for 05:xx hour)."
        )
        return 0

    archive = load_archive()
    if not force and archive and archive[0].get("date") == today_str:
        print(f"Skipping: poem for {today_str} was already recorded in archive.")
        return 0

    if args.no_fetch and TODAY_PATH.exists():
        poem = json.loads(TODAY_PATH.read_text(encoding="utf-8"))
    else:
        seen_titles = {str(item.get("title", "")).strip() for item in archive}
        try:
            poem = fetch_poem(seen_titles)
        except (urllib.error.URLError, TimeoutError, RuntimeError) as exc:
            print(f"PoetryDB fetch failed ({exc}); falling back to existing today.json.", file=sys.stderr)
            if not TODAY_PATH.exists():
                return 1
            poem = json.loads(TODAY_PATH.read_text(encoding="utf-8"))

    poem["date"] = today_str

    max_chars = int(os.environ.get("POEM_MAX_CHARS", "1200"))
    site_url = os.environ.get("SITE_URL", "").strip()
    sms_body = format_sms_body(poem, max_chars=max_chars, site_url=site_url)

    if args.dry_run:
        print("=== DRY RUN (not writing files or sending email) ===")
        print(f"Mountain Time: {now_mt.strftime('%Y-%m-%d %H:%M %Z')}")
        print(f"Character count: {len(sms_body)}")
        print("---")
        print(sms_body)
        return 0

    # Persist today's poem and prepend to archive
    TODAY_PATH.parent.mkdir(parents=True, exist_ok=True)
    TODAY_PATH.write_text(json.dumps(poem, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    updated_archive = [entry for entry in archive if entry.get("date") != today_str]
    updated_archive.insert(0, poem)
    ARCHIVE_PATH.write_text(
        json.dumps(updated_archive, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    ntfy_topic = (os.environ.get("NTFY_TOPIC") or "").strip()
    has_email = all(
        (os.environ.get(k) or "").strip()
        for k in ("SMTP_USER", "SMTP_PASS", "RECIPIENT_EMAIL")
    )

    if not ntfy_topic and not has_email:
        raise RuntimeError(
            "No delivery method configured. Set NTFY_TOPIC (recommended) or "
            "SMTP_USER + SMTP_PASS + RECIPIENT_EMAIL."
        )

    if ntfy_topic:
        send_ntfy(poem=poem, body=sms_body, site_url=site_url)
        print(f"Sent ntfy push for '{poem['title']}' by {poem['author']} ({len(sms_body)} chars).")

    if has_email:
        subject = (os.environ.get("EMAIL_SUBJECT") or "Morning Verse").strip()
        send_email(subject=subject, body=sms_body)
        print(f"Sent email for '{poem['title']}' by {poem['author']} for {today_str} ({len(sms_body)} chars).")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
