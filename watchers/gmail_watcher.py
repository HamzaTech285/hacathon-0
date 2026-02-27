#!/usr/bin/env python3
"""
Gmail Watcher for Digital FTE Vault

Monitors Gmail for unread/important/keyword-matched emails and creates
action files in the vault's Needs_Action folder.

Usage:
    uv run python watchers/gmail_watcher.py
    uv run python watchers/gmail_watcher.py --vault AI_Employee_Vault --dry-run
    uv run python watchers/gmail_watcher.py --keywords "urgent,invoice,deadline"
    uv run python watchers/gmail_watcher.py --once --log-level DEBUG
"""

import argparse
import base64
import json
import logging
import os
import re
import sys
import time
from datetime import datetime
from email.utils import parseaddr
from pathlib import Path

from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

try:
    from watchers.base_watcher import BaseWatcher
except ModuleNotFoundError:
    # When running directly (python watchers/gmail_watcher.py), add parent to path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from watchers.base_watcher import BaseWatcher

SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.send',
]

DEFAULT_KEYWORDS = [
    'urgent', 'asap', 'invoice', 'payment', 'deadline',
    'action required', 'response needed', "job application", "meeting request", "follow up", "important", "priority", "schedule", "proposal", "contract", "report", "update"
]


class GmailWatcher(BaseWatcher):
    """
    Monitors Gmail for unread/important emails and creates action files
    in the vault's Needs_Action/ folder with YAML frontmatter.
    """

    def __init__(
        self,
        vault_path: str,
        credentials_path: str = "credentials.json",
        token_path: str = "token.json",
        check_interval: int = 120,
        keywords: list[str] | None = None,
        query: str = "is:unread",
        max_results: int = 50,
        dry_run: bool = False,
    ):
        super().__init__(vault_path, check_interval)

        self.credentials_path = Path(credentials_path)
        self.token_path = Path(token_path)
        self.keywords = keywords or DEFAULT_KEYWORDS
        self.query = query
        self.max_results = max_results
        self.dry_run = dry_run

        # Persistent processed IDs (survives restarts)
        self.processed_ids_file = self.vault_path / ".gmail_processed_ids.json"
        self.processed_ids = self._load_processed_ids()

        # Vault subdirectories
        self.logs_dir = self.vault_path / "Logs"

        # Ensure directories exist
        for d in [self.needs_action, self.logs_dir]:
            d.mkdir(parents=True, exist_ok=True)

        # Authenticate and build Gmail service
        self.creds = self._authenticate()
        self.service = build('gmail', 'v1', credentials=self.creds)

        self.logger.info(f"Gmail Watcher initialized. Vault: {vault_path}")
        self.logger.info(f"Query: {self.query}")
        self.logger.info(f"Keywords: {', '.join(self.keywords)}")
        self.logger.info(f"Dry run: {self.dry_run}")

    # ── Authentication ──────────────────────────────────────────────

    def _authenticate(self) -> Credentials:
        """Load credentials from token.json. Refresh if expired. Re-auth if needed."""
        creds = None

        if self.token_path.exists():
            try:
                creds = Credentials.from_authorized_user_file(
                    str(self.token_path), SCOPES
                )
            except Exception as e:
                self.logger.warning(f"Could not load token: {e}")
                creds = None

        # Token exists but expired - try refresh
        if creds and creds.expired and creds.refresh_token:
            self.logger.info("Token expired, refreshing...")
            try:
                creds.refresh(Request())
                self.token_path.write_text(creds.to_json())
                self.logger.info("Token refreshed successfully.")
                return creds
            except Exception as e:
                self.logger.error(f"Token refresh failed: {e}")
                creds = None

        # Token is valid
        if creds and creds.valid:
            return creds

        # No valid token - need to run OAuth flow
        if not self.credentials_path.exists():
            self.logger.error(
                f"No valid token and credentials.json not found at "
                f"'{self.credentials_path}'"
            )
            self.logger.error(
                "Run: uv run python watchers/setup_gmail_auth.py"
            )
            sys.exit(1)

        self.logger.info("No valid token. Running OAuth flow...")
        flow = InstalledAppFlow.from_client_secrets_file(
            str(self.credentials_path), SCOPES
        )
        creds = flow.run_local_server(port=0)
        self.token_path.write_text(creds.to_json())
        self.logger.info("New token saved.")
        return creds

    # ── Processed IDs Persistence ───────────────────────────────────

    def _load_processed_ids(self) -> set:
        """Load processed message IDs from JSON file."""
        if self.processed_ids_file.exists():
            try:
                data = json.loads(
                    self.processed_ids_file.read_text(encoding='utf-8')
                )
                ids = set(data.get("processed_ids", []))
                self.logger.info(f"Loaded {len(ids)} previously processed IDs")
                return ids
            except (json.JSONDecodeError, KeyError):
                self.logger.warning(
                    "Corrupted processed IDs file. Starting fresh."
                )
        return set()

    def _save_processed_ids(self):
        """Persist processed IDs to JSON file."""
        data = {
            "processed_ids": list(self.processed_ids),
            "last_updated": datetime.now().isoformat(),
            "count": len(self.processed_ids),
        }
        self.processed_ids_file.write_text(
            json.dumps(data, indent=2), encoding='utf-8'
        )

    # ── BaseWatcher Abstract Method: check_for_updates ──────────────

    def check_for_updates(self) -> list:
        """Query Gmail API and return list of new, unprocessed messages."""
        try:
            results = self.service.users().messages().list(
                userId='me',
                q=self.query,
                maxResults=self.max_results,
            ).execute()

            messages = results.get('messages', [])
            new_messages = [
                m for m in messages if m['id'] not in self.processed_ids
            ]

            if new_messages:
                self.logger.info(
                    f"Found {len(new_messages)} new message(s) "
                    f"(of {len(messages)} matching query)"
                )
            else:
                self.logger.debug("No new messages.")

            return new_messages

        except HttpError as e:
            status = e.resp.status if hasattr(e, 'resp') else 0
            if status == 429:
                self.logger.warning(
                    "Gmail API rate limit hit. Backing off 60s."
                )
                time.sleep(60)
            elif status == 401:
                self.logger.warning(
                    "Authentication error. Attempting token refresh..."
                )
                self.creds = self._authenticate()
                self.service = build('gmail', 'v1', credentials=self.creds)
            else:
                self.logger.error(f"Gmail API error (HTTP {status}): {e}")
            return []
        except Exception as e:
            self.logger.error(f"Unexpected error checking Gmail: {e}")
            return []

    # ── Message Parsing ─────────────────────────────────────────────

    def _get_full_message(self, message_id: str) -> dict | None:
        """Fetch full message details including body text."""
        try:
            return self.service.users().messages().get(
                userId='me', id=message_id, format='full'
            ).execute()
        except HttpError as e:
            self.logger.error(f"Failed to fetch message {message_id}: {e}")
            return None

    def _extract_headers(self, msg: dict) -> dict:
        """Extract commonly needed headers from message."""
        headers = {}
        for h in msg.get('payload', {}).get('headers', []):
            name = h['name'].lower()
            if name in ('from', 'to', 'subject', 'date', 'cc', 'message-id'):
                headers[name] = h['value']
        return headers

    def _extract_body(self, payload: dict) -> str:
        """
        Extract plain text body from Gmail message payload.
        Handles multipart messages by recursing into parts.
        Prefers text/plain; falls back to text/html with tag stripping.
        """
        if 'parts' in payload:
            plain_text = ""
            html_fallback = ""

            for part in payload['parts']:
                mime_type = part.get('mimeType', '')

                if mime_type == 'text/plain':
                    data = part.get('body', {}).get('data', '')
                    if data:
                        plain_text = base64.urlsafe_b64decode(data).decode(
                            'utf-8', errors='replace'
                        )
                elif mime_type == 'text/html' and not html_fallback:
                    data = part.get('body', {}).get('data', '')
                    if data:
                        html = base64.urlsafe_b64decode(data).decode(
                            'utf-8', errors='replace'
                        )
                        html_fallback = re.sub(r'<[^>]+>', '', html)
                elif mime_type.startswith('multipart/'):
                    nested = self._extract_body(part)
                    if nested:
                        return nested

            return (plain_text or html_fallback).strip()
        else:
            # Single-part message
            data = payload.get('body', {}).get('data', '')
            if data:
                return base64.urlsafe_b64decode(data).decode(
                    'utf-8', errors='replace'
                ).strip()
        return ""

    # ── Keyword Matching & Priority ─────────────────────────────────

    def _matches_keywords(self, subject: str, body: str) -> list[str]:
        """Return list of keywords found in subject or body."""
        combined = f"{subject} {body}".lower()
        return [kw for kw in self.keywords if kw.lower() in combined]

    def _assess_priority(
        self, label_ids: list, matched_keywords: list
    ) -> str:
        """Assess email priority based on labels and keyword matches."""
        high_keywords = {'urgent', 'asap', 'payment', 'deadline'}
        if any(kw.lower() in high_keywords for kw in matched_keywords):
            return 'critical'
        if 'IMPORTANT' in label_ids or matched_keywords:
            return 'high'
        return 'medium'

    # ── BaseWatcher Abstract Method: create_action_file ──────────────

    def create_action_file(self, message) -> Path | None:
        """
        Fetch full message, extract content, and write action .md file
        to Needs_Action/ with YAML frontmatter.
        """
        msg = self._get_full_message(message['id'])
        if not msg:
            return None

        headers = self._extract_headers(msg)
        body = self._extract_body(msg.get('payload', {}))
        snippet = msg.get('snippet', '')
        label_ids = msg.get('labelIds', [])
        thread_id = msg.get('threadId', '')

        # Parse sender
        sender_name, sender_email = parseaddr(headers.get('from', 'Unknown'))
        subject = headers.get('subject', 'No Subject')
        date = headers.get('date', datetime.now().isoformat())

        # Check keywords
        matched_keywords = self._matches_keywords(subject, body)
        priority = self._assess_priority(label_ids, matched_keywords)

        # Sanitize for YAML
        def yaml_safe(s: str) -> str:
            return s.replace('"', '\\"').replace('\n', ' ')

        timestamp = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")
        keywords_str = ', '.join(matched_keywords) if matched_keywords else ''

        # Truncate body for action file
        body_content = body[:5000] if body else snippet

        content = f"""---
type: email
source: gmail_watcher
from: "{yaml_safe(headers.get('from', 'Unknown'))}"
to: "{yaml_safe(headers.get('to', ''))}"
subject: "{yaml_safe(subject)}"
date: "{yaml_safe(date)}"
message_id: "{message['id']}"
thread_id: "{thread_id}"
priority: {priority}
status: pending
response_status: waiting
keywords_matched: [{keywords_str}]
created: {timestamp}
---

# Email from {sender_name or sender_email}

## Subject
{subject}

## From
{headers.get('from', 'Unknown')}

## Date
{date}

## Summary
{snippet}

## Full Content
{body_content}

## Response Options
> Check ONE box below. For custom reply, write your text in the Custom Reply section first.

- [ ] Send AI Suggested Reply
- [ ] Reply with Custom Message (write below)
- [ ] Forward to: <!-- write email address here -->
- [ ] Mark as Read & Archive (no reply needed)
- [ ] Escalate to Pending Approval

## AI Suggested Reply
> _Generating..._

## Custom Reply
> Write your custom reply below this line:

"""

        # Generate filename
        safe_id = re.sub(r'[^\w\-]', '_', message['id'])
        filepath = self.needs_action / f"EMAIL_{safe_id}.md"

        if self.dry_run:
            self.logger.info(f"[DRY RUN] Would create: {filepath.name}")
            self.logger.info(f"  From: {headers.get('from', 'Unknown')}")
            self.logger.info(f"  Subject: {subject}")
            self.logger.info(f"  Priority: {priority}")
            if matched_keywords:
                self.logger.info(f"  Keywords: {matched_keywords}")
        else:
            filepath.write_text(content, encoding='utf-8')
            self.logger.info(f"Created action file: {filepath.name}")

        # Mark as processed and persist
        self.processed_ids.add(message['id'])
        self._save_processed_ids()

        # Log the detection
        self._log_detection(message['id'], headers, priority, matched_keywords)

        return filepath

    # ── Logging ─────────────────────────────────────────────────────

    def _log_detection(
        self,
        message_id: str,
        headers: dict,
        priority: str,
        keywords: list,
    ):
        """Append a detection record to today's log file (JSONL format)."""
        today = datetime.now().strftime("%Y-%m-%d")
        log_file = self.logs_dir / f"gmail_watcher_{today}.json"

        record = {
            "timestamp": datetime.now().isoformat(),
            "action_type": "email_detected",
            "actor": "gmail_watcher",
            "message_id": message_id,
            "from": headers.get('from', ''),
            "subject": headers.get('subject', ''),
            "priority": priority,
            "keywords_matched": keywords,
            "dry_run": self.dry_run,
        }

        try:
            with open(log_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(record) + '\n')
        except Exception as e:
            self.logger.warning(f"Could not write to log file: {e}")

    # ── Run Override ────────────────────────────────────────────────

    def run(self):
        """Override base run() to add startup banner and graceful shutdown."""
        self.logger.info("=" * 60)
        self.logger.info("GMAIL WATCHER - Digital FTE Vault")
        self.logger.info("=" * 60)
        self.logger.info(f"Vault:      {self.vault_path}")
        self.logger.info(f"Query:      {self.query}")
        self.logger.info(f"Interval:   {self.check_interval}s")
        self.logger.info(f"Keywords:   {', '.join(self.keywords)}")
        self.logger.info(f"Max batch:  {self.max_results}")
        self.logger.info(f"Dry run:    {self.dry_run}")
        self.logger.info(f"Processed:  {len(self.processed_ids)} previously seen")
        self.logger.info("=" * 60)
        self.logger.info("Press Ctrl+C to stop.")
        self.logger.info("")

        try:
            super().run()
        except KeyboardInterrupt:
            self.logger.info("")
            self.logger.info("Shutting down Gmail Watcher...")
            self._save_processed_ids()
            self.logger.info(
                f"Total processed: {len(self.processed_ids)} messages"
            )
            self.logger.info("Goodbye.")


def main():
    """CLI entry point for the Gmail Watcher."""
    load_dotenv()

    parser = argparse.ArgumentParser(
        description="Gmail Watcher for Digital FTE Vault - "
                    "Monitors Gmail and creates action files.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Examples:
    uv run python watchers/gmail_watcher.py
    uv run python watchers/gmail_watcher.py --vault AI_Employee_Vault --dry-run
    uv run python watchers/gmail_watcher.py --keywords "urgent,invoice,deadline"
    uv run python watchers/gmail_watcher.py --query "is:unread from:boss@company.com"
    uv run python watchers/gmail_watcher.py --once --log-level DEBUG
        """,
    )

    parser.add_argument(
        "--vault",
        default=os.getenv("GMAIL_VAULT_PATH", "AI_Employee_Vault"),
        help="Path to the vault directory (default: AI_Employee_Vault)",
    )
    parser.add_argument(
        "--credentials",
        default=os.getenv("GMAIL_CREDENTIALS_PATH", "credentials.json"),
        help="Path to credentials.json",
    )
    parser.add_argument(
        "--token",
        default=os.getenv("GMAIL_TOKEN_PATH", "token.json"),
        help="Path to token.json",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=int(os.getenv("GMAIL_CHECK_INTERVAL", "120")),
        help="Check interval in seconds (default: 120)",
    )
    parser.add_argument(
        "--keywords",
        default=os.getenv("GMAIL_KEYWORDS", None),
        help="Comma-separated keywords to match",
    )
    parser.add_argument(
        "--query",
        default=os.getenv("GMAIL_QUERY", "is:unread"),
        help="Gmail search query (default: 'is:unread')",
    )
    parser.add_argument(
        "--max-results",
        type=int,
        default=int(os.getenv("GMAIL_MAX_RESULTS", "50")),
        help="Max messages per batch (default: 50)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=os.getenv("DRY_RUN", "false").lower() == "true",
        help="Don't create files, just log what would be created",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Check once and exit (don't loop)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level (default: INFO)",
    )

    args = parser.parse_args()

    # Configure logging
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format='%(asctime)s [%(name)s] %(levelname)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
        handlers=[logging.StreamHandler(sys.stdout)],
    )

    # Parse keywords
    keywords = None
    if args.keywords:
        keywords = [k.strip() for k in args.keywords.split(',') if k.strip()]

    # Fix Windows encoding
    if sys.platform == 'win32' and hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')

    # Create and run watcher
    watcher = GmailWatcher(
        vault_path=args.vault,
        credentials_path=args.credentials,
        token_path=args.token,
        check_interval=args.interval,
        keywords=keywords,
        query=args.query,
        max_results=args.max_results,
        dry_run=args.dry_run,
    )

    if args.once:
        items = watcher.check_for_updates()
        for item in items:
            watcher.create_action_file(item)
        logging.getLogger("GmailWatcher").info(
            f"Single check complete. Found {len(items)} new message(s)."
        )
    else:
        watcher.run()


if __name__ == "__main__":
    main()
