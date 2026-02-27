#!/usr/bin/env python3
"""
Action Processor for Digital FTE Vault

Monitors Needs_Action/ for .md files where the user has checked a
checkbox in Obsidian (- [x] ...). Executes the chosen action:
  - Archive/Done: move file to Done/
  - Escalate: move file to Pending_Approval/
  - Send email (AI reply, custom reply, forward): create approval file
  - Create task: generate a new task file
  - Mark important: move to In_Progress/

Usage:
    uv run python watchers/action_processor.py --vault AI_Employee_Vault
    uv run python watchers/action_processor.py --once --dry-run
"""

import argparse
import json
import logging
import os
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

try:
    from watchers.base_watcher import BaseWatcher
    from watchers.audit_logger import AuditLogger
except ModuleNotFoundError:
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from watchers.base_watcher import BaseWatcher
    from watchers.audit_logger import AuditLogger

logger = logging.getLogger("ActionProcessor")


def parse_frontmatter(content: str) -> dict:
    """Parse YAML frontmatter from markdown content."""
    fm = {}
    match = re.match(r'^---\s*\n(.*?)\n---', content, re.DOTALL)
    if not match:
        return fm
    for line in match.group(1).split('\n'):
        line = line.strip()
        if ':' in line:
            key, _, value = line.partition(':')
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            fm[key] = value
    return fm


def extract_section(content: str, heading: str) -> str:
    """Extract text content under a ## heading, stopping at the next heading."""
    pattern = rf'^## {re.escape(heading)}\s*\n(.*?)(?=\n## |\Z)'
    match = re.search(pattern, content, re.MULTILINE | re.DOTALL)
    if not match:
        return ""
    text = match.group(1).strip()
    # Remove blockquote markers and placeholder text
    lines = []
    for line in text.split('\n'):
        stripped = line.strip()
        if stripped.startswith('>'):
            stripped = stripped[1:].strip()
        # Skip placeholder/instruction lines
        if stripped.startswith('_') and stripped.endswith('_'):
            continue
        if stripped.lower().startswith('write your') or stripped.lower().startswith('describe the'):
            continue
        if stripped.lower().startswith('add any notes') or stripped.lower().startswith('customize the'):
            continue
        if stripped.lower().startswith('check one box'):
            continue
        if stripped:
            lines.append(stripped)
    return '\n'.join(lines)


class ActionProcessor(BaseWatcher):
    """
    Monitors Needs_Action/ for files with checked checkboxes.
    Executes the user's chosen action and moves the file accordingly.
    """

    def __init__(
        self,
        vault_path: str,
        check_interval: int = 10,
        dry_run: bool = False,
    ):
        super().__init__(vault_path, check_interval)
        self.dry_run = dry_run

        # Vault directories
        self.done_dir = self.vault_path / "Done"
        self.pending_approval = self.vault_path / "Pending_Approval"
        self.in_progress = self.vault_path / "In_Progress"
        self.logs_dir = self.vault_path / "Logs"

        for d in [self.done_dir, self.pending_approval, self.in_progress, self.logs_dir]:
            d.mkdir(parents=True, exist_ok=True)

        self.audit = AuditLogger(str(vault_path))

        # Track files we've already processed to avoid double-processing
        self.processed_file = self.vault_path / ".action_processor_done.json"
        self.processed_set = self._load_processed()

        self.logger.info(f"Action Processor initialized. Vault: {vault_path}")
        self.logger.info(f"Dry run: {self.dry_run}")

    def _load_processed(self) -> set:
        if self.processed_file.exists():
            try:
                data = json.loads(self.processed_file.read_text(encoding='utf-8'))
                return set(data.get("processed", []))
            except (json.JSONDecodeError, KeyError):
                pass
        return set()

    def _save_processed(self):
        data = {
            "processed": list(self.processed_set),
            "last_updated": datetime.now().isoformat(),
            "count": len(self.processed_set),
        }
        self.processed_file.write_text(json.dumps(data, indent=2), encoding='utf-8')

    def check_for_updates(self) -> list:
        """Scan Needs_Action/ for .md files with a checked checkbox [x]."""
        results = []
        for md_file in sorted(self.needs_action.glob("*.md")):
            # Skip files we already processed
            if md_file.name in self.processed_set:
                continue

            try:
                content = md_file.read_text(encoding='utf-8')
            except Exception:
                continue

            # Only process files that have the response_status field
            if 'response_status:' not in content:
                continue

            # Find checked boxes in the Response Options section
            # Look specifically in the Response Options section
            options_section = extract_section(content, "Response Options")
            checked = re.findall(r'- \[x\] (.+)', options_section, re.IGNORECASE)

            if not checked:
                continue

            # Take only the first checked option
            action = checked[0].strip()
            self.logger.info(f"Detected action '{action}' in {md_file.name}")

            results.append({
                "file": md_file,
                "action": action,
                "content": content,
                "frontmatter": parse_frontmatter(content),
            })

        return results

    def create_action_file(self, item) -> Path:
        """Execute the chosen action from the checkbox."""
        action = item["action"]
        file_path = item["file"]
        content = item["content"]
        fm = item["frontmatter"]

        try:
            # ── Archive / Done actions ──
            if any(kw in action for kw in [
                "Mark as Read", "Archive", "Mark as Reviewed",
                "Note & Archive", "Move to Archive"
            ]):
                self._archive(file_path, fm)

            # ── Escalate ──
            elif "Escalate" in action:
                self._escalate(file_path)

            # ── Email: AI reply ──
            elif "Send AI Suggested Reply" in action:
                self._send_ai_reply(file_path, content, fm)

            # ── Email: Custom reply ──
            elif "Reply with Custom Message" in action:
                self._send_custom_reply(file_path, content, fm)

            # ── Email: Forward ──
            elif "Forward to:" in action:
                self._forward_email(file_path, content, fm, action)

            # ── Task creation ──
            elif any(kw in action for kw in [
                "Create Follow-up Task", "Call Customer", "Reconcile"
            ]):
                self._create_task(file_path, content, fm, action)

            # ── Mark as important ──
            elif "Mark as Important" in action:
                self._move_to_in_progress(file_path)

            # ── Process with Claude ──
            elif "Process with Claude" in action:
                self._process_with_claude(file_path, content, fm)

            # ── Convert to Markdown ──
            elif "Convert to Markdown" in action:
                self._convert_to_markdown(file_path, content, fm)

            # ── Odoo: Send invoice email ──
            elif "Send Invoice" in action:
                self._send_odoo_email(file_path, content, fm, "invoice")

            # ── Odoo: Payment reminder ──
            elif "Send Payment Reminder" in action:
                self._send_odoo_email(file_path, content, fm, "reminder")

            # ── Odoo: Thank you email ──
            elif "Send Thank You" in action:
                self._send_odoo_email(file_path, content, fm, "thankyou")

            # ── Odoo: Schedule reminder ──
            elif "Schedule Payment Reminder" in action:
                self._create_task(file_path, content, fm, "Schedule payment reminder in 14 days")

            # ── Unknown ──
            else:
                self.logger.warning(f"Unknown action: {action}")
                return None

            # Mark as processed
            self.processed_set.add(file_path.name)
            self._save_processed()

            # Log the action
            self._log_action(file_path.name, action, fm)

        except Exception as e:
            self.logger.error(f"Error executing action '{action}' on {file_path.name}: {e}")

        return file_path

    # ── Action Implementations ────────────────────────────────────────

    def _archive(self, file_path: Path, fm: dict):
        """Move file to Done/ folder."""
        dest = self.done_dir / file_path.name
        if self.dry_run:
            self.logger.info(f"[DRY RUN] Would archive: {file_path.name} -> Done/")
        else:
            shutil.move(str(file_path), str(dest))
            self.logger.info(f"Archived: {file_path.name} -> Done/")

    def _escalate(self, file_path: Path):
        """Move file to Pending_Approval/ for human review."""
        dest = self.pending_approval / file_path.name
        if self.dry_run:
            self.logger.info(f"[DRY RUN] Would escalate: {file_path.name} -> Pending_Approval/")
        else:
            shutil.move(str(file_path), str(dest))
            self.logger.info(f"Escalated: {file_path.name} -> Pending_Approval/")

    def _send_ai_reply(self, file_path: Path, content: str, fm: dict):
        """Extract AI suggested reply and create email approval file."""
        reply_text = extract_section(content, "AI Suggested Reply")
        if not reply_text or reply_text == "_Generating..._":
            self.logger.warning(f"No AI reply available yet in {file_path.name}. Skipping.")
            return

        self._create_email_approval(file_path, fm, reply_text, "ai_reply")

    def _send_custom_reply(self, file_path: Path, content: str, fm: dict):
        """Extract custom reply text and create email approval file."""
        reply_text = extract_section(content, "Custom Reply")
        if not reply_text:
            self.logger.warning(f"No custom reply text found in {file_path.name}. Skipping.")
            return

        self._create_email_approval(file_path, fm, reply_text, "custom_reply")

    def _forward_email(self, file_path: Path, content: str, fm: dict, action: str):
        """Parse forward target and create forwarding approval file."""
        # Extract email from HTML comment or after "Forward to:"
        email_match = re.search(r'Forward to:\s*(?:<!--\s*)?(\S+@\S+)', action)
        if not email_match:
            self.logger.warning(f"No forward email found in action: {action}")
            return

        forward_to = email_match.group(1).strip().rstrip('>')
        original_subject = fm.get("subject", "Forwarded message")
        original_body = extract_section(content, "Full Content") or extract_section(content, "Summary")

        forward_body = f"---------- Forwarded message ----------\n\n{original_body}"
        self._create_email_approval(
            file_path, fm, forward_body, "forward",
            override_to=forward_to,
            override_subject=f"Fwd: {original_subject}"
        )

    def _create_email_approval(
        self, source_file: Path, fm: dict, body: str,
        reply_type: str, override_to: str = None, override_subject: str = None
    ):
        """Create an email approval file in Pending_Approval/."""
        # Determine recipient
        if override_to:
            to_email = override_to
        else:
            # Reply to original sender
            from_field = fm.get("from", fm.get("sender", ""))
            email_match = re.search(r'[\w.+-]+@[\w-]+\.[\w.]+', from_field)
            to_email = email_match.group(0) if email_match else from_field

        subject = override_subject or f"Re: {fm.get('subject', 'No Subject')}"
        timestamp = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")

        def yaml_safe(s: str) -> str:
            return s.replace('"', '\\"').replace('\n', ' ')

        approval_content = f"""---
type: email
action: email_send
source: action_processor
to: "{yaml_safe(to_email)}"
subject: "{yaml_safe(subject)}"
reply_type: {reply_type}
original_file: "{source_file.name}"
priority: medium
status: pending
created: {timestamp}
---

# Email Reply Approval

## To
{to_email}

## Subject
{subject}

## Body
{body}

## To Approve
Move this file to /Approved folder.

## To Reject
Move this file to /Rejected folder.
"""

        safe_name = re.sub(r'[^\w\-]', '_', source_file.stem)[:50]
        approval_file = self.pending_approval / f"EMAIL_REPLY_{safe_name}_{reply_type}.md"

        if self.dry_run:
            self.logger.info(f"[DRY RUN] Would create approval: {approval_file.name}")
            self.logger.info(f"  To: {to_email}")
            self.logger.info(f"  Subject: {subject}")
        else:
            approval_file.write_text(approval_content, encoding='utf-8')
            self.logger.info(f"Created email approval: {approval_file.name}")
            # Move original to Done
            done_dest = self.done_dir / source_file.name
            shutil.move(str(source_file), str(done_dest))
            self.logger.info(f"Original moved to Done/: {source_file.name}")

    def _create_task(self, file_path: Path, content: str, fm: dict, action: str):
        """Create a follow-up task file in Needs_Action/."""
        # Extract task description from the Follow-up Task section or use action text
        task_text = extract_section(content, "Follow-up Task")
        if not task_text:
            task_text = extract_section(content, "Custom Reminder Message")
        if not task_text:
            task_text = action  # Use the checkbox label as task description

        source_type = fm.get("type", "unknown")
        sender = fm.get("sender", fm.get("from", "Unknown"))
        timestamp = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")

        task_content = f"""---
type: task
source: action_processor
original_type: {source_type}
original_sender: "{sender}"
priority: medium
status: pending
created: {timestamp}
---

# Follow-up Task

## Origin
Created from: {file_path.name}
Source: {source_type}
Sender: {sender}

## Task Description
{task_text}

## Checklist
- [ ] Complete task
- [ ] Update status
"""

        safe_name = re.sub(r'[^\w\-]', '_', file_path.stem)[:50]
        task_file = self.needs_action / f"TASK_{safe_name}_{datetime.now().strftime('%H%M%S')}.md"

        if self.dry_run:
            self.logger.info(f"[DRY RUN] Would create task: {task_file.name}")
        else:
            task_file.write_text(task_content, encoding='utf-8')
            self.logger.info(f"Created task: {task_file.name}")
            # Move original to Done
            done_dest = self.done_dir / file_path.name
            shutil.move(str(file_path), str(done_dest))
            self.logger.info(f"Original moved to Done/: {file_path.name}")

    def _move_to_in_progress(self, file_path: Path):
        """Move file to In_Progress/ folder."""
        dest = self.in_progress / file_path.name
        if self.dry_run:
            self.logger.info(f"[DRY RUN] Would move to In_Progress: {file_path.name}")
        else:
            shutil.move(str(file_path), str(dest))
            self.logger.info(f"Moved to In_Progress: {file_path.name}")

    def _process_with_claude(self, file_path: Path, content: str, fm: dict):
        """Move file to In_Progress/ for Claude processing."""
        notes = extract_section(content, "Processing Notes")
        self.logger.info(f"Processing with Claude: {file_path.name}")
        if notes:
            self.logger.info(f"  Notes: {notes[:100]}")
        self._move_to_in_progress(file_path)

    def _convert_to_markdown(self, file_path: Path, content: str, fm: dict):
        """Create a conversion task for docx/pdf files."""
        original_name = fm.get("original_name", "unknown")
        self._create_task(file_path, content, fm, f"Convert {original_name} to Markdown")

    def _send_odoo_email(self, file_path: Path, content: str, fm: dict, email_type: str):
        """Create an email approval file for Odoo-related emails."""
        # Extract customer info from content
        partner_match = re.search(r'\*\*Customer\*\*\s*\|\s*(.+)', content)
        partner_name = partner_match.group(1).strip() if partner_match else "Customer"

        amount_match = re.search(r'\*\*(?:Amount|Total Amount|Amount Overdue)\*\*\s*\|\s*(.+)', content)
        amount = amount_match.group(1).strip() if amount_match else "N/A"

        invoice_match = re.search(r'\*\*Invoice Number\*\*\s*\|\s*(.+)', content)
        invoice_num = invoice_match.group(1).strip() if invoice_match else "N/A"

        # Check for custom email text
        custom_text = extract_section(content, "Email Override")
        if not custom_text:
            custom_text = extract_section(content, "Custom Reminder Message")

        # Generate email based on type
        if email_type == "invoice":
            subject = f"Invoice {invoice_num}"
            body = custom_text or (
                f"Dear {partner_name},\n\n"
                f"Please find attached invoice {invoice_num} for {amount}.\n\n"
                f"Please process payment at your earliest convenience.\n\n"
                f"Best regards"
            )
        elif email_type == "reminder":
            due_match = re.search(r'\*\*Due Date\*\*\s*\|\s*(.+)', content)
            due_date = due_match.group(1).strip() if due_match else "N/A"
            subject = f"Payment Reminder - Invoice {invoice_num}"
            body = custom_text or (
                f"Dear {partner_name},\n\n"
                f"This is a friendly reminder that invoice {invoice_num} for {amount} "
                f"was due on {due_date}.\n\n"
                f"Please process payment at your earliest convenience.\n\n"
                f"Best regards"
            )
        elif email_type == "thankyou":
            subject = f"Thank You - Payment Received"
            body = custom_text or (
                f"Dear {partner_name},\n\n"
                f"Thank you for your payment of {amount}. "
                f"We appreciate your prompt payment.\n\n"
                f"Best regards"
            )
        else:
            subject = f"Regarding {invoice_num}"
            body = custom_text or f"Dear {partner_name},\n\nRegards"

        timestamp = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")

        approval_content = f"""---
type: email
action: email_send
source: action_processor
to: "{partner_name}"
subject: "{subject}"
reply_type: odoo_{email_type}
original_file: "{file_path.name}"
priority: medium
status: pending
created: {timestamp}
---

# Odoo Email Approval

## To
{partner_name} (update with actual email address)

## Subject
{subject}

## Body
{body}

## To Approve
Move this file to /Approved folder.

## To Reject
Move this file to /Rejected folder.
"""

        safe_name = re.sub(r'[^\w\-]', '_', file_path.stem)[:50]
        approval_file = self.pending_approval / f"EMAIL_ODOO_{safe_name}_{email_type}.md"

        if self.dry_run:
            self.logger.info(f"[DRY RUN] Would create Odoo email approval: {approval_file.name}")
        else:
            approval_file.write_text(approval_content, encoding='utf-8')
            self.logger.info(f"Created Odoo email approval: {approval_file.name}")
            done_dest = self.done_dir / file_path.name
            shutil.move(str(file_path), str(done_dest))
            self.logger.info(f"Original moved to Done/: {file_path.name}")

    # ── Logging ─────────────────────────────────────────────────────

    def _log_action(self, filename: str, action: str, fm: dict):
        """Log the action to daily audit log (YYYY-MM-DD.json)."""
        self.audit.log(
            action_type="checkbox_action",
            actor="action_processor",
            target=filename,
            parameters={
                "action_chosen": action,
                "source_type": fm.get("type", "unknown"),
                "priority": fm.get("priority", "unknown"),
                "dry_run": self.dry_run,
            },
            approval_status="human_selected",
            approved_by="human",
            result="success",
        )

    # ── Run Override ────────────────────────────────────────────────

    def run(self):
        self.logger.info("=" * 60)
        self.logger.info("ACTION PROCESSOR - Digital FTE Vault")
        self.logger.info("=" * 60)
        self.logger.info(f"Vault:      {self.vault_path}")
        self.logger.info(f"Interval:   {self.check_interval}s")
        self.logger.info(f"Dry run:    {self.dry_run}")
        self.logger.info(f"Processed:  {len(self.processed_set)} previously handled")
        self.logger.info("=" * 60)
        self.logger.info("Watching Needs_Action/ for checked checkboxes...")
        self.logger.info("Press Ctrl+C to stop.")
        self.logger.info("")

        try:
            super().run()
        except KeyboardInterrupt:
            self.logger.info("")
            self.logger.info("Shutting down Action Processor...")
            self._save_processed()
            self.logger.info(f"Total processed: {len(self.processed_set)} files")
            self.logger.info("Goodbye.")


def main():
    load_dotenv()

    parser = argparse.ArgumentParser(
        description="Action Processor for Digital FTE Vault - "
                    "Monitors Needs_Action/ for checked checkboxes and executes actions.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Examples:
    uv run python watchers/action_processor.py --vault AI_Employee_Vault
    uv run python watchers/action_processor.py --once --dry-run
    uv run python watchers/action_processor.py --interval 5
        """,
    )

    parser.add_argument(
        "--vault",
        default=os.getenv("ACTION_VAULT_PATH", "AI_Employee_Vault"),
        help="Path to the vault directory (default: AI_Employee_Vault)",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=int(os.getenv("ACTION_CHECK_INTERVAL", "10")),
        help="Check interval in seconds (default: 10)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=os.getenv("DRY_RUN", "false").lower() == "true",
        help="Don't move files, just log what would happen",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Check once and exit (don't loop)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level (default: INFO)",
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format='%(asctime)s [%(name)s] %(levelname)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
        handlers=[logging.StreamHandler(sys.stdout)],
    )

    if sys.platform == 'win32' and hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')

    processor = ActionProcessor(
        vault_path=args.vault,
        check_interval=args.interval,
        dry_run=args.dry_run,
    )

    if args.once:
        items = processor.check_for_updates()
        for item in items:
            processor.create_action_file(item)
        logger.info(f"Single check complete. Processed {len(items)} action(s).")
    else:
        processor.run()


if __name__ == "__main__":
    main()
