# Digital FTE Architecture

> Personal AI Employee System - Gold Tier Implementation

## System Overview

```
+------------------+     +-------------------+     +------------------+
|   EXTERNAL       |     |   PERCEPTION      |     |   OBSIDIAN       |
|   SOURCES        |     |   LAYER           |     |   VAULT          |
|                  |     |                   |     |                  |
| Gmail           -----> | gmail_watcher    -----> | Needs_Action/    |
| WhatsApp        -----> | whatsapp_watcher -----> | EMAIL_*.md       |
| LinkedIn        -----> | filesystem_watcher---> | WHATSAPP_*.md    |
| Filesystem      -----> | odoo_watcher     -----> | FILE_*.md        |
| Odoo            -----> |                   |     | ODOO_*.md        |
+------------------+     +-------------------+     +--------+---------+
                                                           |
                                                           v
                         +-------------------+     +------------------+
                         |   REASONING       |     |                  |
                         |   LAYER           |<----| Company_Handbook |
                         |                   |     | Business_Goals   |
                         | auto_approver.py  |     | Dashboard.md     |
                         | planning_agent    |     |                  |
                         | LLM (Claude/GLM)  |     +------------------+
                         +--------+----------+
                                  |
                    +-------------+-------------+
                    |                           |
                    v                           v
          +------------------+        +------------------+
          | LOW RISK         |        | MEDIUM/HIGH RISK |
          |                  |        |                  |
          | Auto-approve     |        | Pending_Approval/|
          | -> Done/         |        | EMAIL_reply.md   |
          +------------------+        | SOCIAL_post.md   |
                                      +--------+---------+
                                               |
                                      Human Review (Obsidian)
                                               |
                              +----------------+----------------+
                              |                                 |
                              v                                 v
                    +------------------+              +------------------+
                    | Approved/        |              | Rejected/        |
                    +--------+---------+              +------------------+
                             |
                             v
                    +-------------------+
                    |   ACTION LAYER    |
                    |                   |
                    | email_monitor     |----> Send Email (Gmail API)
                    | linkedin_monitor  |----> Post (Chrome CDP)
                    | twitter_monitor   |----> Post (Chrome CDP)
                    | facebook_monitor  |----> Post (Chrome CDP)
                    | instagram_monitor |----> Post (Chrome CDP)
                    +--------+----------+
                             |
                             v
                    +------------------+
                    |   Done/          |
                    |   Logs/          |
                    +------------------+
```

## Core Components

### 1. Perception Layer (Watchers)

Lightweight Python scripts that run continuously via PM2, monitoring external sources.

| Watcher | File | Source | Output |
|---------|------|--------|--------|
| Gmail | `watchers/gmail_watcher.py` | Gmail API | `EMAIL_*.md` |
| WhatsApp | `watchers/whatsapp_watcher.py` | WhatsApp Web | `WHATSAPP_*.md` |
| Filesystem | `watchers/filesystem_watcher.py` | `/Inbox/` folder | `FILE_*.md` |
| Odoo | `watchers/odoo_watcher.py` | Odoo JSON-RPC | `ODOO_*.md` |

All watchers inherit from `BaseWatcher`:
```python
class BaseWatcher(ABC):
    def check_for_updates(self) -> list
    def create_action_file(self, item) -> Path
    def run(self)  # Infinite polling loop
```

### 2. Reasoning Layer (Auto-Approver)

The `auto_approver.py` reads items from `Needs_Action/` and decides:

1. **Auto-approve** (low risk) → Move to `Done/`
2. **Draft response** (medium risk) → Move to `Pending_Approval/`
3. **Flag for review** (high risk) → Move to `Pending_Approval/`

Uses LLM (Claude or GLM) to:
- Classify risk level
- Generate draft responses
- Apply rules from `Company_Handbook.md`

### 3. Human-in-the-Loop (HITL)

No sensitive action executes without human approval:

```
Needs_Action/ --[auto-approver]--> Pending_Approval/ --[human]--> Approved/ --[monitor]--> Done/
                                                   \--> Rejected/
```

### 4. Action Layer (Approval Monitors)

Monitors watch `Approved/` folder and execute actions:

| Monitor | Watches For | Action |
|---------|-------------|--------|
| `email_approval_monitor.py` | `type: email` files | Send via Gmail API |
| `linkedin_approval_monitor.py` | `LINKEDIN_POST_*.md` | Post via Chrome CDP |
| `twitter_approval_monitor.py` | `TWITTER_POST_*.md` | Post via Chrome CDP |
| `facebook_approval_monitor.py` | `FACEBOOK_POST_*.md` | Post via Chrome CDP |
| `instagram_approval_monitor.py` | `INSTAGRAM_POST_*.md` | Post via Chrome CDP |

### 5. MCP Servers

Model Context Protocol servers for Claude Code integration:

| Server | Tools | Purpose |
|--------|-------|---------|
| `email-mcp` | send_email, draft_email, search_emails | Gmail integration |
| `odoo-mcp` | list_customers, get_invoices, create_payment | Accounting |

## Folder Structure

```
C:\Digital-FTE-Vault\
├── AI_Employee_Vault/              # Obsidian vault (the brain)
│   ├── Dashboard.md                # Real-time status
│   ├── Company_Handbook.md         # Rules and thresholds
│   ├── Business_Goals.md           # Q1 targets
│   ├── Inbox/                      # Drop folder for files
│   ├── Needs_Action/               # Watchers write here
│   ├── Pending_Approval/           # Human reviews here
│   ├── Approved/                   # Human-approved actions
│   ├── Rejected/                   # Human-rejected actions
│   ├── Done/                       # Completed items archive
│   ├── Plans/                      # Execution plans
│   ├── Briefings/                  # CEO briefings
│   ├── Accounting/                 # Financial data
│   ├── Logs/                       # Audit logs (JSON)
│   └── Quarantine/                 # Failed items
├── watchers/                       # Perception layer
├── mcp-servers/                    # Action layer (MCP)
├── utils/                          # Shared utilities
├── scripts/                        # Helper scripts
├── ralph/                          # Autonomous loop state
├── .claude/skills/                 # AI Agent Skills
├── ecosystem.config.js             # PM2 configuration
├── .mcp.json                       # MCP server config
└── .env                            # Credentials (not in git)
```

## PM2 Processes (Gold Tier: 12 processes)

| Process | Purpose | Schedule |
|---------|---------|----------|
| gmail-watcher | Monitor Gmail inbox | Continuous (120s) |
| filesystem-watcher | Monitor Inbox/ folder | Event-driven |
| whatsapp-watcher | Monitor WhatsApp Web | Continuous (30s) |
| odoo-watcher | Monitor Odoo accounting | Continuous (300s) |
| auto-approver | AI triage and routing | Continuous (120s) |
| email-approval-monitor | Execute approved emails | Continuous (30s) |
| linkedin-approval-monitor | Execute LinkedIn posts | Continuous (30s) |
| twitter-approval-monitor | Execute Twitter posts | Continuous (30s) |
| facebook-approval-monitor | Execute Facebook posts | Continuous (30s) |
| instagram-approval-monitor | Execute Instagram posts | Continuous (30s) |
| daily-review | Generate daily plan | Cron 8:00 AM |
| weekly-briefing | CEO briefing | Cron Monday 7:00 AM |

## Data Flow Example: Email Response

```
1. EMAIL ARRIVES
   └── Gmail inbox receives email from client@example.com

2. PERCEPTION
   └── gmail_watcher.py detects new email
   └── Creates: Needs_Action/EMAIL_abc123.md

3. REASONING
   └── auto_approver.py reads the file
   └── Calls LLM with Company_Handbook rules
   └── LLM decides: "This needs a response - medium risk"
   └── auto_approver drafts reply
   └── Creates: Pending_Approval/EMAIL_reply_abc123.md

4. HUMAN REVIEW
   └── You open Obsidian
   └── Review draft in Pending_Approval/
   └── Edit if needed
   └── Drag file to Approved/

5. ACTION
   └── email_approval_monitor.py detects approved file
   └── Calls Gmail API to send email
   └── Moves file to Done/
   └── Logs to Logs/2026-02-13.json

6. COMPLETE
   └── Email sent
   └── Full audit trail preserved
```

## Security Model

### Credential Management
- `.env` file for all secrets (never committed)
- OAuth tokens in `token.json` (gitignored)
- No credentials in Obsidian vault

### Approval Thresholds (from Company_Handbook.md)

| Action | Auto-Approve | Requires Human |
|--------|--------------|----------------|
| Email reply (known contact) | Yes | - |
| Email reply (new contact) | - | Yes |
| Payment < $50 (recurring) | Yes | - |
| Payment > $100 | - | Yes |
| Social media post | - | Yes |
| File operations | Create/read | Delete |

### Audit Logging

Every action logged to `Logs/YYYY-MM-DD.json`:
```json
{
    "timestamp": "2026-02-13T10:30:00Z",
    "action_type": "email_send",
    "actor": "email_approval_monitor",
    "target": "client@example.com",
    "parameters": {"subject": "Re: Invoice"},
    "approval_status": "approved",
    "approved_by": "human",
    "result": "success"
}
```

## Ralph Wiggum (Autonomous Loop)

For multi-step tasks, Ralph iterates until complete:

```
1. Load task list (ralph/prd.json)
2. Find first incomplete task (passes: false)
3. Create execution plan
4. Execute task
5. Request approval if needed
6. Wait for human approval
7. Mark task complete
8. If more tasks → goto 2
9. Output: <promise>TASK_COMPLETE</promise>
```

## Error Recovery

| Error Type | Strategy |
|------------|----------|
| Transient (network, rate limit) | Exponential backoff retry |
| Authentication (expired token) | Alert human, pause operations |
| Logic (AI misinterpretation) | Move to Quarantine/ |
| Data (corrupted file) | Move to Quarantine/ |

## Key Files

| File | Purpose |
|------|---------|
| `CLAUDE.md` | Project instructions for Claude Code |
| `ecosystem.config.js` | PM2 process configuration |
| `.mcp.json` | MCP server configuration |
| `.env` | Environment variables and secrets |
| `pyproject.toml` | Python dependencies |

## Quick Start

```bash
# 1. Install dependencies
uv sync
uv run playwright install chromium

# 2. Configure credentials
cp .env.example .env
# Edit .env with your credentials

# 3. Setup Gmail OAuth
uv run python watchers/setup_gmail_auth.py

# 4. Start all processes
pm2 start ecosystem.config.js
pm2 save

# 5. Check status
pm2 status
uv run python scripts/health_check.py

# 6. Open Obsidian vault
# Open AI_Employee_Vault/ in Obsidian
```

## Tech Stack Summary

| Layer | Technology |
|-------|------------|
| Reasoning | Claude Code + LLM (Claude/GLM) |
| Memory/GUI | Obsidian (local Markdown) |
| Watchers | Python 3.13 + watchdog |
| Browser | Playwright + Chrome CDP |
| MCP | JSON-RPC over stdio |
| Process Mgmt | PM2 |
| Accounting | Odoo Community (JSON-RPC) |
| Dependencies | uv (Python package manager) |

---

*Digital FTE Gold Tier - Architecture v1.0*
*February 2026*
