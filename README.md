# Digital FTE - Personal AI Employee

> **Your life and business on autopilot.** Local-first, agent-driven, human-in-the-loop.

A **Digital FTE (Full-Time Equivalent)** is an autonomous AI Employee system built on **Claude Code + Obsidian**. It proactively manages personal affairs (Gmail, WhatsApp, Bank) and business operations (Social Media, Payments, Invoicing) 24/7 -- with human approval for every sensitive action.

---

## Why a Digital FTE?

| Metric | Human FTE | Digital FTE |
|--------|-----------|-------------|
| Availability | 40 hrs/week | 168 hrs/week (24/7) |
| Monthly Cost | $4,000-$8,000+ | $500-$2,000 |
| Ramp-up Time | 3-6 months | Instant |
| Consistency | 85-95% | 99%+ |
| Cost per Task | ~$3.00-$6.00 | ~$0.25-$0.50 |

**Standout Feature:** The "Monday Morning CEO Briefing" -- AI autonomously audits bank transactions, tasks, and revenue to report bottlenecks and proactive suggestions.

---

## How It Works: Daily Flow

The system follows a **Perception -> Reasoning -> Action** loop that runs 24/7:

```
 EXTERNAL WORLD                    YOUR OBSIDIAN VAULT                 EXTERNAL ACTIONS
 +-----------+                     +------------------+                +-----------+
 | Gmail     |---> gmail-watcher ---> Needs_Action/   |                | Send Email|
 | WhatsApp  |---> whatsapp-watcher-> EMAIL_*.md      |                | Post Tweet|
 | Filesystem|---> filesystem-watcher WHATSAPP_*.md   |                | LinkedIn  |
 | Odoo ERP  |---> odoo-watcher ----> ODOO_*.md       |                | Facebook  |
 +-----------+                     |                  |                +-----------+
                                   |  auto-approver   |                     ^
                                   |  reads files,    |                     |
                                   |  writes AI draft |                     |
                                   |       |          |                     |
                                   |       v          |                     |
                                   | Pending_Approval/|                     |
                                   |  (YOU review)    |                     |
                                   |       |          |                     |
                                   |  Approved/ ------+--> approval-monitors+
                                   |  Done/           |
                                   +------------------+
```

### Step by Step

1. **Watchers detect events** -- Gmail gets a new email, WhatsApp receives a message, a file is dropped in `Inbox/`
2. **Action files are created** -- Watchers write `.md` files to `Needs_Action/` with YAML frontmatter and checkbox options
3. **AI processes them** -- The auto-approver reads each file, generates an AI-suggested reply, and writes it back in-place
4. **You choose an action** -- Open the file in Obsidian and check a box:
   - `[x] Send AI Suggested Reply`
   - `[x] Reply with Custom Message`
   - `[x] Mark as Read & Archive`
   - `[x] Escalate to Pending Approval`
   - `[x] Create Follow-up Task`
5. **Action processor executes** -- Detects your checked box, performs the action (archive, create task, move to approval, etc.)
6. **Approval monitors execute** -- For sensitive actions (emails, social posts), files in `Approved/` trigger real-world execution via MCP servers
7. **Everything is logged** -- Audit trail in `Logs/YYYY-MM-DD.json`

### Automatic Schedule

| Time | Process | What Happens |
|------|---------|-------------|
| 24/7 | gmail-watcher | Checks inbox every 2 min |
| 24/7 | whatsapp-watcher | Monitors chats every 30s (persistent browser) |
| 24/7 | filesystem-watcher | Watches `Inbox/` folder (event-driven) |
| 24/7 | odoo-watcher | Checks invoices/payments every 5 min |
| 24/7 | auto-approver | AI triage of new files in `Needs_Action/` |
| 24/7 | action-processor | Executes checked checkbox actions |
| 24/7 | 5x approval monitors | Watch `Approved/` and execute (email, LinkedIn, Twitter, Facebook, Instagram) |
| 8:00 AM | daily-review | Generates daily plan and priorities |
| Monday 7 AM | weekly-briefing | Generates CEO Briefing |

### Your Daily Checklist

**Morning (2 min):**
- `pm2 status` -- all processes online?
- Open `Dashboard.md` in Obsidian
- Check `Pending_Approval/` for items needing review

**Throughout day (as needed):**
- Check boxes in `Needs_Action/` files to take action
- Approve/reject files in `Pending_Approval/` by moving to `Approved/` or `Rejected/`
- Drop files in `Inbox/` for automatic processing

**Weekly (Monday):**
- Review CEO Briefing in `Briefings/`

---

## Architecture

```
 +------------------------------------------------------------------+
 |                    PERCEPTION LAYER (Watchers)                     |
 |  gmail-watcher | whatsapp-watcher | filesystem-watcher | odoo     |
 +-------------------------------+----------------------------------+
                                 |  Creates .md files in Needs_Action/
                                 v
 +------------------------------------------------------------------+
 |                       OBSIDIAN VAULT                               |
 |  Needs_Action/ -> auto-approver -> Pending_Approval/ -> Approved/ |
 |       |                                                    |      |
 |  action-processor                              approval-monitors  |
 |  (checkbox actions)                        (execute real actions)  |
 +-------------------------------+----------------------------------+
                                 |
                                 v
 +------------------------------------------------------------------+
 |                    ACTION LAYER (MCP + CDP)                        |
 |  Gmail API | Chrome DevTools | Odoo JSON-RPC | Playwright         |
 +------------------------------------------------------------------+
```

### Tech Stack

| Component | Technology |
|-----------|-----------|
| Logic Engine | Claude Code (or compatible LLM via OpenAI API) |
| Knowledge Base / GUI | Obsidian (local Markdown) |
| Watchers | Python 3.13+ sentinel scripts |
| Process Manager | PM2 (auto-restart, cron, boot persistence) |
| Email | Gmail API (OAuth2) |
| WhatsApp | Playwright (persistent browser session) |
| Social Media | Chrome DevTools Protocol (CDP) |
| Accounting | Odoo Community Edition (JSON-RPC) |
| Browser Automation | Playwright |

---

## Project Structure

```
Digital-FTE-Vault/
├── AI_Employee_Vault/              # Obsidian vault (the brain's memory)
│   ├── Dashboard.md                # Real-time summary
│   ├── Company_Handbook.md         # Rules of engagement
│   ├── Business_Goals.md           # Q1 objectives & targets
│   ├── Inbox/                      # Drop folder for incoming files
│   ├── Needs_Action/               # Items requiring processing
│   ├── Pending_Approval/           # Awaiting human review
│   ├── Approved/                   # Human-approved (triggers execution)
│   ├── Rejected/                   # Human-rejected
│   ├── Done/                       # Completed archive
│   ├── Plans/                      # Execution plans
│   ├── Briefings/                  # CEO briefings
│   ├── Accounting/                 # Financial data
│   └── Logs/                       # Audit trail (JSON)
│
├── watchers/                       # Python sentinel scripts
│   ├── base_watcher.py             # Abstract base class
│   ├── gmail_watcher.py            # Gmail inbox monitor
│   ├── whatsapp_watcher.py         # WhatsApp Web monitor
│   ├── filesystem_watcher.py       # Inbox/ folder monitor
│   ├── odoo_watcher.py             # Odoo ERP monitor
│   └── action_processor.py         # Checkbox action executor
│
├── .claude/skills/                 # Claude Agent Skills (25 skills)
│   ├── email-manager/
│   ├── whatsapp-manager/
│   ├── linkedin-manager/
│   ├── twitter-manager/
│   ├── facebook-instagram-manager/
│   ├── approval-manager/
│   ├── weekly-briefing/
│   ├── daily-review/
│   ├── ralph/                      # Autonomous task loop
│   └── ...
│
├── mcp-servers/                    # MCP server integrations
│   └── odoo-mcp/                   # Odoo JSON-RPC integration
│
├── ralph/                          # Ralph Wiggum orchestrator
├── scripts/                        # Helper scripts
├── utils/                          # Utilities (audit logger, error recovery)
├── ecosystem.config.js             # PM2 process definitions
├── pyproject.toml                  # Python dependencies
└── .env                            # Environment variables (NEVER commit)
```

---

## Setup

### Prerequisites

- **Python 3.13+** (via [uv](https://docs.astral.sh/uv/))
- **Node.js 18+** (for PM2)
- **Git**
- **Obsidian** (free, for viewing the vault)
- **Google account** (for Gmail API)
- **Chrome browser** (for social media automation)

### 1. Clone & Install

```bash
git clone https://github.com/YOUR_USERNAME/Digital-FTE-Vault.git
cd Digital-FTE-Vault

# Install Python dependencies
uv sync

# Install PM2 globally
npm install -g pm2

# Install Playwright browsers
uv run playwright install chromium
```

### 2. Configure Environment

Copy the template and fill in your credentials:

```bash
cp .env.example .env
```

Edit `.env` with your values:

```env
# Gmail API (get from Google Cloud Console)
GMAIL_CLIENT_ID=your_client_id
GMAIL_CLIENT_SECRET=your_client_secret
GMAIL_CREDENTIALS_PATH=credentials.json
GMAIL_TOKEN_PATH=token.json
GMAIL_CHECK_INTERVAL=120
GMAIL_KEYWORDS=urgent,asap,invoice,payment,deadline,meeting,important
GMAIL_VAULT_PATH=AI_Employee_Vault

# WhatsApp
WHATSAPP_SESSION_PATH=whatsapp_session

# Odoo ERP (optional)
ODOO_HOST=localhost
ODOO_PORT=8069
ODOO_DB=your_database
ODOO_USER=admin
ODOO_PASSWORD=your_password

# Social Media (optional)
LINKEDIN_SESSION_COOKIE=your_li_at_cookie
TWITTER_SESSION_COOKIE=your_auth_token

# LLM for auto-approver
ANTHROPIC_API_KEY=your_key
ANTHROPIC_BASE_URL=https://api.anthropic.com

# Safety
DRY_RUN=true   # Set to false when ready for real actions
```

### 3. Authenticate Gmail

```bash
# This opens a browser for Google OAuth consent
uv run python watchers/gmail_watcher.py --once
```

### 4. Authenticate WhatsApp

```bash
# Opens visible browser to scan QR code
uv run python watchers/whatsapp_watcher.py --no-headless
# Scan QR code on your phone, wait for chats to load, press Enter
```

### 5. Start Everything

```bash
# Start all 13 PM2 processes
pm2 start ecosystem.config.js

# Verify all are online
pm2 status

# Save for boot persistence
pm2 save
pm2 startup
```

### 6. Open Obsidian

Open `AI_Employee_Vault/` as an Obsidian vault. This is your dashboard.

---

## PM2 Processes (13 Total)

| # | Process | Purpose | Interval |
|---|---------|---------|----------|
| 1 | `gmail-watcher` | Monitor Gmail for new emails | 120s |
| 2 | `filesystem-watcher` | Monitor `Inbox/` for new files | Event-driven |
| 3 | `whatsapp-watcher` | Monitor WhatsApp Web (persistent browser) | 30s |
| 4 | `odoo-watcher` | Monitor Odoo invoices/payments | 300s |
| 5 | `auto-approver` | LLM-based triage of `Needs_Action/` | 60s |
| 6 | `action-processor` | Execute checkbox actions | 10s |
| 7 | `linkedin-approval-monitor` | Execute approved LinkedIn posts | 30s |
| 8 | `email-approval-monitor` | Execute approved email sends | 30s |
| 9 | `twitter-approval-monitor` | Execute approved tweets | 30s |
| 10 | `facebook-approval-monitor` | Execute approved Facebook posts | 30s |
| 11 | `instagram-approval-monitor` | Execute approved Instagram posts | 30s |
| 12 | `daily-review` | Generate daily plan (cron 8 AM) | Daily |
| 13 | `weekly-briefing` | CEO briefing (cron Monday 7 AM) | Weekly |

```bash
pm2 status          # Overview of all processes
pm2 logs            # Live logs from all processes
pm2 monit           # Real-time dashboard
pm2 restart all     # Restart everything
pm2 stop all        # Stop everything
```

---

## Human-in-the-Loop Approval System

**No sensitive action executes without human approval.**

### Checkbox System (Needs_Action/)

When a watcher detects something, it creates a file with checkboxes:

```markdown
---
type: email
response_status: waiting
priority: high
---
# Email from John Smith

## AI Suggested Reply
> Hi John, thanks for reaching out...

## Response Options
- [ ] Send AI Suggested Reply
- [ ] Reply with Custom Message (write below)
- [ ] Forward to: <!-- write email address here -->
- [ ] Mark as Read & Archive
- [ ] Escalate to Pending Approval

## Custom Reply
> Write your custom reply below this line:

```

**Just check a box in Obsidian** and the action-processor handles the rest.

### Folder-Based Approval (Pending_Approval/)

For higher-risk actions (sending emails, posting to social media):

1. Review the file in `Pending_Approval/`
2. **Approve:** Move file to `Approved/`
3. **Reject:** Move file to `Rejected/`
4. The appropriate monitor detects the move and executes

### Permission Boundaries

| Action | Auto-Approve | Always Require Approval |
|--------|-------------|------------------------|
| Email replies | Known contacts | New contacts, bulk sends |
| Payments | < $50 recurring | All new payees, > $100 |
| Social media posts | Scheduled | Replies, DMs |
| File operations | Create, read | Delete |

---

## Key Features

### Gmail Integration
- OAuth2 authentication (secure, no password storage)
- Keyword-based priority detection (urgent, asap, payment, etc.)
- AI-generated draft replies
- Approval workflow before sending

### WhatsApp Monitoring
- Persistent browser session (no flickering, no QR re-scan)
- Keyword matching on incoming messages
- Action file creation for matched messages

### Social Media Posting
- LinkedIn, Twitter/X, Facebook, Instagram
- Chrome DevTools Protocol (CDP) for stealth automation
- Copy-paste method (100-200x faster than typing simulation)
- Full approval workflow before publishing

### Odoo ERP Integration
- Monitor invoices, payments, overdue accounts
- JSON-RPC API integration
- Send reminders for overdue invoices

### Monday Morning CEO Briefing
- Revenue summary (week, MTD, vs target)
- Completed tasks review
- Bottleneck identification
- Proactive suggestions
- Upcoming deadlines

### Ralph Wiggum (Autonomous Loop)
- Stop-hook pattern keeps agent working until task is complete
- Useful for multi-step autonomous tasks
- Max iteration safety limit

---

## File Flow Examples

### Email arrives -> Reply sent

```
Gmail inbox -> gmail-watcher -> Needs_Action/EMAIL_*.md
  -> auto-approver writes AI draft in-place
  -> You check [x] Send AI Suggested Reply
  -> action-processor moves to Pending_Approval/
  -> You move to Approved/
  -> email-approval-monitor sends via Gmail API
  -> File moves to Done/
```

### LinkedIn post

```
You run: /linkedin "Exciting AI news..."
  -> Pending_Approval/LINKEDIN_*.md created
  -> You review, move to Approved/
  -> linkedin-approval-monitor opens Chrome CDP
  -> Pastes content, clicks Post
  -> File moves to Done/
```

### WhatsApp urgent message

```
WhatsApp message with "urgent" keyword
  -> whatsapp-watcher -> Needs_Action/WHATSAPP_*.md
  -> You check [x] Create Follow-up Task
  -> action-processor creates TASK_*.md
  -> Original moves to Done/
```

---

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `GMAIL_CLIENT_ID` | Yes | Google OAuth client ID |
| `GMAIL_CLIENT_SECRET` | Yes | Google OAuth client secret |
| `GMAIL_CHECK_INTERVAL` | No | Seconds between checks (default: 120) |
| `GMAIL_KEYWORDS` | No | Comma-separated priority keywords |
| `WHATSAPP_SESSION_PATH` | No | Browser session dir (default: whatsapp_session) |
| `ODOO_HOST` | No | Odoo server host (default: localhost) |
| `ODOO_PORT` | No | Odoo server port (default: 8069) |
| `ODOO_DB` | No | Odoo database name |
| `ODOO_USER` | No | Odoo username |
| `ODOO_PASSWORD` | No | Odoo password |
| `ANTHROPIC_API_KEY` | Yes* | For auto-approver LLM calls |
| `ANTHROPIC_BASE_URL` | No | Custom API endpoint |
| `DRY_RUN` | No | `true` = no real actions (default: `false`) |

*Or use `OPENAI_API_KEY` + `OPENAI_BASE_URL` for compatible LLMs.

---

## Troubleshooting

### Process not running
```bash
pm2 status                    # Check status
pm2 logs <process-name>       # Check for errors
pm2 restart <process-name>    # Try restart
```

### Files not processing
1. Check `DRY_RUN` in `.env` is `false`
2. Check vault path is correct
3. Run watcher manually: `uv run python watchers/gmail_watcher.py --once`

### Gmail auth expired
```bash
rm token.json
uv run python watchers/gmail_watcher.py --once  # Re-authenticate
```

### WhatsApp session expired
```bash
pm2 stop whatsapp-watcher
uv run python watchers/whatsapp_watcher.py --no-headless  # Scan QR code
pm2 start whatsapp-watcher
```

### Odoo connection failed
```bash
docker ps | grep odoo         # Check container
docker restart odoo            # Restart
```

---

## Security

- **Credentials never committed** -- `.env`, `token.json`, `credentials.json`, `whatsapp_session/` are all in `.gitignore`
- **Human-in-the-loop** -- Every sensitive action requires explicit approval
- **Audit logging** -- All actions logged to `Logs/YYYY-MM-DD.json` with timestamps
- **DRY_RUN mode** -- Test safely before going live
- **Rate limiting** -- Max 10 emails/hr, max 3 payments/hr
- **Error recovery** -- Exponential backoff, quarantine, graceful degradation

---

## Tier Status

- [x] **Bronze** -- Vault + filesystem watcher + basic Claude Code integration
- [x] **Silver** -- Gmail + WhatsApp + LinkedIn + approval workflow
- [x] **Gold** -- Odoo + all social media + CEO briefing + Ralph Wiggum + audit logging
- [ ] **Platinum** -- Cloud VM 24/7 + vault sync + cloud/local work zones

---

## License

This project was built for the [Personal AI Employee Hackathon](https://github.com/YOUR_LINK).

---

*Built with Claude Code, Obsidian, and way too much coffee.*
