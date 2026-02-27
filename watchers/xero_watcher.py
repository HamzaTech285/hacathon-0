#!/usr/bin/env python3
"""
Xero Watcher for Digital FTE Vault

Monitors Xero for invoices, payments, and overdue accounts via MCP server.
Creates action files in the vault's Needs_Action folder.

Usage:
    uv run python watchers/xero_watcher.py
    uv run python watchers/xero_watcher.py --vault AI_Employee_Vault --dry-run
"""

import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv

try:
    from watchers.base_watcher import BaseWatcher
    from watchers.audit_logger import AuditLogger
except ModuleNotFoundError:
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from watchers.base_watcher import BaseWatcher
    from watchers.audit_logger import AuditLogger

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("XeroWatcher")


class XeroWatcher(BaseWatcher):
    """Monitors Xero for invoices, payments and overdue accounts."""

    def __init__(
        self,
        vault_path: str,
        check_interval: int = 300,
        dry_run: bool = False,
    ):
        super().__init__(vault_path, check_interval)
        self.dry_run = dry_run
        self.needs_action.mkdir(parents=True, exist_ok=True)
        self.processed_ids_file = self.vault_path / ".xero_processed_ids.json"
        self.processed_ids = self._load_processed_ids()
        self.client_id = os.getenv("XERO_CLIENT_ID", "")
        self.client_secret = os.getenv("XERO_CLIENT_SECRET", "")
        self.token_file = "token_xero.json"
        self.access_token = None
        self.tenant_id = None

    def _load_processed_ids(self) -> set:
        if self.processed_ids_file.exists():
            try:
                return set(json.loads(self.processed_ids_file.read_text()))
            except Exception:
                return set()
        return set()

    def _save_processed_ids(self):
        self.processed_ids_file.write_text(json.dumps(list(self.processed_ids)))

    def _load_token(self) -> bool:
        if not os.path.exists(self.token_file):
            return False
        try:
            with open(self.token_file) as f:
                token_data = json.load(f)
            self.access_token = token_data.get("access_token")
            self.tenant_id = token_data.get("tenant_id")
            return bool(self.access_token and self.tenant_id)
        except Exception:
            return False

    def _api_get(self, endpoint: str) -> dict:
        if not self.access_token:
            return {}
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Xero-tenant-id": self.tenant_id,
            "Accept": "application/json",
        }
        url = f"https://api.xero.com/api.xro/2.0/{endpoint}"
        try:
            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            logger.error(f"Xero API error: {e}")
            return {}

    def check_for_updates(self) -> list:
        if not self._load_token():
            logger.warning("No Xero token found. Run OAuth flow to authenticate.")
            return []

        items = []

        # Check overdue invoices
        data = self._api_get("Invoices?where=Status%3D%22AUTHORISED%22%26%26DueDate%3C%3DDateTime.UtcNow")
        for inv in data.get("Invoices", []):
            inv_id = inv.get("InvoiceID", "")
            if inv_id and inv_id not in self.processed_ids:
                inv["_type"] = "overdue_invoice"
                items.append(inv)

        # Check newly received payments
        since = (datetime.utcnow() - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S")
        data = self._api_get(f"Payments?where=Date%3E%3DDateTime.Parse(%22{since}%22)")
        for pay in data.get("Payments", []):
            pay_id = pay.get("PaymentID", "")
            if pay_id and pay_id not in self.processed_ids:
                pay["_type"] = "payment_received"
                items.append(pay)

        logger.info(f"Found {len(items)} new Xero events")
        return items

    def create_action_file(self, item: dict) -> Path:
        item_type = item.get("_type", "xero_event")
        timestamp = datetime.now().strftime("%H%M%S")

        if item_type == "overdue_invoice":
            inv_id = item.get("InvoiceID", "")
            contact = item.get("Contact", {}).get("Name", "Unknown")
            amount = item.get("AmountDue", 0)
            due_date = item.get("DueDate", "")
            inv_number = item.get("InvoiceNumber", "")

            filename = f"XERO_OVERDUE_{inv_number}_{timestamp}.md"
            filepath = self.needs_action / filename
            content = f"""---
type: xero_overdue_invoice
invoice_id: {inv_id}
invoice_number: {inv_number}
contact: "{contact}"
amount_due: {amount}
due_date: {due_date}
created: {datetime.utcnow().isoformat()}Z
status: needs_action
---

# Overdue Invoice — {inv_number}

**Client:** {contact}
**Amount Due:** ${amount:,.2f}
**Due Date:** {due_date}

## Suggested Actions
- [ ] Send payment reminder email to {contact}
- [ ] Call client to follow up
- [ ] Apply late payment fee
- [ ] Write off (if unrecoverable)
- [ ] Archive (already resolved)

## Notes
_Add collection notes here_
"""
            record_id = inv_id

        else:  # payment_received
            pay_id = item.get("PaymentID", "")
            contact = item.get("Invoice", {}).get("Contact", {}).get("Name", "Unknown")
            amount = item.get("Amount", 0)
            date = item.get("Date", "")

            filename = f"XERO_PAYMENT_{timestamp}.md"
            filepath = self.needs_action / filename
            content = f"""---
type: xero_payment_received
payment_id: {pay_id}
contact: "{contact}"
amount: {amount}
date: {date}
created: {datetime.utcnow().isoformat()}Z
status: needs_action
---

# Payment Received

**From:** {contact}
**Amount:** ${amount:,.2f}
**Date:** {date}

## Suggested Actions
- [ ] Send payment confirmation/receipt
- [ ] Update accounting records
- [ ] Archive (no action needed)

## Notes
_Add notes here_
"""
            record_id = pay_id

        if not self.dry_run:
            filepath.write_text(content, encoding="utf-8")
            self.processed_ids.add(record_id)
            self._save_processed_ids()
            self.audit.log(
                item_type,
                actor="xero_watcher",
                target=record_id,
                parameters={"contact": item.get("Contact", {}).get("Name", "")},
                result="success",
            )
            logger.info(f"Created action file: {filename}")
        else:
            logger.info(f"[DRY RUN] Would create: {filename}")

        return filepath


def main():
    parser = argparse.ArgumentParser(description="Xero Watcher")
    parser.add_argument("--vault", default="AI_Employee_Vault")
    parser.add_argument("--interval", type=int, default=300)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()

    logging.getLogger().setLevel(getattr(logging, args.log_level.upper(), logging.INFO))

    watcher = XeroWatcher(
        vault_path=args.vault,
        check_interval=args.interval,
        dry_run=args.dry_run,
    )

    if args.once:
        items = watcher.check_for_updates()
        for item in items:
            watcher.create_action_file(item)
        logger.info(f"Processed {len(items)} Xero events")
    else:
        watcher.run()


if __name__ == "__main__":
    main()
