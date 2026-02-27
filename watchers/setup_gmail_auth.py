#!/usr/bin/env python3
"""
Gmail OAuth2 Setup Script for Digital FTE.

Run this once to authorize the application with your Gmail account.
It opens a browser window for Google OAuth consent, then saves
a token.json file for subsequent use by the Gmail Watcher.

Usage:
    uv run python watchers/setup_gmail_auth.py
    uv run python watchers/setup_gmail_auth.py --credentials path/to/credentials.json
    uv run python watchers/setup_gmail_auth.py --token path/to/token.json
"""

import argparse
import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.send',
]


def setup_oauth(credentials_path: str, token_path: str) -> Credentials:
    """
    Run the OAuth2 flow.

    1. Check if token.json already exists and is valid
    2. If expired, attempt to refresh
    3. If no token, run the full browser-based consent flow
    4. Save token.json for future use
    """
    creds = None
    token_file = Path(token_path)
    creds_file = Path(credentials_path)

    if not creds_file.exists():
        print(f"ERROR: '{credentials_path}' not found.")
        print()
        print("To get this file:")
        print("  1. Go to https://console.cloud.google.com/")
        print("  2. Create a project and enable the Gmail API")
        print("  3. Go to APIs & Services > Credentials")
        print("  4. Create OAuth client ID (Desktop app type)")
        print("  5. Download the JSON and save as 'credentials.json'")
        print()
        print("See GMAIL_SETUP.md for detailed instructions.")
        sys.exit(1)

    # Check for existing token
    if token_file.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
        except Exception as e:
            print(f"Warning: Could not load existing token: {e}")
            creds = None

    # If token is expired, try to refresh
    if creds and creds.expired and creds.refresh_token:
        print("Token expired. Refreshing...")
        try:
            creds.refresh(Request())
            token_file.write_text(creds.to_json())
            print(f"Token refreshed and saved to '{token_path}'")
            return creds
        except Exception as e:
            print(f"Token refresh failed: {e}")
            print("Will run full OAuth flow...")
            creds = None

    if creds and creds.valid:
        print(f"Token is already valid. Stored at '{token_path}'")
        print("No action needed. The Gmail Watcher can use this token.")
        return creds

    # Run full OAuth flow
    print("Opening browser for Google OAuth consent...")
    print("Please authorize the application with your Gmail account.")
    print()

    flow = InstalledAppFlow.from_client_secrets_file(str(creds_file), SCOPES)
    creds = flow.run_local_server(port=0)

    # Save token
    token_file.write_text(creds.to_json())
    print()
    print(f"Token saved to '{token_path}'")
    print("Setup complete! You can now run the Gmail Watcher:")
    print()
    print("  uv run python watchers/gmail_watcher.py --once")
    print("  uv run python watchers/gmail_watcher.py")

    return creds


def main():
    parser = argparse.ArgumentParser(
        description="Gmail OAuth2 Setup for Digital FTE",
        epilog="See GMAIL_SETUP.md for detailed Google Cloud Console instructions."
    )
    parser.add_argument(
        "--credentials", default="credentials.json",
        help="Path to credentials.json from Google Cloud Console (default: credentials.json)"
    )
    parser.add_argument(
        "--token", default="token.json",
        help="Path to save/load token.json (default: token.json)"
    )
    args = parser.parse_args()

    setup_oauth(args.credentials, args.token)


if __name__ == "__main__":
    main()
