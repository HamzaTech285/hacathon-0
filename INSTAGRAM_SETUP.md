# Instagram Setup Guide

This guide explains how to set up Chrome CDP for Instagram posting with the AI Employee.

## Prerequisites

- Google Chrome installed
- Python environment set up (`uv sync` completed)
- Instagram account
- Pillow library for image generation (included in dependencies)

## Important Note

Instagram is primarily a visual platform. The AI Employee **automatically generates images** from your text content using Pillow.

## Step 1: Start Chrome with CDP

Open a terminal and run:

**Windows (PowerShell):**
```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="$env:USERPROFILE\ChromeAutomationProfile"
```

## Step 2: Login to Instagram

1. Navigate to `https://instagram.com`
2. Log in with your Instagram credentials
3. Complete any 2FA if required
4. **Keep Chrome window open**

## Step 3: Verify Login

```bash
uv run python .claude/skills/facebook-instagram-manager/scripts/instagram_poster_v2.py --dry-run --content "Test caption"
```

## Step 4: Enable the Monitor

To enable live posting:

1. Edit `ecosystem.config.js`
2. Change `INSTAGRAM_DRY_RUN: "true"` to `INSTAGRAM_DRY_RUN: "false"`
3. Restart: `pm2 restart instagram-approval-monitor`

## How It Works

### Image Generation

The AI Employee **automatically creates** a 1080x1080 image with:

1. **Gradient background** (6 themes: Midnight Purple, Ocean Blue, Sunset Orange, etc.)
2. **Your text content** centered on the image
3. **Professional styling** suitable for Instagram

You can also provide your own image by adding an `image_path` field to the approval file.

### Posting Flow

1. Claude generates caption text
2. Approval file created in `Pending_Approval/INSTAGRAM_POST_*.md`
3. You review and move to `Approved/`
4. Monitor generates image (if not provided)
5. Monitor uploads to Instagram via CDP
6. File moved to `Done/`

## Approval File Format

```markdown
---
type: instagram_post
status: pending
created: 2026-02-13T10:00:00Z
---

# Instagram Post

## Caption

Building the future of AI automation, one line of code at a time.

#AI #Automation #Tech #BuildInPublic #Startup

## Image

Auto-generated from caption (or provide image_path)

## To Approve

Move this file to /Approved/
```

### With Custom Image

```markdown
---
type: instagram_post
image_path: AI_Employee_Vault/Inbox/my_image.jpg
status: pending
---

# Instagram Post

## Caption

Check out this amazing view!
```

## Image Generation Themes

| Theme | Colors |
|-------|--------|
| Midnight Purple | Deep purple to blue gradient |
| Ocean Blue | Blue to cyan gradient |
| Sunset Orange | Orange to pink gradient |
| Forest Green | Green to teal gradient |
| Rose Gold | Pink to gold gradient |
| Deep Space | Dark purple to black gradient |

## Troubleshooting

### "Create button not found"
- Instagram web UI varies by device/viewport
- Try resizing browser window
- The poster has multiple fallback selectors

### Image upload fails
- Ensure image is valid JPG/PNG
- Instagram requires specific dimensions (1080x1080 recommended)
- Check network connectivity

### Account restricted
- Instagram actively detects automation
- Posting too frequently triggers restrictions
- Use sparingly and naturally

## Security Notes

- Instagram is aggressive about detecting bots
- Use a test/secondary account during development
- Space out posts (don't bulk post)
- Keep session data secure

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `INSTAGRAM_DRY_RUN` | `true` | Set to `false` for real posting |
| `CHROME_CDP_PORT` | `9222` | CDP port |

## Dependencies

The image generation requires Pillow:

```bash
uv add pillow
```

This is already included in `pyproject.toml`.
