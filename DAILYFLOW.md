# Daily Flow - Digital FTE AI Employee

This document explains how the AI Employee operates on a daily basis and how all components work together.

---

## Quick Start

### Start Everything
```bash
cd C:\Digital-FTE-Vault
pm2 start ecosystem.config.js
pm2 status  # Verify all 12 processes are online
```

### Stop Everything
```bash
pm2 stop all
```

### Check Status
```bash
pm2 status          # Process overview
pm2 logs --lines 50 # Recent activity
pm2 monit           # Real-time monitoring
```

---

## System Architecture Flow

```
                           EXTERNAL WORLD
    ┌──────────────────────────────────────────────────────────┐
    │  Gmail  │  WhatsApp  │  LinkedIn  │  Odoo  │  Filesystem │
    └────┬────────┬───────────┬──────────┬──────────┬──────────┘
         │        │           │          │          │
         v        v           v          v          v
    ┌─────────────────────────────────────────────────────────┐
    │               PERCEPTION LAYER (Watchers)                │
    │  gmail-watcher │ whatsapp-watcher │ filesystem-watcher   │
    │       │ odoo-watcher │ linkedin-approval-monitor │       │
    └──────────────────────────┬───────────────────────────────┘
                               │
                               │ Creates .md files
                               v
    ┌─────────────────────────────────────────────────────────┐
    │                    OBSIDIAN VAULT                        │
    │  ┌────────────┐  ┌─────────────────┐  ┌──────────────┐  │
    │  │Needs_Action│→ │Pending_Approval │→ │   Approved   │  │
    │  └────────────┘  └─────────────────┘  └──────────────┘  │
    │         │               ↑                    │           │
    │         │               │                    │           │
    │         v               │                    v           │
    │  ┌─────────────┐        │           ┌──────────────┐    │
    │  │auto-approver│────────┘           │    Done      │    │
    │  └─────────────┘                    └──────────────┘    │
    └─────────────────────────────────────────────────────────┘
                               │
                               │ File moved to Approved/
                               v
    ┌─────────────────────────────────────────────────────────┐
    │               ACTION LAYER (Monitors)                    │
    │  email-approval-monitor │ linkedin-approval-monitor      │
    │  twitter-approval-monitor │ facebook-approval-monitor    │
    └──────────────────────────┬──────────────────────────────┘
                               │
                               │ Execute via MCP/CDP
                               v
    ┌─────────────────────────────────────────────────────────┐
    │                    EXTERNAL ACTIONS                      │
    │   Send Email │ Post LinkedIn │ Tweet │ Create Invoice    │
    └─────────────────────────────────────────────────────────┘
```

---

## Daily Operation Timeline

### Automatic (24/7)

| Time | Process | Action |
|------|---------|--------|
| Continuous | gmail-watcher | Checks inbox every 2 min, creates EMAIL_*.md |
| Continuous | whatsapp-watcher | Monitors chats every 30s, creates WHATSAPP_*.md |
| Continuous | filesystem-watcher | Event-driven, watches Inbox/ folder |
| Continuous | odoo-watcher | Checks invoices every 5 min, creates ODOO_*.md |
| Continuous | auto-approver | Processes Needs_Action/ files via LLM |
| Continuous | All monitors | Watch Approved/ folder, execute when files appear |
| 8:00 AM | daily-review | Generates daily plan and summary |
| Monday 7 AM | weekly-briefing | Generates CEO briefing |

### Manual (Human Tasks)

| When | Task | How |
|------|------|-----|
| Morning | Check Dashboard | Open `AI_Employee_Vault/Dashboard.md` in Obsidian |
| As needed | Review approvals | Check `Pending_Approval/` folder |
| As needed | Approve action | Move file from `Pending_Approval/` to `Approved/` |
| As needed | Reject action | Move file from `Pending_Approval/` to `Rejected/` |
| Weekly | Review logs | Check `Logs/YYYY-MM-DD.json` files |

---

## The 12 PM2 Processes

| # | Process | Purpose | Interval |
|---|---------|---------|----------|
| 1 | gmail-watcher | Monitor Gmail for new emails | 120s |
| 2 | filesystem-watcher | Monitor Inbox/ for new files | Event |
| 3 | whatsapp-watcher | Monitor WhatsApp Web | 30s |
| 4 | odoo-watcher | Monitor Odoo invoices/payments | 300s |
| 5 | auto-approver | LLM-based triage of Needs_Action/ | 60s |
| 6 | linkedin-approval-monitor | Execute approved LinkedIn posts | 30s |
| 7 | email-approval-monitor | Execute approved email sends | 30s |
| 8 | twitter-approval-monitor | Execute approved tweets | 30s |
| 9 | facebook-approval-monitor | Execute approved FB posts | 30s |
| 10 | instagram-approval-monitor | Execute approved IG posts | 30s |
| 11 | daily-review | Generate daily plan (cron 8 AM) | Cron |
| 12 | weekly-briefing | CEO briefing (cron Monday 7 AM) | Cron |

---

## File Flow Example: Email Reply

```
1. New email arrives in Gmail
   │
   v
2. gmail-watcher creates:
   Needs_Action/EMAIL_john_smith_2026-02-13_103045.md
   │
   v
3. auto-approver reads file, analyzes with LLM
   - Creates draft reply
   - Moves to Pending_Approval/
   │
   v
4. FILE NOW IN: Pending_Approval/EMAIL_REPLY_john_smith_*.md
   │
   v
5. Human opens Obsidian, reviews draft
   - APPROVE: Move to Approved/
   - REJECT: Move to Rejected/
   │
   v
6. email-approval-monitor detects file in Approved/
   - Sends email via Gmail API (MCP)
   - Logs action to Logs/2026-02-13.json
   - Moves file to Done/
   │
   v
7. COMPLETE: Email sent, file archived in Done/
```

---

## File Flow Example: LinkedIn Post

```
1. User runs: /linkedin "Exciting news about AI..."
   │
   v
2. Skill creates:
   Pending_Approval/LINKEDIN_post_2026-02-13_103045.md
   │
   v
3. Human reviews post in Obsidian
   - Move to Approved/ to publish
   │
   v
4. linkedin-approval-monitor detects file
   - Opens Chrome CDP session
   - Pastes content to LinkedIn
   - Clicks Post button
   - Logs to Logs/2026-02-13.json
   - Moves to Done/
   │
   v
5. COMPLETE: Post published on LinkedIn
```

---

## Approval File Format

All approval files use YAML frontmatter:

```yaml
---
type: approval_request
action: email_send
created: 2026-02-13T10:30:00Z
expires: 2026-02-14T10:30:00Z
status: pending
risk_level: low
---

## Action Details
To: client@example.com
Subject: Follow-up on our meeting

## Content
[Draft email content here]

## To Approve
Move this file to /Approved folder.

## To Reject
Move this file to /Rejected folder.
```

---

## Key Vault Folders

| Folder | Purpose | Who Writes | Who Reads |
|--------|---------|------------|-----------|
| `Inbox/` | Drop folder for incoming files | Human | filesystem-watcher |
| `Needs_Action/` | Items requiring processing | Watchers | auto-approver |
| `Pending_Approval/` | Items awaiting human review | auto-approver | Human |
| `Approved/` | Human-approved actions | Human | Monitors |
| `Rejected/` | Human-rejected actions | Human | Archive |
| `Done/` | Completed items | Monitors | Archive |
| `Plans/` | Execution plans | Claude Code | Human |
| `Logs/` | Audit trail (JSON) | All processes | Auditor |
| `Briefings/` | CEO briefings | weekly-briefing | Human |
| `Accounting/` | Financial data | Odoo watcher | Claude Code |

---

## Common Commands

### PM2 Management
```bash
pm2 status                    # Check all processes
pm2 logs gmail-watcher        # Watch specific process
pm2 restart gmail-watcher     # Restart one process
pm2 restart all               # Restart everything
pm2 stop all                  # Stop everything
pm2 delete all                # Remove all processes
```

### Run Skills Manually
```bash
# Daily review
uv run python .claude/skills/daily-review/scripts/daily_review_generator.py

# Weekly briefing
uv run python .claude/skills/weekly-briefing/scripts/generate_briefing.py

# Health check
uv run python scripts/health_check.py --update-dashboard
```

### Run Watchers Standalone (for testing)
```bash
uv run python watchers/gmail_watcher.py
uv run python watchers/odoo_watcher.py
uv run python watchers/filesystem_watcher.py
```

### Ralph Wiggum (Autonomous Loop)
```bash
# Run Ralph with sample tasks
uv run python .claude/skills/ralph/scripts/ralph_orchestrator.py

# Check Ralph state
type ralph\state.json

# Reset Ralph state
del ralph\state.json
```

---

## Troubleshooting

### Process Not Running
```bash
pm2 status                    # Check status
pm2 logs <process-name>       # Check for errors
pm2 restart <process-name>    # Try restart
```

### Files Not Processing
1. Check `DRY_RUN` in `.env` is `false`
2. Check vault path is correct
3. Run watcher manually to see errors

### Gmail Auth Issues
```bash
# Re-authenticate
del token.json
uv run python watchers/gmail_watcher.py  # Opens browser for OAuth
```

### WhatsApp Session Expired
```bash
pm2 stop whatsapp-watcher
# Run with visible browser to scan QR code:
uv run python watchers/whatsapp_watcher_playwright.py --no-headless
# Scan QR code on phone
# Then restart:
pm2 start whatsapp-watcher
```

### Odoo Connection Failed
```bash
# Check Docker containers
docker ps | findstr odoo

# Restart Odoo
docker restart odoo

# Test connection
uv run python -c "from watchers.odoo_watcher import OdooClient; c=OdooClient(); print(c.uid)"
```

---

## Daily Checklist

### Morning (2 minutes)
- [ ] `pm2 status` - All 12 processes online?
- [ ] Open `Dashboard.md` in Obsidian
- [ ] Check `Pending_Approval/` for items needing review

### Throughout Day (as needed)
- [ ] Review and approve/reject items in `Pending_Approval/`
- [ ] Add files to `Inbox/` for processing
- [ ] Check `Done/` for completed work

### End of Day (optional)
- [ ] `pm2 logs --lines 100` - Any errors?
- [ ] Review `Logs/YYYY-MM-DD.json` for audit trail

### Weekly (Monday)
- [ ] Review `Briefings/` for CEO briefing
- [ ] Check `Accounting/Current_Month.md` for accuracy
- [ ] `pm2 save` - Ensure config is persisted

---

## Environment Variables (.env)

Critical settings that affect behavior:

| Variable | Purpose | Default |
|----------|---------|---------|
| `DRY_RUN` | If `true`, no real actions taken | `false` |
| `GMAIL_CHECK_INTERVAL` | Seconds between Gmail checks | `120` |
| `GMAIL_KEYWORDS` | Keywords to flag as urgent | `urgent,asap,...` |
| `ODOO_HOST` | Odoo server address | `localhost` |
| `ODOO_PORT` | Odoo server port | `8069` |
| `ODOO_DB` | Odoo database name | `digital_fte` |

---

## Architecture Reference

For detailed system architecture, see [ARCHITECTURE.md](./ARCHITECTURE.md).

For hackathon requirements, see [hackathon_requirements.md](./hackathon_requirements.md).

For project overview and all skills, see [CLAUDE.md](./CLAUDE.md).

---

*Last updated: 2026-02-13*
