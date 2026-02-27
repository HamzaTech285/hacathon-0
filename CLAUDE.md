# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

---

## Development Commands

```bash
# Install dependencies (uses uv)
uv sync

# Run a single watcher manually
uv run python watchers/filesystem_watcher.py
uv run python watchers/gmail_watcher.py --vault AI_Employee_Vault

# Run action processor (polls Needs_Action/ every 10s)
uv run python watchers/action_processor.py --vault AI_Employee_Vault

# Dry-run mode (no real external actions)
uv run python watchers/action_processor.py --dry-run

# Gmail OAuth setup (one-time)
uv run python watchers/setup_gmail_auth.py

# Start all processes via PM2
pm2 start ecosystem.config.js
pm2 status
pm2 logs
pm2 restart all
```

## Architecture

**Flow:** Watchers → `Needs_Action/` → `action_processor.py` → `Pending_Approval/` → Human moves to `Approved/` → approval monitors execute via MCP

- **`watchers/base_watcher.py`** — Abstract base. All watchers extend `BaseWatcher`, implement `check_for_updates()` and `create_action_file()`. Includes `AuditLogger` on every start/error.
- **`watchers/action_processor.py`** — Scans `Needs_Action/*.md` for checked checkboxes `[x]` in "Response Options" section. Routes to actions (archive, reply, forward, Odoo invoice, etc.). Tracks processed files in `.action_processor_done.json`.
- **`watchers/audit_logger.py`** — Writes all actions to `AI_Employee_Vault/Logs/YYYY-MM-DD.json`.
- **`.claude/skills/`** — Each skill has a `SKILL.md` (prompt), optional `scripts/`, `invoke.py`. Skills are invoked via `/skill-name` commands.
- **`.claude/agents/`** — Specialized sub-agents (watcher-builder, debug-agent, etc.) with `AGENT.md`.
- **`mcp-servers/`** — Local MCP servers for email and Odoo, configured in `.mcp.json`.
- **`ecosystem.config.js`** — PM2 process definitions. All use `uv run python` as interpreter.

## Key Conventions

- All watcher output goes to `AI_Employee_Vault/Needs_Action/` as `.md` files with YAML frontmatter.
- Approval files in `Pending_Approval/` use frontmatter: `type`, `action`, `status`, `risk_level`, `expires`.
- Human approval = move file to `Approved/`. Rejection = move to `Rejected/`.
- `DRY_RUN=true` in `.env` or `--dry-run` flag prevents real external actions.
- Credentials live in `.env` only — never in vault or code.

---

# Personal AI Employee - Digital FTE (Full-Time Equivalent)

> **Tagline:** Your life and business on autopilot. Local-first, agent-driven, human-in-the-loop.

This is a comprehensive autonomous AI Employee system built on Claude Code + Obsidian. It proactively manages personal affairs (Gmail, WhatsApp, Bank) and business operations (Social Media, Payments, Project Tasks) 24/7.

---

## Project Overview

A **Digital FTE** is an AI agent built, "hired," and priced as if it were a human employee. It shifts the model from "software licenses" to "headcount budgets."

| Metric | Human FTE | Digital FTE |
|--------|-----------|-------------|
| Availability | 40 hrs/week | 168 hrs/week (24/7) |
| Monthly Cost | $4,000-$8,000+ | $500-$2,000 |
| Ramp-up Time | 3-6 months | Instant (via SKILL.md) |
| Consistency | 85-95% accuracy | 99%+ consistency |
| Cost per Task | ~$3.00-$6.00 | ~$0.25-$0.50 |
| Annual Hours | ~2,000 | ~8,760 |

**Standout Feature:** The "Monday Morning CEO Briefing" - AI autonomously audits bank transactions, tasks, and revenue to report bottlenecks and proactive suggestions.

---

## Architecture: Perception -> Reasoning -> Action

```
EXTERNAL SOURCES (Gmail, WhatsApp, Bank APIs, Files, Social Media, Odoo)
    |
    v
PERCEPTION LAYER (Watchers - Python sentinel scripts)
    |
    v
OBSIDIAN VAULT (Local Markdown - /Needs_Action, /Plans, /Done, /Logs)
    |
    v
REASONING LAYER (Claude Code - Read -> Think -> Plan -> Write -> Request Approval)
    |
    v
HUMAN-IN-THE-LOOP (Review /Pending_Approval -> Move to /Approved or /Rejected)
    |
    v
ACTION LAYER (MCP Servers + Skills - Email, Browser, Social, Payments)
    |
    v
EXTERNAL ACTIONS (Send Email, Make Payment, Post Social, Update Calendar)
    |
    v
ORCHESTRATION LAYER (Orchestrator.py + Watchdog.py + PM2)
```

### The Brain
Claude Code acts as the reasoning engine. The **Ralph Wiggum Stop hook** keeps the agent continuously iterating until the assigned task is complete.

### The Memory/GUI
**Obsidian** (local Markdown) is the dashboard, keeping data local and accessible.

### The Senses (Watchers)
Lightweight **Python sentinel scripts** run continuously, monitoring various inputs and creating actionable `.md` files in `/Needs_Action/` for Claude to process.

### The Hands (MCP + Skills)
**Model Context Protocol (MCP)** servers and **Claude Agent Skills** handle external actions like sending emails, posting social media, or clicking buttons.

---

## Tech Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **Logic Engine** | Claude Code (claude-4-5-opus or via Claude Code Router) | Primary reasoning engine |
| **Knowledge Base / GUI** | Obsidian (local Markdown) | Dashboard & long-term memory |
| **Watchers** | Python 3.13+ sentinel scripts | Perception layer (Gmail, WhatsApp, filesystem, etc.) |
| **MCP Servers** | Node.js / Python | External actions (email, browser, calendar, slack) |
| **Browser Automation** | Playwright | WhatsApp Web, social media, payment portals |
| **Social Media** | Chrome DevTools Protocol (CDP) | LinkedIn, Twitter, Facebook, Instagram posting |
| **Process Manager** | PM2 | Keep watchers alive, auto-restart, boot persistence |
| **Accounting** | Odoo Community Edition (self-hosted) | ERP via XML-RPC / JSON-RPC API |
| **Accounting (alt)** | Xero | Cloud accounting via MCP server |
| **Version Control** | Git | Vault versioning |
| **Orchestration** | Python Orchestrator.py | Timing, folder watching, process management |
| **Health Monitor** | Watchdog.py | Restart failed processes, alert on errors |

### Hardware Requirements
- **Minimum:** 8GB RAM, 4-core CPU, 20GB free disk space
- **Recommended:** 16GB RAM, 8-core CPU, SSD storage
- **Always-on:** Dedicated mini-PC or cloud VM
- **Network:** Stable 10+ Mbps internet for API calls

---

## Vault Folder Structure

```
AI_Employee_Vault/
├── Dashboard.md                    # Real-time summary (bank balance, pending msgs, projects)
├── Company_Handbook.md             # Rules of Engagement (behavior rules, thresholds)
├── Business_Goals.md               # Q1 objectives, revenue targets, key metrics
├── Inbox/                          # Drop folder for incoming files
├── Needs_Action/                   # Items requiring processing
│   ├── EMAIL_*.md                  # From Gmail watcher
│   ├── WHATSAPP_*.md               # From WhatsApp watcher
│   ├── SLACK_*.md                  # From Slack watcher
│   ├── FILE_*.md                   # From filesystem watcher
│   ├── EVENT_*.md                  # From calendar watcher
│   ├── INVOICE_*.md                # From Xero/Odoo watcher
│   └── DOCX_*.md                   # From docx-processor
├── Plans/                          # Claude's execution plans
│   ├── PLAN_*.md                   # Step-by-step plans with checkboxes
│   └── daily_YYYY-MM-DD.md        # Daily plans
├── Pending_Approval/               # Items awaiting human approval
│   ├── PAYMENT_*.md                # Payment approvals
│   ├── EMAIL_*.md                  # Email send approvals
│   ├── SOCIAL_*.md                 # Social media post approvals
│   └── CALENDAR_*.md               # Calendar event approvals
├── Approved/                       # Human-approved actions (triggers execution)
├── Rejected/                       # Human-rejected actions
├── In_Progress/                    # Items currently being worked on
│   └── <agent>/                    # Claim-by-move: first agent to move owns it
├── Done/                           # Completed items (archive)
├── Accounting/                     # Financial data
│   ├── Current_Month.md            # Current month transactions
│   ├── Rates.md                    # Client rates
│   └── INVOICE_*.md                # Generated invoices
├── Invoices/                       # Generated invoice PDFs
├── Briefings/                      # CEO briefings and reports
│   ├── YYYY-MM-DD_Monday_Briefing.md
│   ├── YYYY-MM-DD_Monday_Actions.md
│   └── EXECUTIVE_SUMMARY_*.md
├── Logs/                           # Audit logs (retain 90+ days)
│   ├── YYYY-MM-DD.json             # Daily action logs
│   └── inbox_processing_*.md       # Processing logs
├── Updates/                        # Cloud agent updates (Platinum tier)
└── Signals/                        # Cloud-to-local signals (Platinum tier)
```

---

## All Skills (Claude Agent Skills)

Skills are the AI Employee's capabilities, implemented as `.claude/skills/<skill-name>/SKILL.md` files.

### Perception Layer (Watchers)

| # | Skill Name | Purpose | Tier |
|---|-----------|---------|------|
| 1 | `email-manager` | Monitor Gmail via API, detect unread/important emails, create action files | Silver |
| 2 | `calendar-manager` | Monitor Google Calendar, detect upcoming events, create prep files | Silver |
| 3 | `slack-manager` | Monitor Slack channels for keywords/mentions, create action files | Silver |
| 4 | `whatsapp-manager` | Monitor WhatsApp via Playwright, detect urgent keywords, create action files | Gold |
| 5 | `filesystem-manager` | Monitor drop folder via watchdog, detect new files, create metadata files | Bronze |
| 6 | `xero-manager` | Monitor Xero accounting (invoices, payments, overdue) via MCP | Gold |
| 7 | `odoo-manager` | Monitor Odoo Community Edition (invoices, payments, vendor bills) via XML-RPC | Gold |

### Action Layer (Social Media)

| # | Skill Name | Purpose | Tier |
|---|-----------|---------|------|
| 8 | `linkedin-manager` | Post to LinkedIn via CDP, fast copy-paste method, approval workflow | Gold |
| 9 | `twitter-manager` | Post to Twitter/X via CDP, fast copy-paste method, approval workflow | Gold |
| 10 | `facebook-instagram-manager` | Post to Facebook & Instagram via CDP, image generation for IG | Gold |
| 11 | `social-media-manager` | Coordinate cross-platform social posting, content calendar, scheduling | Gold |

### Core System Skills

| # | Skill Name | Purpose | Tier |
|---|-----------|---------|------|
| 12 | `approval-manager` | Human-in-the-loop approval workflow, audit trails, expiration handling | Gold |
| 13 | `weekly-briefing` | Monday Morning CEO Briefing (revenue, bottlenecks, proactive suggestions) | Gold |
| 14 | `business-handover` | Autonomous business audit, executive summary, handover document | Gold |
| 15 | `ralph` | Ralph Wiggum autonomous task execution loop (Stop hook pattern) | Gold |

### Supporting Skills

| # | Skill Name | Purpose | Tier |
|---|-----------|---------|------|
| 16 | `daily-review` | Generate daily plan, review pending items, prioritize tasks | Silver |
| 17 | `content-generator` | Generate content for emails, social posts, documents | Silver |
| 18 | `planning-agent` | Create step-by-step execution plans, dependency analysis | Silver |
| 19 | `inbox-processor` | Triage, categorize, and route incoming items | Silver |
| 20 | `accounting` | Financial reporting, aggregation from Xero/Odoo | Gold |
| 21 | `docx-processor` | Convert .docx Word documents to Markdown | Silver |

### Profile & Optimization Skills

| # | Skill Name | Purpose | Tier |
|---|-----------|---------|------|
| 22 | `linkedin-profile-accessor` | Extract & analyze LinkedIn profile data, completeness scoring | Gold |
| 23 | `linkedin-profile-builder` | Generate AI-optimized LinkedIn profile content (headline, about, etc.) | Gold |

### Coordination Skills

| # | Skill Name | Purpose | Tier |
|---|-----------|---------|------|
| 24 | `cross-domain-coordinator` | Route tasks across Personal & Business domains | Gold |

### Meta Skills

| # | Skill Name | Purpose | Tier |
|---|-----------|---------|------|
| 25 | `skill-creator` | Guide for creating new skills | Meta |

---

## All Watchers

Watchers are Python sentinel scripts that run continuously as daemon processes via PM2. They inherit from `BaseWatcher` and follow the pattern: **check_for_updates() -> create_action_file()**.

| # | Watcher Name | File | Monitor Target | Auth Method | Check Interval | Output Prefix |
|---|-------------|------|---------------|-------------|----------------|---------------|
| 1 | Gmail Watcher | `watchers/gmail_watcher.py` | Gmail inbox (unread, important, flagged) | OAuth2 (Google API) | 120s | `EMAIL_` |
| 2 | WhatsApp Watcher | `watchers/whatsapp_watcher_playwright.py` | WhatsApp Web chat list | Playwright persistent session | 30s | `WHATSAPP_` |
| 3 | Filesystem Watcher | `watchers/filesystem_watcher.py` | Drop folder (`/Inbox/`) | OS-level (watchdog library) | Event-driven | `FILE_` |
| 4 | Calendar Watcher | `watchers/calendar_watcher.py` | Google Calendar events | OAuth2 (Google API) | 300s | `EVENT_` |
| 5 | Slack Watcher | `watchers/slack_watcher.py` | Slack channels & mentions | Bot token (Slack API) | 60s | `SLACK_` |
| 6 | Xero Watcher | `watchers/xero_watcher_mcp.py` | Xero invoices, payments, overdue | OAuth2 (Xero MCP) | 300s | `INVOICE_`/`XERO_` |
| 7 | Odoo Watcher | `watchers/odoo_watcher.py` | Odoo invoices, payments, vendor bills | XML-RPC / JSON-RPC | 300s | `ODOO_` |
| 8 | Finance Watcher | `watchers/finance_watcher.py` | Bank transactions (CSV/API) | Banking API token | 600s | `TRANSACTION_` |
| 9 | LinkedIn Approval Monitor | `scripts/social-media/linkedin_approval_monitor.py` | `/Pending_Approval/` for LinkedIn posts | N/A (filesystem) | 30s | N/A |
| 10 | Twitter Approval Monitor | `scripts/social-media/twitter_approval_monitor.py` | `/Pending_Approval/` for tweets | N/A (filesystem) | 30s | N/A |
| 11 | Facebook/Instagram Approval Monitor | `scripts/social-media/meta_approval_monitor.py` | `/Pending_Approval/` for FB/IG posts | N/A (filesystem) | 30s | N/A |
| 12 | Email Approval Monitor | `scripts/monitors/email_approval_monitor.py` | `/Pending_Approval/` for email sends | N/A (filesystem) | 30s | N/A |
| 13 | Calendar Approval Monitor | `scripts/monitors/calendar_approval_monitor.py` | `/Pending_Approval/` for calendar events | N/A (filesystem) | 30s | N/A |

### Base Watcher Pattern

All watchers inherit from `BaseWatcher`:

```python
class BaseWatcher(ABC):
    def __init__(self, vault_path: str, check_interval: int = 60):
        self.vault_path = Path(vault_path)
        self.needs_action = self.vault_path / 'Needs_Action'
        self.check_interval = check_interval

    @abstractmethod
    def check_for_updates(self) -> list:
        """Return list of new items to process"""
        pass

    @abstractmethod
    def create_action_file(self, item) -> Path:
        """Create .md file in Needs_Action folder"""
        pass

    def run(self):
        while True:
            try:
                items = self.check_for_updates()
                for item in items:
                    self.create_action_file(item)
            except Exception as e:
                self.logger.error(f'Error: {e}')
            time.sleep(self.check_interval)
```

### PM2 Process Management

```bash
# Install PM2
npm install -g pm2

# Start watchers
pm2 start watchers/gmail_watcher.py --interpreter python3 --name gmail-watcher
pm2 start watchers/whatsapp_watcher_playwright.py --interpreter python3 --name whatsapp-watcher
pm2 start watchers/filesystem_watcher.py --interpreter python3 --name file-watcher
pm2 start watchers/calendar_watcher.py --interpreter python3 --name calendar-watcher
pm2 start watchers/slack_watcher.py --interpreter python3 --name slack-watcher
pm2 start watchers/xero_watcher_mcp.py --interpreter python3 --name xero-watcher
pm2 start watchers/odoo_watcher.py --interpreter python3 --name odoo-watcher

# Save and persist across reboots
pm2 save
pm2 startup
```

---

## All MCP Servers

| # | Server Name | Capabilities | Use Case | Config Location |
|---|------------|-------------|----------|-----------------|
| 1 | `filesystem` | Read, write, list files | Built-in vault access | Built-in |
| 2 | `email-mcp` | Send, draft, search emails | Gmail integration | `~/.config/claude-code/mcp.json` |
| 3 | `browser-mcp` | Navigate, click, fill forms | Payment portals, web automation | `~/.config/claude-code/mcp.json` |
| 4 | `calendar-mcp` | Create, update, delete events | Google Calendar scheduling | `~/.config/claude-code/mcp.json` |
| 5 | `slack-mcp` | Send messages, read channels | Team communication | `~/.config/claude-code/mcp.json` |
| 6 | `xero-mcp` | Invoices, payments, accounts | Xero accounting integration | `~/.config/claude-code/mcp.json` |
| 7 | `odoo-mcp` | Invoices, payments, vendor bills | Odoo ERP integration (JSON-RPC) | `~/.config/claude-code/mcp.json` |

---

## Human-in-the-Loop (HITL) Approval System

**No sensitive action executes without human approval.** Claude writes approval request files instead of acting directly.

### Permission Boundaries

| Action Category | Auto-Approve Threshold | Always Require Approval |
|----------------|----------------------|------------------------|
| Email replies | To known contacts | New contacts, bulk sends |
| Payments | < $50 recurring | All new payees, > $100 |
| Social media | Scheduled posts | Replies, DMs |
| File operations | Create, read | Delete, move outside vault |

### Approval Workflow

1. Claude detects sensitive action needed
2. Creates approval file in `/Pending_Approval/` with YAML frontmatter
3. Human reviews the file in Obsidian
4. Human moves file to `/Approved/` (approve) or `/Rejected/` (reject)
5. Approval monitor detects the move and triggers execution via MCP
6. Action logged to `/Logs/YYYY-MM-DD.json`
7. Files moved to `/Done/`

### Approval File Format

```yaml
---
type: approval_request
action: [payment|email_send|social_post|calendar_event]
created: 2026-01-07T10:30:00Z
expires: 2026-01-08T10:30:00Z
status: pending
risk_level: [low|medium|high|critical]
---
## Details
[Action-specific details]

## To Approve
Move this file to /Approved folder.

## To Reject
Move this file to /Rejected folder.
```

---

## Ralph Wiggum (Autonomous Task Loop)

The **Ralph Wiggum pattern** is a Stop hook that intercepts Claude's exit and feeds the prompt back, keeping the agent working until the task is complete.

### How It Works

1. Orchestrator creates state file with prompt
2. Claude works on task
3. Claude tries to exit
4. Stop hook checks: Is task file in `/Done/`?
   - **YES** -> Allow exit (complete)
   - **NO** -> Block exit, re-inject prompt (loop continues)
5. Repeat until complete or max iterations

### Two Completion Strategies

1. **Promise-based (simple):** Claude outputs `<promise>TASK_COMPLETE</promise>`
2. **File movement (advanced - Gold tier):** Stop hook detects when task file moves to `/Done/`

### Usage

```bash
/ralph-loop "Process all files in /Needs_Action, move to /Done when complete" \
  --completion-promise "TASK_COMPLETE" \
  --max-iterations 10
```

---

## Tiered Deliverables

### Bronze Tier: Foundation (8-12 hours)
- [ ] Obsidian vault with `Dashboard.md` and `Company_Handbook.md`
- [ ] One working Watcher (Gmail OR filesystem)
- [ ] Claude Code reading/writing to vault
- [ ] Basic folder structure: `/Inbox`, `/Needs_Action`, `/Done`
- [ ] All AI functionality as Claude Agent Skills

### Silver Tier: Functional Assistant (20-30 hours)
- [ ] All Bronze requirements
- [ ] Two or more Watchers (Gmail + WhatsApp + LinkedIn)
- [ ] Auto-post on LinkedIn for sales generation
- [ ] Claude reasoning loop creating `Plan.md` files
- [ ] One working MCP server (e.g., email sending)
- [ ] Human-in-the-loop approval workflow
- [ ] Basic scheduling via cron or Task Scheduler
- [ ] All AI functionality as Claude Agent Skills

### Gold Tier: Autonomous Employee (40+ hours)
- [ ] All Silver requirements
- [ ] Full cross-domain integration (Personal + Business)
- [ ] Odoo Community Edition (self-hosted) integrated via MCP using JSON-RPC API
- [ ] Facebook + Instagram posting with image generation
- [ ] Twitter/X posting
- [ ] Multiple MCP servers
- [ ] Weekly Business & Accounting Audit with CEO Briefing
- [ ] Error recovery and graceful degradation
- [ ] Comprehensive audit logging
- [ ] Ralph Wiggum loop for autonomous multi-step tasks
- [ ] Documentation of architecture and lessons learned
- [ ] All AI functionality as Claude Agent Skills

### Platinum Tier: Always-On Cloud + Local (60+ hours)
- [ ] All Gold requirements
- [ ] AI Employee running on Cloud VM 24/7 (Oracle/AWS)
- [ ] Work-Zone Specialization:
  - **Cloud owns:** Email triage, draft replies, social post drafts/scheduling
  - **Local owns:** Approvals, WhatsApp session, payments/banking, final send/post
- [ ] Vault sync via Git or Syncthing
- [ ] Claim-by-move rule: `/In_Progress/<agent>/`
- [ ] Security rule: Only markdown/state syncs (no secrets)
- [ ] Odoo Community on Cloud VM with HTTPS + backups
- [ ] Demo: Email arrives while Local offline -> Cloud drafts reply -> Local approves -> execute

---

## Security & Privacy

### Credential Management
- **NEVER** store credentials in plain text or Obsidian vault
- Use `.env` file (add to `.gitignore` immediately)
- Use environment variables for API keys
- Use OS secrets manager (Windows Credential Manager, macOS Keychain, 1Password CLI)
- Rotate credentials monthly

### Required .env Variables

```bash
# .env - NEVER commit this file
GMAIL_CLIENT_ID=your_client_id
GMAIL_CLIENT_SECRET=your_client_secret
BANK_API_TOKEN=your_token
WHATSAPP_SESSION_PATH=/secure/path/session
XERO_CLIENT_ID=your_xero_id
XERO_CLIENT_SECRET=your_xero_secret
ODOO_URL=http://localhost:8069
ODOO_DB=your_db
ODOO_USER=your_user
ODOO_PASSWORD=your_password
SLACK_BOT_TOKEN=xoxb-your-token
LINKEDIN_SESSION_COOKIE=your_cookie
TWITTER_SESSION_COOKIE=your_cookie
DRY_RUN=true
```

### Sandboxing
- `DEV_MODE` flag prevents real external actions
- All scripts support `--dry-run` flag
- Use test/sandbox accounts during development
- Rate limiting: max 10 emails/hr, max 3 payments/hr

### Audit Logging

Every action logged to `/Logs/YYYY-MM-DD.json`:

```json
{
  "timestamp": "2026-01-07T10:30:00Z",
  "action_type": "email_send",
  "actor": "claude_code",
  "target": "client@example.com",
  "parameters": {"subject": "Invoice #123"},
  "approval_status": "approved",
  "approved_by": "human",
  "result": "success"
}
```

Retain logs for minimum 90 days.

---

## Error Recovery

### Error Categories

| Category | Examples | Recovery Strategy |
|----------|---------|-------------------|
| Transient | Network timeout, API rate limit | Exponential backoff retry |
| Authentication | Expired token, revoked access | Alert human, pause operations |
| Logic | Claude misinterprets message | Human review queue |
| Data | Corrupted file, missing field | Quarantine + alert |
| System | Orchestrator crash, disk full | Watchdog + auto-restart |

### Graceful Degradation
- **Gmail API down:** Queue outgoing emails locally, process when restored
- **Banking API timeout:** Never retry payments automatically, always require fresh approval
- **Claude Code unavailable:** Watchers continue collecting, queue grows for later processing
- **Obsidian vault locked:** Write to temp folder, sync when available

---

## Key Vault Files

| File | Purpose |
|------|---------|
| `Dashboard.md` | Real-time summary: bank balance, pending messages, active projects |
| `Company_Handbook.md` | Rules of Engagement: behavior rules, approval thresholds, tone |
| `Business_Goals.md` | Q1 objectives, revenue targets ($10K/mo), key metrics, active projects |

---

## Monday Morning CEO Briefing Sections

1. **Executive Summary** - Week overview
2. **Revenue** - This week, MTD, vs target, trend
3. **Completed Tasks** - What got done
4. **Bottlenecks** - Tasks that took too long (expected vs actual)
5. **Proactive Suggestions** - Cost optimization, unused subscriptions
6. **Upcoming Deadlines** - Critical dates
7. **Email Summary** - Key communications
8. **Calendar Summary** - Upcoming meetings
9. **Action Items** - Next steps

---

## Operation Types

| Type | Example | Trigger |
|------|---------|---------|
| **Scheduled** | Daily Briefing at 8:00 AM | cron / Task Scheduler |
| **Continuous** | Watch WhatsApp for "Pricing" keyword | Python watchdog script |
| **Project-Based** | Q1 Tax Prep (categorize 3 months expenses) | Manual file drop into `/Active_Project` |

---

## Ethics & Responsible Automation

### AI Should NOT Act Autonomously On
- Emotional contexts (condolences, conflicts, sensitive negotiations)
- Legal matters (contract signing, legal advice, regulatory filings)
- Medical decisions
- Financial edge cases (unusual transactions, new recipients, large amounts)
- Irreversible actions

### Oversight Schedule
- **Daily:** 2-minute dashboard check
- **Weekly:** 15-minute action log review
- **Monthly:** 1-hour comprehensive audit
- **Quarterly:** Full security and access review

---

## Judging Criteria

| Criterion | Weight | Description |
|-----------|--------|-------------|
| Functionality | 30% | Does it work? Core features complete? |
| Innovation | 25% | Creative solutions, novel integrations |
| Practicality | 20% | Would you actually use this daily? |
| Security | 15% | Proper credential handling, HITL safeguards |
| Documentation | 10% | Clear README, setup instructions, demo |

---

## End-to-End Flow Example: Invoice Request

1. **Detection:** WhatsApp Watcher detects "invoice" keyword from Client A
2. **Action File:** Creates `/Needs_Action/WHATSAPP_client_a_2026-01-07.md`
3. **Reasoning:** Claude reads file, creates `/Plans/PLAN_invoice_client_a.md`
4. **Invoice Generation:** Claude generates invoice from `/Accounting/Rates.md`
5. **Approval Request:** Creates `/Pending_Approval/EMAIL_invoice_client_a.md`
6. **Human Approval:** User moves file to `/Approved/`
7. **Execution:** Email MCP sends invoice to `client_a@email.com`
8. **Logging:** Action logged to `/Logs/2026-01-07.json`
9. **Completion:** Dashboard updated, all files moved to `/Done/`

---

## Quick Reference Commands

```bash
# Start Claude Code in vault
claude --cwd ./AI_Employee_Vault

# Start Ralph Wiggum loop
/ralph-loop "Generate Monday CEO Briefing"

# Cancel Ralph
/cancel-ralph

# Check Ralph status
/help

# Process watchers via PM2
pm2 start ecosystem.config.js
pm2 status
pm2 logs
pm2 restart all
```

---

*Personal AI Employee - Digital FTE v0.1*
*Source: Personal AI Employee Hackathon 0*
