# AI Employee Dashboard

> **Last Updated:** 2026-02-20
> **System Status:** Operational
> **Tier:** Gold (Complete)

---

## Quick Links
- [[Needs_Action/]] - Items to review (check a box to act)
- [[Pending_Approval/]] - Sensitive actions awaiting approval
- [[Done/]] - Completed archive
- [[Briefings/]] - CEO briefings

---

## System Status

| Component | Status | Details |
|-----------|--------|---------|
| Overall | Online | 11/13 processes running |
| Gmail Watcher | Online | Checking inbox every 120s |
| WhatsApp Watcher | Online | Persistent browser, scanning every 30s |
| Filesystem Watcher | Online | Watching Inbox/ folder |
| Odoo Watcher | Online | Checking invoices every 300s |
| Auto-Approver | Online | AI triage of Needs_Action/ |
| Action Processor | Online | Executes checkbox actions every 10s |
| Email Monitor | Online | Executes approved email sends |
| LinkedIn Monitor | Online | Executes approved LinkedIn posts |
| Twitter Monitor | Online | Executes approved tweets |
| Facebook Monitor | Online | Executes approved FB posts |
| Instagram Monitor | Online | Executes approved IG posts |
| Daily Review | Cron | Runs at 8:00 AM daily |
| Weekly Briefing | Cron | Runs Monday 7:00 AM |

---

## Vault Counts

| Folder | Items | Description |
|--------|-------|-------------|
| Needs_Action/ | 4 | Awaiting your checkbox action |
| Pending_Approval/ | 0 | Nothing pending |
| In_Progress/ | 0 | Nothing in progress |
| Done/ | 3 | Completed items |
| Plans/ | 6 | Execution plans |
| Briefings/ | 2 | CEO briefings generated |

---

## Items by Type

| Type | Total | Source |
|------|-------|--------|
| Emails | 3 | gmail-watcher |
| WhatsApp | 0 | whatsapp-watcher |
| Files | 4 | filesystem-watcher |
| Odoo | 0 | odoo-watcher |

---

## How to Use

### Needs_Action/ Files (Checkbox System)
1. Open a file in `Needs_Action/`
2. Read the content and AI suggested reply
3. **Check ONE box** to take action:
   - `[x] Send AI Suggested Reply` - sends the AI draft
   - `[x] Mark as Read & Archive` - moves to Done/
   - `[x] Create Follow-up Task` - creates a task file
   - `[x] Escalate to Pending Approval` - needs more review
4. The action-processor handles it within 10 seconds

### Pending_Approval/ Files (Drag to Approve)
1. Open a file in `Pending_Approval/`
2. Review the proposed action (email send, social post, etc.)
3. **Approve:** Move file to `Approved/`
4. **Reject:** Move file to `Rejected/`
5. The approval monitor executes within 30 seconds

---

## PM2 Commands

```bash
pm2 status          # Check all processes
pm2 logs            # Live logs
pm2 logs <name>     # Logs for specific process
pm2 restart <name>  # Restart one process
pm2 restart all     # Restart everything
pm2 stop all        # Stop everything
```

---

## Key Files
- **Company_Handbook.md** - Rules of engagement, thresholds
- **Business_Goals.md** - Q1 objectives, revenue targets
- **Accounting/Current_Month.md** - Financial data

---

## Recent Activity
- [2026-02-20] Dashboard updated, system fully operational
- [2026-02-19] Checkbox action system implemented (all watchers)
- [2026-02-19] WhatsApp persistent browser fix (no more flickering)
- [2026-02-19] Action processor added (13th PM2 process)
- [2026-02-18] Gold tier completed
- [2026-02-13] Social media monitors deployed (Twitter, Facebook, Instagram)
- [2026-02-13] Odoo MCP + watcher integrated
- [2026-02-13] Weekly CEO briefing configured
- [2026-02-12] Silver tier completed (Gmail + WhatsApp + LinkedIn)
- [2026-02-10] Bronze tier completed (Vault + filesystem watcher)

---

## Audit Logs
- 11 log files in `Logs/` folder
- Logs retained for 90+ days
- Format: `Logs/YYYY-MM-DD.json`
