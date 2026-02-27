#!/usr/bin/env python3
"""
Audit Logger for Digital FTE Vault

Logs every action to /Logs/YYYY-MM-DD.json with 90-day retention.

Usage:
    from watchers.audit_logger import AuditLogger
    logger = AuditLogger("AI_Employee_Vault")
    logger.log("email_send", target="client@example.com", parameters={"subject": "Invoice"}, result="success")
"""

import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path

logger = logging.getLogger("AuditLogger")


class AuditLogger:
    def __init__(self, vault_path: str, retention_days: int = 90):
        self.vault_path = Path(vault_path)
        self.logs_dir = self.vault_path / "Logs"
        self.retention_days = retention_days
        self.logs_dir.mkdir(parents=True, exist_ok=True)

    def log(
        self,
        action_type: str,
        actor: str = "claude_code",
        target: str = "",
        parameters: dict = None,
        approval_status: str = "auto",
        approved_by: str = "system",
        result: str = "success",
        error: str = "",
    ):
        entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "action_type": action_type,
            "actor": actor,
            "target": target,
            "parameters": parameters or {},
            "approval_status": approval_status,
            "approved_by": approved_by,
            "result": result,
        }
        if error:
            entry["error"] = error

        log_file = self.logs_dir / f"{datetime.utcnow().strftime('%Y-%m-%d')}.json"

        entries = []
        if log_file.exists():
            try:
                with open(log_file, "r", encoding="utf-8") as f:
                    entries = json.load(f)
            except (json.JSONDecodeError, OSError):
                entries = []

        entries.append(entry)

        with open(log_file, "w", encoding="utf-8") as f:
            json.dump(entries, f, indent=2, ensure_ascii=False)

        logger.debug(f"Logged: {action_type} -> {result}")
        self._cleanup_old_logs()

    def _cleanup_old_logs(self):
        cutoff = datetime.utcnow() - timedelta(days=self.retention_days)
        for log_file in self.logs_dir.glob("*.json"):
            try:
                file_date = datetime.strptime(log_file.stem, "%Y-%m-%d")
                if file_date < cutoff:
                    log_file.unlink()
                    logger.info(f"Deleted old log: {log_file.name}")
            except ValueError:
                pass
