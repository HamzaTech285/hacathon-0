#!/usr/bin/env python3
"""
Finance Watcher for Digital FTE Vault

Monitors bank transactions via CSV or banking API and creates action files
for unusual transactions, large payments, or low balance alerts.

Usage:
    uv run python watchers/finance_watcher.py
    uv run python watchers/finance_watcher.py --vault AI_Employee_Vault --dry-run
    uv run python watchers/finance_watcher.py --csv-folder AI_Employee_Vault/Inbox
"""

import argparse
import csv
import json
import logging
import os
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

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("FinanceWatcher")

LARGE_TRANSACTION_THRESHOLD = float(os.getenv("LARGE_TRANSACTION_THRESHOLD", "500"))
LOW_BALANCE_THRESHOLD = float(os.getenv("LOW_BALANCE_THRESHOLD", "1000"))


class FinanceWatcher(BaseWatcher):
    """Monitors bank transactions from CSV files or banking API."""

    def __init__(
        self,
        vault_path: str,
        check_interval: int = 600,
        csv_folder: str = None,
        dry_run: bool = False,
    ):
        super().__init__(vault_path, check_interval)
        self.dry_run = dry_run
        self.csv_folder = Path(csv_folder) if csv_folder else self.vault_path / "Inbox"
        self.needs_action.mkdir(parents=True, exist_ok=True)
        self.processed_ids_file = self.vault_path / ".finance_processed_ids.json"
        self.processed_ids = self._load_processed_ids()
        self.processed_csvs_file = self.vault_path / ".finance_processed_csvs.json"
        self.processed_csvs = self._load_processed_csvs()

    def _load_processed_ids(self) -> set:
        if self.processed_ids_file.exists():
            try:
                return set(json.loads(self.processed_ids_file.read_text()))
            except Exception:
                return set()
        return set()

    def _save_processed_ids(self):
        self.processed_ids_file.write_text(json.dumps(list(self.processed_ids)))

    def _load_processed_csvs(self) -> set:
        if self.processed_csvs_file.exists():
            try:
                return set(json.loads(self.processed_csvs_file.read_text()))
            except Exception:
                return set()
        return set()

    def _save_processed_csvs(self):
        self.processed_csvs_file.write_text(json.dumps(list(self.processed_csvs)))

    def _parse_csv(self, csv_file: Path) -> list:
        transactions = []
        try:
            with open(csv_file, newline="", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    # Normalize common CSV column names
                    txn = {
                        "date": row.get("Date", row.get("date", row.get("Transaction Date", ""))),
                        "description": row.get("Description", row.get("description", row.get("Narrative", ""))),
                        "amount": row.get("Amount", row.get("amount", row.get("Debit", row.get("Credit", "0")))),
                        "balance": row.get("Balance", row.get("balance", row.get("Running Balance", "0"))),
                        "type": row.get("Type", row.get("type", "unknown")),
                        "_source": csv_file.name,
                    }
                    try:
                        txn["amount_float"] = float(str(txn["amount"]).replace(",", "").replace("$", ""))
                    except ValueError:
                        txn["amount_float"] = 0.0
                    try:
                        txn["balance_float"] = float(str(txn["balance"]).replace(",", "").replace("$", ""))
                    except ValueError:
                        txn["balance_float"] = 0.0

                    txn_id = f"{csv_file.name}_{txn['date']}_{txn['description']}_{txn['amount']}"
                    txn["_id"] = txn_id
                    transactions.append(txn)
        except Exception as e:
            logger.error(f"Error parsing CSV {csv_file}: {e}")
        return transactions

    def check_for_updates(self) -> list:
        flagged = []

        # Scan for CSV bank statements in csv_folder
        for csv_file in self.csv_folder.glob("*.csv"):
            if csv_file.name in self.processed_csvs:
                continue
            transactions = self._parse_csv(csv_file)
            for txn in transactions:
                txn_id = txn["_id"]
                if txn_id in self.processed_ids:
                    continue
                amount = abs(txn["amount_float"])
                balance = txn["balance_float"]

                flag_reason = None
                if amount >= LARGE_TRANSACTION_THRESHOLD:
                    flag_reason = f"Large transaction: ${amount:,.2f}"
                elif balance > 0 and balance < LOW_BALANCE_THRESHOLD:
                    flag_reason = f"Low balance: ${balance:,.2f}"

                if flag_reason:
                    txn["_flag_reason"] = flag_reason
                    flagged.append(txn)
                else:
                    # Still mark as processed so we don't re-check
                    self.processed_ids.add(txn_id)

            self.processed_csvs.add(csv_file.name)
            self._save_processed_csvs()

        logger.info(f"Found {len(flagged)} flagged transactions")
        return flagged

    def create_action_file(self, txn: dict) -> Path:
        date = txn.get("date", "")
        description = txn.get("description", "Unknown")
        amount = txn.get("amount_float", 0)
        balance = txn.get("balance_float", 0)
        flag_reason = txn.get("_flag_reason", "Flagged transaction")
        txn_type = txn.get("type", "")
        source = txn.get("_source", "")

        safe_desc = "".join(c if c.isalnum() or c in "-_" else "_" for c in description)[:30]
        timestamp = datetime.now().strftime("%H%M%S")
        filename = f"TRANSACTION_{safe_desc}_{timestamp}.md"
        filepath = self.needs_action / filename

        content = f"""---
type: bank_transaction
date: {date}
description: "{description}"
amount: {amount}
balance: {balance}
flag_reason: "{flag_reason}"
source_file: {source}
created: {datetime.utcnow().isoformat()}Z
status: needs_action
---

# Bank Transaction Alert

**Reason:** {flag_reason}
**Date:** {date}
**Description:** {description}
**Amount:** ${amount:,.2f}
**Running Balance:** ${balance:,.2f}
**Source:** {source}

## Suggested Actions
- [ ] Verify this transaction is legitimate
- [ ] Categorize for accounting (expense / income / transfer)
- [ ] Add to Odoo / Xero records
- [ ] Escalate for review
- [ ] Archive (verified, no action needed)

## Notes
_Add verification notes here_
"""

        if not self.dry_run:
            filepath.write_text(content, encoding="utf-8")
            self.processed_ids.add(txn.get("_id", ""))
            self._save_processed_ids()
            self.audit.log(
                "bank_transaction_flagged",
                actor="finance_watcher",
                target=description,
                parameters={"amount": amount, "reason": flag_reason},
                result="success",
            )
            logger.info(f"Created action file: {filename}")
        else:
            logger.info(f"[DRY RUN] Would create: {filename}")

        return filepath


def main():
    parser = argparse.ArgumentParser(description="Finance Watcher")
    parser.add_argument("--vault", default="AI_Employee_Vault")
    parser.add_argument("--interval", type=int, default=600)
    parser.add_argument("--csv-folder", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()

    logging.getLogger().setLevel(getattr(logging, args.log_level.upper(), logging.INFO))

    watcher = FinanceWatcher(
        vault_path=args.vault,
        check_interval=args.interval,
        csv_folder=args.csv_folder,
        dry_run=args.dry_run,
    )

    if args.once:
        items = watcher.check_for_updates()
        for item in items:
            watcher.create_action_file(item)
        logger.info(f"Processed {len(items)} flagged transactions")
    else:
        watcher.run()


if __name__ == "__main__":
    main()
