 Complete Daily Flow - How to Use Your AI Employee

  STEP 0: One-Time Setup (already done)

  You already have everything set up. Just make sure PM2 is running:

  cd C:\Digital-FTE-Vault
  pm2 status

  If you see 13 processes online -- you're good. If not:
  pm2 start ecosystem.config.js

  ---
  STEP 1: The System Watches Everything Automatically

  Once PM2 is running, you don't need to do anything. Here's what happens in the background:

  Gmail (every 2 minutes):
  - gmail-watcher checks your inbox
  - If there's a new email, it creates a file like EMAIL_john_smith_2026-02-20.md in Needs_Action/

  WhatsApp (every 30 seconds):
  - whatsapp-watcher keeps a Chrome browser open offscreen
  - If someone sends a message with keywords like "urgent", "payment", "invoice" etc.
  - Creates WHATSAPP_sender_name.md in Needs_Action/

  File Drops (instant):
  - Drop any file into AI_Employee_Vault/Inbox/
  - filesystem-watcher instantly creates FILE_yourfile.md in Needs_Action/

  Odoo (every 5 minutes):
  - odoo-watcher checks for new invoices, overdue payments
  - Creates ODOO_invoice_*.md in Needs_Action/

  AI Auto-Approver (every 60 seconds):
  - Reads each new file in Needs_Action/
  - For emails: generates an AI-suggested reply and writes it INTO the file
  - Changes response_status from waiting to ready

  ---
  STEP 2: Open Obsidian and Check Your Files

  Open Obsidian and navigate to Needs_Action/. You'll see files with checkboxes.

  For an EMAIL file, you'll see:

  ---
  type: email
  response_status: ready     <-- AI has written a draft
  priority: high
  ---

  # Email from John Smith

  ## Subject
  Need urgent help with project deadline

  ## AI Suggested Reply
  > Hi John, thank you for reaching out. I understand
  > the urgency of the deadline. Let me review the
  > project status and get back to you within the hour...

  ## Response Options
  - [ ] Send AI Suggested Reply         <-- check this to send the AI draft
  - [ ] Reply with Custom Message       <-- write your own reply below
  - [ ] Forward to: <!-- email here -->  <-- forward to someone
  - [ ] Mark as Read & Archive           <-- just archive it
  - [ ] Escalate to Pending Approval     <-- needs more review

  ## Custom Reply
  > Write your custom reply below this line:


  For a WHATSAPP file, you'll see:

  ---
  type: whatsapp_message
  response_status: waiting
  priority: critical
  keywords_matched: [urgent, call me]
  ---

  # WhatsApp Message from Ahmed

  ## Message Preview
  urgent call me pls about the payment

  ## Response Options
  - [ ] Note & Archive (no action needed)
  - [ ] Create Follow-up Task
  - [ ] Escalate to Pending Approval
  - [ ] Mark as Important (move to In_Progress)

  ## Follow-up Task
  > Describe the task if you checked "Create Follow-up Task":


  For a FILE drop, you'll see:

  ---
  type: file_detected
  response_status: waiting
  ---

  # New File: quarterly_report.pdf

  ## Response Options
  - [ ] Process with Claude (analyze/summarize content)
  - [ ] Move to Archive (Done)
  - [ ] Convert to Markdown (for .docx/.pdf files)
  - [ ] Escalate to Pending Approval

  ## Processing Notes
  > Add any notes about how to process this file:


  ---
  STEP 3: Check a Box = Action Happens

  This is the key part. In Obsidian, just click a checkbox:

  ┌──────────────────────────────────┬─────────────────────────────────────────────────────────────────┐
  │          You Check This          │                          What Happens                           │
  ├──────────────────────────────────┼─────────────────────────────────────────────────────────────────┤
  │ [x] Send AI Suggested Reply      │ File moves to Pending_Approval/ for final review before sending │
  ├──────────────────────────────────┼─────────────────────────────────────────────────────────────────┤
  │ [x] Reply with Custom Message    │ Your custom text below gets prepared as the reply               │
  ├──────────────────────────────────┼─────────────────────────────────────────────────────────────────┤
  │ [x] Mark as Read & Archive       │ File moves directly to Done/ -- no further action               │
  ├──────────────────────────────────┼─────────────────────────────────────────────────────────────────┤
  │ [x] Note & Archive               │ Same as above -- archived                                       │
  ├──────────────────────────────────┼─────────────────────────────────────────────────────────────────┤
  │ [x] Create Follow-up Task        │ Creates a new TASK_*.md file, original goes to Done/            │
  ├──────────────────────────────────┼─────────────────────────────────────────────────────────────────┤
  │ [x] Escalate to Pending Approval │ Moves to Pending_Approval/ for more careful review              │
  ├──────────────────────────────────┼─────────────────────────────────────────────────────────────────┤
  │ [x] Mark as Important            │ Moves to In_Progress/                                           │
  ├──────────────────────────────────┼─────────────────────────────────────────────────────────────────┤
  │ [x] Forward to: email@here       │ Prepares a forward action                                       │
  └──────────────────────────────────┴─────────────────────────────────────────────────────────────────┘

  The action-processor checks every 10 seconds for checked boxes and executes immediately.

  ---
  STEP 4: Approve Sensitive Actions

  For things like sending emails or posting to social media, files land in Pending_Approval/.

  Open Pending_Approval/ in Obsidian. You'll see files like:
  - EMAIL_REPLY_john_smith.md
  - LINKEDIN_post_ai_news.md
  - SOCIAL_tweet_product_launch.md

  To approve: Drag the file (or cut/paste) to Approved/
  To reject: Drag the file to Rejected/

  The approval monitors pick it up within 30 seconds and execute:
  - email-approval-monitor sends the email via Gmail
  - linkedin-approval-monitor posts to LinkedIn via Chrome
  - twitter-approval-monitor posts the tweet
  - facebook-approval-monitor posts to Facebook
  - instagram-approval-monitor posts to Instagram

  After execution, the file automatically moves to Done/.

  ---
  STEP 5: Use Skills from Claude Code

  You can also trigger actions manually from this terminal:

  Post to LinkedIn:
  /linkedin "Excited to share our latest AI project..."

  Post a Tweet:
  /twitter "Just launched our new product! Check it out..."

  Generate a daily review:
  /daily-review

  Generate CEO briefing:
  /business-handover

  Run Ralph (autonomous task loop):
  /ralph-loop "Process all files in Needs_Action and summarize them"

  ---
  STEP 6: Monitor the System

  Quick health check:
  pm2 status                    # All processes online?
  pm2 logs --lines 20           # Recent activity across all processes
  pm2 logs gmail-watcher        # Watch specific process live
  pm2 monit                     # Real-time dashboard (CPU, memory, logs)

  Check what happened today:
  # See audit logs
  type AI_Employee_Vault\Logs\action_processor_2026-02-20.json
  type AI_Employee_Vault\Logs\gmail_watcher_2026-02-20.json

  ---
  STEP 7: Weekly Monday Routine

  Every Monday at 7 AM, the weekly-briefing process automatically generates a CEO briefing at:

  AI_Employee_Vault/Briefings/2026-02-20_Monday_Briefing.md

  It contains:
  - Revenue summary (this week vs target)
  - Completed tasks
  - Bottleneck identification
  - Proactive suggestions
  - Upcoming deadlines

  ---
  Summary: Your Daily Workflow

  Morning (2 min):
    pm2 status              <-- make sure everything is running
    Open Obsidian           <-- check Needs_Action/ and Pending_Approval/

  Throughout day:
    Check boxes in Obsidian <-- that's it, the system handles the rest
    Drop files in Inbox/    <-- auto-processed

  Monday:
    Read CEO Briefing       <-- AI-generated business summary