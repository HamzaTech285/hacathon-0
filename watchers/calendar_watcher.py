#!/usr/bin/env python3
"""
Calendar Watcher for Digital FTE Vault

Monitors Google Calendar for upcoming events and creates action files
in the vault's Needs_Action folder.

Usage:
    uv run python watchers/calendar_watcher.py
    uv run python watchers/calendar_watcher.py --vault AI_Employee_Vault --dry-run
    uv run python watchers/calendar_watcher.py --lookahead-days 3
"""

import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

try:
    from watchers.base_watcher import BaseWatcher
    from watchers.audit_logger import AuditLogger
except ModuleNotFoundError:
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from watchers.base_watcher import BaseWatcher
    from watchers.audit_logger import AuditLogger

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("CalendarWatcher")

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]


class CalendarWatcher(BaseWatcher):
    """Monitors Google Calendar for upcoming events."""

    def __init__(
        self,
        vault_path: str,
        check_interval: int = 300,
        lookahead_days: int = 2,
        dry_run: bool = False,
        credentials_file: str = "credentials.json",
        token_file: str = "token_calendar.json",
    ):
        super().__init__(vault_path, check_interval)
        self.lookahead_days = lookahead_days
        self.dry_run = dry_run
        self.credentials_file = credentials_file
        self.token_file = token_file
        self.needs_action.mkdir(parents=True, exist_ok=True)
        self.processed_ids_file = self.vault_path / ".calendar_processed_ids.json"
        self.processed_ids = self._load_processed_ids()
        self.service = None

    def _load_processed_ids(self) -> set:
        if self.processed_ids_file.exists():
            try:
                return set(json.loads(self.processed_ids_file.read_text()))
            except Exception:
                return set()
        return set()

    def _save_processed_ids(self):
        self.processed_ids_file.write_text(json.dumps(list(self.processed_ids)))

    def _get_service(self):
        try:
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
            from google_auth_oauthlib.flow import InstalledAppFlow
            from googleapiclient.discovery import build
        except ImportError:
            logger.error("google-api-python-client not installed. Run: pip install google-api-python-client google-auth-oauthlib")
            return None

        creds = None
        if os.path.exists(self.token_file):
            creds = Credentials.from_authorized_user_file(self.token_file, SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not os.path.exists(self.credentials_file):
                    logger.warning(f"No {self.credentials_file} found. Calendar watcher requires Google OAuth credentials.")
                    return None
                flow = InstalledAppFlow.from_client_secrets_file(self.credentials_file, SCOPES)
                creds = flow.run_local_server(port=0)
            with open(self.token_file, "w") as f:
                f.write(creds.to_json())

        return build("calendar", "v3", credentials=creds)

    def check_for_updates(self) -> list:
        if self.service is None:
            self.service = self._get_service()
        if self.service is None:
            return []

        try:
            now = datetime.now(timezone.utc)
            time_max = now + timedelta(days=self.lookahead_days)

            events_result = self.service.events().list(
                calendarId="primary",
                timeMin=now.isoformat(),
                timeMax=time_max.isoformat(),
                maxResults=20,
                singleEvents=True,
                orderBy="startTime",
            ).execute()

            events = events_result.get("items", [])
            new_events = [e for e in events if e["id"] not in self.processed_ids]
            logger.info(f"Found {len(new_events)} new upcoming events")
            return new_events
        except Exception as e:
            logger.error(f"Error fetching calendar events: {e}")
            return []

    def create_action_file(self, event: dict) -> Path:
        event_id = event["id"]
        summary = event.get("summary", "Untitled Event")
        start = event.get("start", {})
        start_time = start.get("dateTime", start.get("date", "Unknown"))
        location = event.get("location", "")
        description = event.get("description", "")
        attendees = event.get("attendees", [])
        attendee_list = ", ".join(a.get("email", "") for a in attendees[:5])

        safe_summary = "".join(c if c.isalnum() or c in "-_" else "_" for c in summary)[:40]
        timestamp = datetime.now().strftime("%H%M%S")
        filename = f"EVENT_{safe_summary}_{timestamp}.md"
        filepath = self.needs_action / filename

        content = f"""---
type: calendar_event
event_id: {event_id}
summary: "{summary}"
start_time: {start_time}
location: "{location}"
created: {datetime.utcnow().isoformat()}Z
status: needs_action
---

# Calendar Event: {summary}

**When:** {start_time}
**Where:** {location if location else "No location specified"}
**Attendees:** {attendee_list if attendee_list else "None"}

## Description
{description if description else "_No description provided_"}

## Suggested Actions
- [ ] Prepare agenda / talking points
- [ ] Review related documents
- [ ] Send pre-meeting notes to attendees
- [ ] Archive (no action needed)

## Notes
_Add prep notes here_
"""

        if not self.dry_run:
            filepath.write_text(content, encoding="utf-8")
            self.processed_ids.add(event_id)
            self._save_processed_ids()
            self.audit.log(
                "calendar_event_detected",
                actor="calendar_watcher",
                target=summary,
                parameters={"start_time": start_time, "event_id": event_id},
                result="success",
            )
            logger.info(f"Created action file: {filename}")
        else:
            logger.info(f"[DRY RUN] Would create: {filename}")

        return filepath


def main():
    parser = argparse.ArgumentParser(description="Calendar Watcher")
    parser.add_argument("--vault", default="AI_Employee_Vault")
    parser.add_argument("--interval", type=int, default=300)
    parser.add_argument("--lookahead-days", type=int, default=2)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--credentials", default="credentials.json")
    parser.add_argument("--token", default="token_calendar.json")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()

    logging.getLogger().setLevel(getattr(logging, args.log_level.upper(), logging.INFO))

    watcher = CalendarWatcher(
        vault_path=args.vault,
        check_interval=args.interval,
        lookahead_days=args.lookahead_days,
        dry_run=args.dry_run,
        credentials_file=args.credentials,
        token_file=args.token,
    )

    if args.once:
        items = watcher.check_for_updates()
        for item in items:
            watcher.create_action_file(item)
        logger.info(f"Processed {len(items)} events")
    else:
        watcher.run()


if __name__ == "__main__":
    main()
