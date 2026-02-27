#!/usr/bin/env python3
"""
Odoo Watcher for Digital FTE

Monitors Odoo Community Edition for:
- New invoices created
- Overdue invoices
- New payments received
- Low balance warnings

Creates action files in Needs_Action/ for Claude to process.
"""

import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# Add parent directory for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
from watchers.base_watcher import BaseWatcher

load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)

# Windows console encoding fix
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')


class OdooWatcher(BaseWatcher):
    """
    Watcher for Odoo Community Edition.

    Monitors:
    - New invoices (not seen before)
    - Overdue invoices (past due date)
    - New payments received
    """

    def __init__(
        self,
        vault_path: str,
        check_interval: int = 300,
        dry_run: bool = False
    ):
        super().__init__(vault_path, check_interval)
        self.dry_run = dry_run

        # Odoo connection settings
        self.host = os.getenv("ODOO_HOST", "localhost")
        self.port = int(os.getenv("ODOO_PORT", "8069"))
        self.database = os.getenv("ODOO_DB", "odoo")
        self.user = os.getenv("ODOO_USER", "admin")
        self.password = os.getenv("ODOO_PASSWORD", "admin")

        self.url = f"http://{self.host}:{self.port}/jsonrpc"
        self.uid = None

        # State tracking
        self.processed_file = self.vault_path / ".odoo_processed_ids.json"
        self.processed_ids = self._load_processed_ids()

        # Ensure folders exist
        self.needs_action.mkdir(parents=True, exist_ok=True)
        (self.vault_path / "Accounting").mkdir(exist_ok=True)

        self.logger = logging.getLogger("OdooWatcher")

    def _load_processed_ids(self) -> dict:
        """Load previously processed IDs."""
        if self.processed_file.exists():
            try:
                with open(self.processed_file, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
        return {"invoices": [], "payments": [], "overdue_notified": []}

    def _save_processed_ids(self):
        """Save processed IDs to file."""
        if not self.dry_run:
            with open(self.processed_file, 'w') as f:
                json.dump(self.processed_ids, f, indent=2)

    def _json_rpc(self, method: str, params: dict):
        """Execute a JSON-RPC call to Odoo."""
        import random
        import urllib.request

        data = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
            "id": random.randint(0, 1000000000),
        }
        req = urllib.request.Request(
            url=self.url,
            data=json.dumps(data).encode('utf-8'),
            headers={"Content-Type": "application/json"},
        )
        try:
            response = urllib.request.urlopen(req, timeout=30)
            reply = json.loads(response.read().decode("utf-8"))
            if reply.get("error"):
                raise Exception(f"Odoo error: {reply['error']}")
            return reply.get("result")
        except Exception as e:
            raise Exception(f"Odoo connection failed: {e}")

    def _call(self, service: str, method: str, *args):
        """Call an Odoo service method."""
        return self._json_rpc("call", {
            "service": service,
            "method": method,
            "args": list(args)
        })

    def _login(self) -> bool:
        """Login to Odoo."""
        try:
            self.uid = self._call("common", "login", self.database, self.user, self.password)
            if self.uid:
                self.logger.info(f"Connected to Odoo as user ID: {self.uid}")
                return True
            else:
                self.logger.error("Odoo login failed - check credentials")
                return False
        except Exception as e:
            self.logger.error(f"Odoo connection error: {e}")
            return False

    def _execute(self, model: str, method: str, *args, **kwargs):
        """Execute a model method."""
        if not self.uid:
            if not self._login():
                return None
        return self._call(
            "object", "execute_kw",
            self.database, self.uid, self.password,
            model, method, list(args), kwargs
        )

    def check_for_updates(self) -> list:
        """Check Odoo for new items to process."""
        items = []

        try:
            # Ensure logged in
            if not self.uid:
                if not self._login():
                    return []

            # Check for new invoices
            new_invoices = self._check_new_invoices()
            items.extend(new_invoices)

            # Check for overdue invoices
            overdue = self._check_overdue_invoices()
            items.extend(overdue)

            # Check for new payments
            new_payments = self._check_new_payments()
            items.extend(new_payments)

            self.logger.info(f"Found {len(items)} new items to process")

        except Exception as e:
            self.logger.error(f"Error checking Odoo: {e}")
            # Reset connection on error
            self.uid = None

        return items

    def _check_new_invoices(self) -> list:
        """Check for new customer invoices."""
        items = []

        invoices = self._execute(
            "account.move", "search_read",
            [
                ["move_type", "=", "out_invoice"],
                ["state", "=", "posted"]
            ],
            fields=["id", "name", "partner_id", "invoice_date", "invoice_date_due",
                    "amount_total", "amount_residual", "payment_state", "ref"]
        )

        if not invoices:
            return []

        for inv in invoices:
            inv_id = inv["id"]
            if inv_id not in self.processed_ids.get("invoices", []):
                items.append({
                    "type": "new_invoice",
                    "data": inv
                })
                self.processed_ids.setdefault("invoices", []).append(inv_id)

        return items

    def _check_overdue_invoices(self) -> list:
        """Check for overdue invoices (not yet notified)."""
        items = []
        from datetime import date

        today = date.today().isoformat()

        invoices = self._execute(
            "account.move", "search_read",
            [
                ["move_type", "=", "out_invoice"],
                ["state", "=", "posted"],
                ["payment_state", "!=", "paid"],
                ["invoice_date_due", "<", today]
            ],
            fields=["id", "name", "partner_id", "invoice_date_due", "amount_residual",
                    "amount_total", "ref"]
        )

        if not invoices:
            return []

        for inv in invoices:
            inv_id = inv["id"]
            if inv_id not in self.processed_ids.get("overdue_notified", []):
                items.append({
                    "type": "overdue_invoice",
                    "data": inv
                })
                self.processed_ids.setdefault("overdue_notified", []).append(inv_id)

        return items

    def _check_new_payments(self) -> list:
        """Check for new payments received."""
        items = []

        payments = self._execute(
            "account.payment", "search_read",
            [
                ["payment_type", "=", "inbound"],
                ["state", "=", "posted"]
            ],
            # Note: 'ref' field may not exist on account.payment in all Odoo versions
            # Using 'memo' or 'communication' instead where available
            fields=["id", "name", "partner_id", "amount", "date", "memo"]
        )

        if not payments:
            return []

        for payment in payments:
            pay_id = payment["id"]
            if pay_id not in self.processed_ids.get("payments", []):
                items.append({
                    "type": "new_payment",
                    "data": payment
                })
                self.processed_ids.setdefault("payments", []).append(pay_id)

        return items

    def create_action_file(self, item: dict) -> Path:
        """Create an action file for the item."""
        item_type = item["type"]
        data = item["data"]

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

        if item_type == "new_invoice":
            return self._create_invoice_file(data, timestamp)
        elif item_type == "overdue_invoice":
            return self._create_overdue_file(data, timestamp)
        elif item_type == "new_payment":
            return self._create_payment_file(data, timestamp)

        return None

    def _create_invoice_file(self, inv: dict, timestamp: str) -> Path:
        """Create action file for new invoice."""
        partner = inv.get("partner_id", [None, "Unknown"])
        partner_name = partner[1] if isinstance(partner, list) else str(partner)

        filename = f"ODOO_INVOICE_{inv['name']}_{timestamp}.md"
        filepath = self.needs_action / filename

        content = f"""---
type: odoo_invoice
source: odoo_watcher
priority: medium
status: pending
response_status: waiting
created: {datetime.now(timezone.utc).isoformat()}
odoo_id: {inv['id']}
---

# New Invoice Created: {inv['name']}

## Details

| Field | Value |
|-------|-------|
| **Invoice Number** | {inv['name']} |
| **Customer** | {partner_name} |
| **Date** | {inv.get('invoice_date', 'N/A')} |
| **Due Date** | {inv.get('invoice_date_due', 'N/A')} |
| **Total Amount** | ${inv.get('amount_total', 0):,.2f} |
| **Amount Due** | ${inv.get('amount_residual', 0):,.2f} |
| **Payment Status** | {inv.get('payment_state', 'N/A')} |
| **Reference** | {inv.get('ref', 'N/A')} |

## Response Options
> Check ONE box below.

- [ ] Send Invoice to Customer via Email
- [ ] Mark as Reviewed (move to Done)
- [ ] Schedule Payment Reminder (14 days)
- [ ] Escalate to Pending Approval

## Email Override
> Customize the invoice email (leave blank for default):

## Raw Data

```json
{json.dumps(inv, indent=2, default=str)}
```
"""

        if self.dry_run:
            self.logger.info(f"[DRY RUN] Would create: {filepath}")
        else:
            filepath.write_text(content, encoding='utf-8')
            self.logger.info(f"Created action file: {filepath}")
            self._save_processed_ids()

        return filepath

    def _create_overdue_file(self, inv: dict, timestamp: str) -> Path:
        """Create action file for overdue invoice."""
        partner = inv.get("partner_id", [None, "Unknown"])
        partner_name = partner[1] if isinstance(partner, list) else str(partner)

        filename = f"ODOO_OVERDUE_{inv['name']}_{timestamp}.md"
        filepath = self.needs_action / filename

        content = f"""---
type: odoo_overdue
source: odoo_watcher
priority: high
status: pending
response_status: waiting
created: {datetime.now(timezone.utc).isoformat()}
odoo_id: {inv['id']}
---

# OVERDUE Invoice: {inv['name']}

## Alert: Payment Past Due

| Field | Value |
|-------|-------|
| **Invoice Number** | {inv['name']} |
| **Customer** | {partner_name} |
| **Due Date** | {inv.get('invoice_date_due', 'N/A')} |
| **Amount Overdue** | ${inv.get('amount_residual', 0):,.2f} |
| **Original Total** | ${inv.get('amount_total', 0):,.2f} |

## Response Options
> Check ONE box below.

- [ ] Send Payment Reminder Email
- [ ] Call Customer (create task)
- [ ] Mark as Reviewed (move to Done)
- [ ] Escalate to Pending Approval

## Custom Reminder Message
> Write custom reminder text (leave blank for template):

## Suggested Email Template

Subject: Payment Reminder - Invoice {inv['name']}

Dear {partner_name},

This is a friendly reminder that invoice {inv['name']} for ${inv.get('amount_residual', 0):,.2f} was due on {inv.get('invoice_date_due', 'N/A')}.

Please process payment at your earliest convenience.

Best regards

## Raw Data

```json
{json.dumps(inv, indent=2, default=str)}
```
"""

        if self.dry_run:
            self.logger.info(f"[DRY RUN] Would create: {filepath}")
        else:
            filepath.write_text(content, encoding='utf-8')
            self.logger.info(f"Created action file: {filepath}")
            self._save_processed_ids()

        return filepath

    def _create_payment_file(self, payment: dict, timestamp: str) -> Path:
        """Create action file for new payment."""
        partner = payment.get("partner_id", [None, "Unknown"])
        partner_name = partner[1] if isinstance(partner, list) else str(partner)

        filename = f"ODOO_PAYMENT_{payment.get('name', 'NEW')}_{timestamp}.md"
        filepath = self.needs_action / filename

        content = f"""---
type: odoo_payment
source: odoo_watcher
priority: low
status: pending
response_status: waiting
created: {datetime.now(timezone.utc).isoformat()}
odoo_id: {payment['id']}
---

# Payment Received: {payment.get('name', 'NEW')}

## Details

| Field | Value |
|-------|-------|
| **Payment Number** | {payment.get('name', 'N/A')} |
| **Customer** | {partner_name} |
| **Amount** | ${payment.get('amount', 0):,.2f} |
| **Date** | {payment.get('date', 'N/A')} |
| **Memo** | {payment.get('memo', 'N/A')} |

## Response Options
> Check ONE box below.

- [ ] Send Thank You Email to Customer
- [ ] Mark as Reviewed (move to Done)
- [ ] Reconcile with Invoice (create task)
- [ ] Escalate to Pending Approval

## Raw Data

```json
{json.dumps(payment, indent=2, default=str)}
```
"""

        if self.dry_run:
            self.logger.info(f"[DRY RUN] Would create: {filepath}")
        else:
            filepath.write_text(content, encoding='utf-8')
            self.logger.info(f"Created action file: {filepath}")
            self._save_processed_ids()

        return filepath

    def update_accounting_file(self):
        """Update the Current_Month.md file with latest data."""
        try:
            if not self.uid:
                if not self._login():
                    return

            # Get open invoices
            open_invoices = self._execute(
                "account.move", "search_read",
                [
                    ["move_type", "=", "out_invoice"],
                    ["state", "=", "posted"],
                    ["payment_state", "!=", "paid"]
                ],
                fields=["name", "partner_id", "amount_total", "amount_residual", "invoice_date_due"]
            )

            # Calculate totals
            total_outstanding = sum(inv.get("amount_residual", 0) for inv in (open_invoices or []))

            self.logger.info(f"Total outstanding: ${total_outstanding:,.2f}")

            # Update Current_Month.md (simplified - in production would merge with existing)
            # This is informational only, not replacing the file

        except Exception as e:
            self.logger.error(f"Error updating accounting file: {e}")


def main():
    parser = argparse.ArgumentParser(description="Odoo Watcher for Digital FTE")
    parser.add_argument(
        "--vault", "-v",
        default=os.getenv("VAULT_PATH", "AI_Employee_Vault"),
        help="Path to Obsidian vault"
    )
    parser.add_argument(
        "--interval", "-i",
        type=int,
        default=int(os.getenv("ODOO_CHECK_INTERVAL", "300")),
        help="Check interval in seconds (default: 300)"
    )
    parser.add_argument(
        "--dry-run", "-d",
        action="store_true",
        default=os.getenv("DRY_RUN", "false").lower() == "true",
        help="Don't create files, just log"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run once and exit"
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level"
    )

    args = parser.parse_args()

    logging.getLogger().setLevel(getattr(logging, args.log_level))

    watcher = OdooWatcher(
        vault_path=args.vault,
        check_interval=args.interval,
        dry_run=args.dry_run
    )

    if args.once:
        items = watcher.check_for_updates()
        for item in items:
            watcher.create_action_file(item)
        print(f"Processed {len(items)} items")
    else:
        watcher.run()


if __name__ == "__main__":
    main()
