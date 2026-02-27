# Twitter/X Setup Guide

This guide explains how to set up Chrome CDP for Twitter/X posting with the AI Employee.

## Prerequisites

- Google Chrome installed
- Python environment set up (`uv sync` completed)
- Twitter/X account

## Step 1: Start Chrome with CDP

Open a terminal and run:

**Windows (PowerShell):**
```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="$env:USERPROFILE\ChromeAutomationProfile"
```

**Alternative (using helper script):**
```bash
uv run python scripts/chrome_cdp_helper.py
```

## Step 2: Login to Twitter/X

1. In the Chrome window that opened, navigate to `https://x.com`
2. Log in with your Twitter/X credentials
3. Complete any 2FA if required
4. **Keep this Chrome window open** (don't close it)

## Step 3: Verify Login

Run a dry-run test:

```bash
uv run python .claude/skills/twitter-manager/scripts/twitter_poster.py --dry-run --content "Test post from AI Employee"
```

You should see:
```
[DRY RUN] Would post to Twitter/X:
Test post from AI Employee
```

## Step 4: Enable the Monitor (Optional)

The Twitter approval monitor is added to PM2 but starts in dry-run mode.

To enable live posting:

1. Edit `ecosystem.config.js`
2. Change `TWITTER_DRY_RUN: "true"` to `TWITTER_DRY_RUN: "false"`
3. Restart PM2: `pm2 restart twitter-approval-monitor`

## How Posting Works

1. **Create content**: Claude generates tweet content
2. **Approval file**: Created in `Pending_Approval/TWITTER_POST_*.md`
3. **Human review**: You review and move to `Approved/`
4. **Auto-post**: Monitor detects and posts via CDP
5. **Archive**: File moved to `Done/`

## Approval File Format

```markdown
---
type: twitter_post
status: pending
created: 2026-02-13T10:00:00Z
---

# Twitter Post

## Content

Just shipped a new feature! Building the future of AI-powered automation.

#AI #Automation #BuildInPublic

## To Approve

Move this file to /Approved/
```

## Troubleshooting

### "Could not connect to Chrome"
- Make sure Chrome is running with `--remote-debugging-port=9222`
- Check if port 9222 is in use: `netstat -an | findstr 9222`

### "Not logged in"
- Open the Chrome window and verify you're logged into X.com
- Re-login if session expired

### Post button not found
- X.com may have updated their UI
- Check the twitter_poster.py for selector updates
- Report issues at https://github.com/anthropics/claude-code/issues

## Security Notes

- The Chrome profile stores your session cookies
- Keep the `ChromeAutomationProfile` folder secure
- Use a separate Twitter account for testing
- Never commit session data to git

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `TWITTER_DRY_RUN` | `true` | Set to `false` to enable real posting |
| `CHROME_CDP_PORT` | `9222` | CDP port for Chrome |
