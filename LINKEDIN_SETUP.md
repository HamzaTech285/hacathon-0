# LinkedIn Auto-Posting Setup Guide

This guide explains how to set up LinkedIn auto-posting via Chrome DevTools Protocol (CDP).

## How It Works

The LinkedIn poster uses **Playwright** to connect to an already-running Chrome browser via CDP. This means:
- You log into LinkedIn normally in Chrome
- The automation reuses your existing session (no separate login needed)
- Posts are created using fast copy-paste (not keystroke simulation)

## Step 1: Install Chrome

Ensure Google Chrome is installed at one of these paths:
- `C:\Program Files\Google\Chrome\Application\chrome.exe` (Windows)
- `/Applications/Google Chrome.app` (macOS)
- `google-chrome` (Linux)

## Step 2: Start Chrome with CDP

Start Chrome with remote debugging enabled. This creates a **separate Chrome profile** for automation.

### Windows

```batch
"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="%USERPROFILE%\ChromeAutomationProfile" --start-maximized
```

Or create a shortcut/batch file `START_AUTOMATION_CHROME.bat`:
```batch
@echo off
start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" ^
    --remote-debugging-port=9222 ^
    --user-data-dir="%USERPROFILE%\ChromeAutomationProfile" ^
    --start-maximized
echo Chrome CDP started on port 9222
```

### macOS

```bash
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome \
    --remote-debugging-port=9222 \
    --user-data-dir="$HOME/ChromeAutomationProfile"
```

### Linux

```bash
google-chrome --remote-debugging-port=9222 \
    --user-data-dir="$HOME/ChromeAutomationProfile"
```

## Step 3: Log Into LinkedIn

1. In the Chrome window that opened (with CDP), go to https://www.linkedin.com
2. Log in with your LinkedIn credentials
3. Make sure you stay logged in (check "Remember me")
4. You can close tabs but **don't close Chrome itself**

## Step 4: Test the Poster

```bash
# Dry run (preview without posting)
uv run python .claude/skills/linkedin-manager/scripts/linkedin_poster.py "Test post from Digital FTE" --dry-run

# Live post (will actually publish)
uv run python .claude/skills/linkedin-manager/scripts/linkedin_poster.py "My first automated post!" --live
```

## Step 5: Update Your LinkedIn Profile URL

Edit `.claude/skills/linkedin-manager/scripts/linkedin_poster.py` and update line ~59:
```python
LINKEDIN_CREATE_POST_URL = "https://www.linkedin.com/in/YOUR-PROFILE-SLUG/overlay/create-post/"
```

Replace `YOUR-PROFILE-SLUG` with your actual LinkedIn URL slug.

## Approval Workflow

Posts go through human-in-the-loop approval:

1. The LinkedIn skill creates a post draft in `Pending_Approval/SOCIAL_linkedin_*.md`
2. You review the draft in Obsidian
3. Move the file to `Approved/` to publish, or `Rejected/` to discard
4. The approval monitor (`linkedin_approval_monitor.py`) detects the move and posts

## Environment Variables

Add to `.env`:
```
LINKEDIN_DRY_RUN=true         # Set to false for live posting
LINKEDIN_SESSION_COOKIE=      # Not needed with CDP approach
```

## Troubleshooting

### "Chrome CDP not detected on port 9222"
- Make sure you started Chrome with `--remote-debugging-port=9222`
- Check if another Chrome instance is using port 9222
- Try: `netstat -an | findstr 9222` (Windows) or `lsof -i :9222` (macOS/Linux)

### "Error: Playwright not installed"
```bash
uv sync
uv run playwright install chromium
```

### Posts not appearing on LinkedIn
- Check that you're logged into LinkedIn in the CDP Chrome window
- Check that `LINKEDIN_DRY_RUN` is set to `false`
- Look at the debug screenshot saved as `linkedin_error_debug.png`

### "automation_helpers.py not found"
- The file should be at `.claude/skills/linkedin-manager/scripts/automation_helpers.py`
- Make sure you're running from the project root directory
