#!/usr/bin/env python3
"""
MCP HTTP Client for Email Sending

Provides a simple Python interface to the Email MCP server's Gmail API
capabilities. Used by approval monitors to send emails after human approval.

Can also call the Gmail API directly as a fallback when the MCP server
is not running.
"""

import base64
import json
import sys
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path

# Project root for finding token.json
PROJECT_ROOT = Path(__file__).parent.parent


class EmailMCPClient:
    """
    Client for sending emails via Gmail API.
    Used by email_approval_monitor.py after human approval.
    """

    def __init__(self):
        self.service = None
        self._init_gmail()

    def _init_gmail(self):
        """Initialize Gmail API service from token.json."""
        try:
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build

            token_path = PROJECT_ROOT / "token.json"
            if not token_path.exists():
                print(f"[WARNING] token.json not found at {token_path}")
                return

            scopes = [
                'https://www.googleapis.com/auth/gmail.readonly',
                'https://www.googleapis.com/auth/gmail.send',
            ]

            creds = Credentials.from_authorized_user_file(str(token_path), scopes)

            if creds.expired and creds.refresh_token:
                creds.refresh(Request())
                token_path.write_text(creds.to_json())

            if creds.valid:
                self.service = build('gmail', 'v1', credentials=creds)
                print("[OK] Gmail API initialized for email sending")
            else:
                print("[WARNING] Invalid Gmail credentials. Re-run setup_gmail_auth.py")

        except ImportError:
            print("[WARNING] Google API libraries not installed. Run: uv sync")
        except Exception as e:
            print(f"[WARNING] Gmail init failed: {e}")

    def send_email(self, to: str, subject: str, body: str, cc: str = "", bcc: str = "") -> dict:
        """
        Send an email via Gmail API.

        Args:
            to: Recipient email address
            subject: Email subject
            body: Email body (plain text)
            cc: CC recipients (comma-separated)
            bcc: BCC recipients (comma-separated)

        Returns:
            dict with success status and message_id or error
        """
        if not self.service:
            return {"success": False, "error": "Gmail API not initialized"}

        try:
            message = MIMEMultipart()
            message['to'] = to
            message['subject'] = subject
            if cc:
                message['cc'] = cc
            if bcc:
                message['bcc'] = bcc

            message.attach(MIMEText(body, 'plain'))
            raw = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')

            result = self.service.users().messages().send(
                userId='me', body={'raw': raw}
            ).execute()

            return {
                "success": True,
                "message_id": result.get('id', ''),
                "thread_id": result.get('threadId', ''),
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def create_draft(self, to: str, subject: str, body: str) -> dict:
        """Create a draft email in Gmail."""
        if not self.service:
            return {"success": False, "error": "Gmail API not initialized"}

        try:
            message = MIMEText(body)
            message['to'] = to
            message['subject'] = subject
            raw = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')

            draft = self.service.users().drafts().create(
                userId='me', body={'message': {'raw': raw}}
            ).execute()

            return {
                "success": True,
                "draft_id": draft.get('id', ''),
            }
        except Exception as e:
            return {"success": False, "error": str(e)}


if __name__ == "__main__":
    # Quick test
    client = EmailMCPClient()
    if client.service:
        print("EmailMCPClient ready. Use client.send_email() or client.create_draft()")
    else:
        print("EmailMCPClient not ready. Check token.json and credentials.")
