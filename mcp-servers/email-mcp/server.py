#!/usr/bin/env python3
"""
Email MCP Server for Digital FTE Vault

Provides email capabilities via Gmail API through the Model Context Protocol (MCP).
Communicates via stdio using JSON-RPC format.

Tools:
    - send_email: Send an email via Gmail
    - draft_email: Create a draft email in Gmail
    - search_emails: Search Gmail inbox

Requirements:
    - token.json with gmail.send and gmail.readonly scopes
    - Run setup_gmail_auth.py first if token doesn't exist

Usage:
    uv run python mcp-servers/email-mcp/server.py
"""

import base64
import json
import sys
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Project root for finding token.json
PROJECT_ROOT = Path(__file__).parent.parent.parent

SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.send',
]

# MCP Protocol version
PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "email-mcp"
SERVER_VERSION = "1.0.0"


def get_gmail_service():
    """Build and return Gmail API service using token.json."""
    token_path = PROJECT_ROOT / "token.json"

    if not token_path.exists():
        raise FileNotFoundError(
            f"token.json not found at {token_path}. "
            "Run: uv run python watchers/setup_gmail_auth.py"
        )

    creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_path.write_text(creds.to_json())

    if not creds.valid:
        raise ValueError(
            "Invalid credentials. Re-run: uv run python watchers/setup_gmail_auth.py"
        )

    return build('gmail', 'v1', credentials=creds)


def send_email(to: str, subject: str, body: str, cc: str = "", bcc: str = "") -> dict:
    """Send an email via Gmail API."""
    service = get_gmail_service()

    message = MIMEMultipart()
    message['to'] = to
    message['subject'] = subject
    if cc:
        message['cc'] = cc
    if bcc:
        message['bcc'] = bcc

    message.attach(MIMEText(body, 'plain'))

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')

    try:
        result = service.users().messages().send(
            userId='me', body={'raw': raw}
        ).execute()

        return {
            "success": True,
            "message_id": result.get('id', ''),
            "thread_id": result.get('threadId', ''),
            "to": to,
            "subject": subject,
        }
    except HttpError as e:
        return {
            "success": False,
            "error": str(e),
            "to": to,
            "subject": subject,
        }


def draft_email(to: str, subject: str, body: str) -> dict:
    """Create a draft email in Gmail (safer - for review before sending)."""
    service = get_gmail_service()

    message = MIMEText(body)
    message['to'] = to
    message['subject'] = subject

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')

    try:
        draft = service.users().drafts().create(
            userId='me', body={'message': {'raw': raw}}
        ).execute()

        return {
            "success": True,
            "draft_id": draft.get('id', ''),
            "message_id": draft.get('message', {}).get('id', ''),
            "to": to,
            "subject": subject,
        }
    except HttpError as e:
        return {
            "success": False,
            "error": str(e),
        }


def search_emails(query: str, max_results: int = 10) -> dict:
    """Search Gmail inbox."""
    service = get_gmail_service()

    try:
        results = service.users().messages().list(
            userId='me', q=query, maxResults=max_results
        ).execute()

        messages = results.get('messages', [])
        email_list = []

        for msg in messages[:max_results]:
            full = service.users().messages().get(
                userId='me', id=msg['id'], format='metadata',
                metadataHeaders=['From', 'To', 'Subject', 'Date']
            ).execute()

            headers = {}
            for h in full.get('payload', {}).get('headers', []):
                headers[h['name'].lower()] = h['value']

            email_list.append({
                "id": msg['id'],
                "thread_id": full.get('threadId', ''),
                "from": headers.get('from', ''),
                "to": headers.get('to', ''),
                "subject": headers.get('subject', ''),
                "date": headers.get('date', ''),
                "snippet": full.get('snippet', ''),
            })

        return {
            "success": True,
            "count": len(email_list),
            "query": query,
            "emails": email_list,
        }
    except HttpError as e:
        return {
            "success": False,
            "error": str(e),
        }


# ── MCP Protocol Handler ───────────────────────────────────────

def handle_initialize(params: dict) -> dict:
    """Handle MCP initialize request."""
    return {
        "protocolVersion": PROTOCOL_VERSION,
        "capabilities": {
            "tools": {},
        },
        "serverInfo": {
            "name": SERVER_NAME,
            "version": SERVER_VERSION,
        },
    }


def handle_tools_list() -> dict:
    """Handle MCP tools/list request."""
    return {
        "tools": [
            {
                "name": "send_email",
                "description": "Send an email via Gmail API. Requires human approval for new contacts.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "to": {
                            "type": "string",
                            "description": "Recipient email address",
                        },
                        "subject": {
                            "type": "string",
                            "description": "Email subject line",
                        },
                        "body": {
                            "type": "string",
                            "description": "Email body text (plain text)",
                        },
                        "cc": {
                            "type": "string",
                            "description": "CC recipients (comma-separated)",
                        },
                        "bcc": {
                            "type": "string",
                            "description": "BCC recipients (comma-separated)",
                        },
                    },
                    "required": ["to", "subject", "body"],
                },
            },
            {
                "name": "draft_email",
                "description": "Create a draft email in Gmail for review before sending.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "to": {
                            "type": "string",
                            "description": "Recipient email address",
                        },
                        "subject": {
                            "type": "string",
                            "description": "Email subject line",
                        },
                        "body": {
                            "type": "string",
                            "description": "Email body text (plain text)",
                        },
                    },
                    "required": ["to", "subject", "body"],
                },
            },
            {
                "name": "search_emails",
                "description": "Search Gmail inbox using Gmail search syntax.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Gmail search query (e.g., 'from:boss@company.com is:unread')",
                        },
                        "max_results": {
                            "type": "integer",
                            "description": "Maximum number of results (default: 10)",
                        },
                    },
                    "required": ["query"],
                },
            },
        ]
    }


def handle_tools_call(params: dict) -> dict:
    """Handle MCP tools/call request."""
    tool_name = params.get("name", "")
    args = params.get("arguments", {})

    if tool_name == "send_email":
        result = send_email(
            to=args["to"],
            subject=args["subject"],
            body=args["body"],
            cc=args.get("cc", ""),
            bcc=args.get("bcc", ""),
        )
    elif tool_name == "draft_email":
        result = draft_email(
            to=args["to"],
            subject=args["subject"],
            body=args["body"],
        )
    elif tool_name == "search_emails":
        result = search_emails(
            query=args["query"],
            max_results=args.get("max_results", 10),
        )
    else:
        result = {"error": f"Unknown tool: {tool_name}"}

    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(result, indent=2),
            }
        ]
    }


def main():
    """MCP server main loop - reads JSON-RPC from stdin, writes to stdout."""
    # Ensure stdout is not buffered
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')

    sys.stderr.write(f"[{SERVER_NAME}] Starting MCP server v{SERVER_VERSION}\n")
    sys.stderr.flush()

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue

        try:
            request = json.loads(line)
        except json.JSONDecodeError as e:
            sys.stderr.write(f"[{SERVER_NAME}] Invalid JSON: {e}\n")
            sys.stderr.flush()
            continue

        method = request.get("method", "")
        params = request.get("params", {})
        request_id = request.get("id")

        try:
            if method == "initialize":
                result = handle_initialize(params)
            elif method == "notifications/initialized":
                continue  # No response needed for notifications
            elif method == "tools/list":
                result = handle_tools_list()
            elif method == "tools/call":
                result = handle_tools_call(params)
            else:
                result = {"error": f"Unknown method: {method}"}
        except Exception as e:
            sys.stderr.write(f"[{SERVER_NAME}] Error handling {method}: {e}\n")
            sys.stderr.flush()
            response = {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {
                    "code": -32603,
                    "message": str(e),
                },
            }
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
            continue

        if request_id is not None:
            response = {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": result,
            }
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
