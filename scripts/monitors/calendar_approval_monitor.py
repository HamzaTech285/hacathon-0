#!/usr/bin/env python3
"""
Calendar Approval Monitor for Digital FTE Vault

Monitors /Pending_Approval/ for CALENDAR_*.md files that have been
moved to /Approved/ and creates the Google Calendar event via API.

Usage:
    uv run python scripts/monitors/calendar_approval_monitor.py --vault AI_Employee_Vault
    uv run python scripts/monitors/calendar_approval_monitor.py --dry-run
"""

import argparse
import json
import logging
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from watchers.audit_logger import AuditLogger

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("CalendarApprovalMonitor")

SCOPES = ["https://www.googleapis.com/auth/calendar"]


def parse_frontmatter(content: str) -> dict:
    fm = {}
    match = re.match(r'^---\s*\n(.*?)\n---', content, re.DOTALL)
    if not match:
        return fm
    for line in match.group(1).split('\n'):
        line = line.strip()
        if ':' in line:
            key, _, value = line.partition(':')
            fm[key.strip()] = value.strip().strip('"').strip("'")
    return fm


def get_calendar_service(credentials_file: str = "credentials.json", token_file: str = "token_calendar.json"):
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError:
        logger.error("google-api-python-client not installed.")
        return None

    creds = None
    if os.path.exists(token_file):
        creds = Credentials.from_authorized_user_file(token_file, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(credentials_file):
                logger.warning(f"No {credentials_file} found.")
                return None
            flow = InstalledAppFlow.from_client_secrets_file(credentials_file, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_file, "w") as f:
            f.write(creds.to_json())
    return build("calendar", "v3", credentials=creds)


def create_calendar_event(service, fm: dict, content: str) -> dict:
    summary = fm.get("summary", "New Event")
    start_time = fm.get("start_time", "")
    location = fm.get("location", "")

    # Extract description from content
    desc_match = re.search(r'## Description\n(.+?)(?=\n##|\Z)', content, re.DOTALL)
    description = desc_match.group(1).strip() if desc_match else ""

    event_body = {
        "summary": summary,
        "location": location,
        "description": description,
        "start": {"dateTime": start_time, "timeZone": "UTC"},
        "end": {"dateTime": start_time, "timeZone": "UTC"},
    }

    return service.events().insert(calendarId="primary", body=event_body).execute()


def process_approved_calendar(vault_path: Path, dry_run: bool = False):
    approved_dir = vault_path / "Approved"
    done_dir = vault_path / "Done"
    done_dir.mkdir(parents=True, exist_ok=True)
    audit = AuditLogger(str(vault_path))

    service = None if dry_run else get_calendar_service()

    for md_file in approved_dir.glob("CALENDAR_*.md"):
        try:
            content = md_file.read_text(encoding="utf-8")
            fm = parse_frontmatter(content)

            summary = fm.get("summary", md_file.name)
            logger.info(f"Processing approved calendar event: {summary}")

            if dry_run:
                logger.info(f"[DRY RUN] Would create calendar event: {summary}")
            elif service:
                event = create_calendar_event(service, fm, content)
                event_link = event.get("htmlLink", "")
                logger.info(f"Created calendar event: {event_link}")
                audit.log(
                    "calendar_event_created",
                    actor="calendar_approval_monitor",
                    target=summary,
                    parameters={"event_link": event_link},
                    approval_status="approved",
                    approved_by="human",
                    result="success",
                )
            else:
                logger.warning("No calendar service available.")

            # Move to Done
            if not dry_run:
                dest = done_dir / md_file.name
                md_file.rename(dest)
                logger.info(f"Moved to Done: {md_file.name}")

        except Exception as e:
            logger.error(f"Error processing {md_file.name}: {e}")
            audit.log(
                "calendar_event_created",
                actor="calendar_approval_monitor",
                target=md_file.name,
                result="error",
                error=str(e),
            )


def main():
    parser = argparse.ArgumentParser(description="Calendar Approval Monitor")
    parser.add_argument("--vault", default="AI_Employee_Vault")
    parser.add_argument("--interval", type=int, default=30)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()

    logging.getLogger().setLevel(getattr(logging, args.log_level.upper(), logging.INFO))
    vault_path = Path(args.vault)

    if args.once:
        process_approved_calendar(vault_path, dry_run=args.dry_run)
    else:
        logger.info(f"Monitoring {vault_path / 'Approved'} for CALENDAR_*.md files...")
        while True:
            try:
                process_approved_calendar(vault_path, dry_run=args.dry_run)
            except Exception as e:
                logger.error(f"Monitor error: {e}")
            time.sleep(args.interval)


if __name__ == "__main__":
    main()
