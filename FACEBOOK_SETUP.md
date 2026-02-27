# Facebook Setup Guide

This guide explains how to set up Chrome CDP for Facebook posting with the AI Employee.

## Prerequisites

- Google Chrome installed
- Python environment set up (`uv sync` completed)
- Facebook account

## Step 1: Start Chrome with CDP

Open a terminal and run:

**Windows (PowerShell):**
```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="$env:USERPROFILE\ChromeAutomationProfile"
```

## Step 2: Login to Facebook

1. In the Chrome window that opened, navigate to `https://facebook.com`
2. Log in with your Facebook credentials
3. Complete any 2FA if required
4. **Keep this Chrome window open**

## Step 3: Verify Login

Run a dry-run test:

```bash
uv run python .claude/skills/facebook-instagram-manager/scripts/facebook_poster_v2.py --dry-run --content "Test post"
```

## Step 4: Enable the Monitor

The Facebook approval monitor is in dry-run mode by default.

To enable live posting:

1. Edit `ecosystem.config.js`
2. Change `FACEBOOK_DRY_RUN: "true"` to `FACEBOOK_DRY_RUN: "false"`
3. Restart: `pm2 restart facebook-approval-monitor`

## How Posting Works

1. Claude generates Facebook post content
2. Approval file created in `Pending_Approval/FACEBOOK_POST_*.md`
3. You review and move to `Approved/`
4. Monitor posts via CDP
5. File moved to `Done/`

## Approval File Format

```markdown
---
type: facebook_post
status: pending
created: 2026-02-13T10:00:00Z
---

# Facebook Post

## Content

Excited to announce our new AI-powered features!

## To Approve

Move this file to /Approved/
```

## Troubleshooting

### "Could not find composer"
- Facebook's UI changes frequently
- The poster uses multiple fallback selectors
- Try refreshing the Facebook page in the CDP Chrome

### Post not appearing
- Check if Facebook blocked the post (spam detection)
- Try posting manually to verify account status

## Security Notes

- Use a dedicated Facebook Page or test account
- Keep session data secure
- Facebook actively detects automation - use sparingly

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `FACEBOOK_DRY_RUN` | `true` | Set to `false` for real posting |
| `CHROME_CDP_PORT` | `9222` | CDP port |
