"""
Centralized Audit Logger for Digital FTE

Logs all actions to Logs/YYYY-MM-DD.json in the vault.
Provides consistent logging format across all watchers and monitors.
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Any
import os

# fcntl is Unix-only, used for file locking on non-Windows platforms
if os.name != 'nt':
    import fcntl

logger = logging.getLogger(__name__)


class AuditLogger:
    """
    Centralized audit logging for all AI Employee actions.

    Log format per CLAUDE.md spec:
    {
        "timestamp": "2026-02-13T10:30:00Z",
        "action_type": "email_send",
        "actor": "email_approval_monitor",
        "target": "client@example.com",
        "parameters": {"subject": "Invoice #123"},
        "approval_status": "approved",
        "approved_by": "human",
        "result": "success"
    }
    """

    def __init__(self, vault_path: str):
        self.vault_path = Path(vault_path)
        self.logs_dir = self.vault_path / "Logs"
        self.logs_dir.mkdir(exist_ok=True)

    def _get_log_file(self, date: Optional[datetime] = None) -> Path:
        """Get the log file path for a given date."""
        if date is None:
            date = datetime.now(timezone.utc)
        return self.logs_dir / f"{date.strftime('%Y-%m-%d')}.json"

    def _read_log_file(self, filepath: Path) -> list:
        """Read existing log entries from file."""
        if not filepath.exists():
            return []
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read().strip()
                if not content:
                    return []
                return json.loads(content)
        except (json.JSONDecodeError, IOError) as e:
            logger.error(f"Error reading log file {filepath}: {e}")
            return []

    def _write_log_file(self, filepath: Path, entries: list):
        """Write log entries to file with file locking (Unix) or atomic write (Windows)."""
        try:
            # Windows doesn't support fcntl, use atomic write pattern
            if os.name == 'nt':
                temp_path = filepath.with_suffix('.tmp')
                with open(temp_path, 'w', encoding='utf-8') as f:
                    json.dump(entries, f, indent=2, ensure_ascii=False)
                temp_path.replace(filepath)
            else:
                with open(filepath, 'w', encoding='utf-8') as f:
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX)
                    try:
                        json.dump(entries, f, indent=2, ensure_ascii=False)
                    finally:
                        fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        except IOError as e:
            logger.error(f"Error writing log file {filepath}: {e}")

    def log_action(
        self,
        action_type: str,
        actor: str,
        target: str,
        parameters: Optional[dict] = None,
        approval_status: str = "n/a",
        approved_by: str = "n/a",
        result: str = "success",
        error_message: Optional[str] = None
    ) -> bool:
        """
        Log an action to the daily log file.

        Args:
            action_type: Type of action (email_send, file_process, invoice_create, etc.)
            actor: Who/what performed the action (gmail_watcher, auto_approver, etc.)
            target: Target of the action (email address, filename, etc.)
            parameters: Additional parameters (subject, amount, etc.)
            approval_status: pending, approved, rejected, auto_approved, n/a
            approved_by: human, auto, system, n/a
            result: success, failure, partial, skipped
            error_message: Error details if result is failure

        Returns:
            True if logged successfully, False otherwise
        """
        try:
            entry = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "action_type": action_type,
                "actor": actor,
                "target": target,
                "parameters": parameters or {},
                "approval_status": approval_status,
                "approved_by": approved_by,
                "result": result
            }

            if error_message:
                entry["error"] = error_message

            log_file = self._get_log_file()
            entries = self._read_log_file(log_file)
            entries.append(entry)
            self._write_log_file(log_file, entries)

            logger.debug(f"Logged action: {action_type} by {actor} -> {result}")
            return True

        except Exception as e:
            logger.error(f"Failed to log action: {e}")
            return False

    def get_daily_summary(self, date: Optional[datetime] = None) -> dict:
        """
        Get a summary of actions for a given date.

        Returns:
            {
                "date": "2026-02-13",
                "total_actions": 42,
                "by_type": {"email_send": 5, "file_process": 10, ...},
                "by_result": {"success": 38, "failure": 4},
                "by_actor": {"gmail_watcher": 15, ...},
                "approvals": {"pending": 2, "approved": 10, "rejected": 1}
            }
        """
        if date is None:
            date = datetime.now(timezone.utc)

        log_file = self._get_log_file(date)
        entries = self._read_log_file(log_file)

        summary = {
            "date": date.strftime('%Y-%m-%d'),
            "total_actions": len(entries),
            "by_type": {},
            "by_result": {},
            "by_actor": {},
            "approvals": {
                "pending": 0,
                "approved": 0,
                "rejected": 0,
                "auto_approved": 0
            },
            "errors": []
        }

        for entry in entries:
            # Count by type
            action_type = entry.get("action_type", "unknown")
            summary["by_type"][action_type] = summary["by_type"].get(action_type, 0) + 1

            # Count by result
            result = entry.get("result", "unknown")
            summary["by_result"][result] = summary["by_result"].get(result, 0) + 1

            # Count by actor
            actor = entry.get("actor", "unknown")
            summary["by_actor"][actor] = summary["by_actor"].get(actor, 0) + 1

            # Count approvals
            approval = entry.get("approval_status", "n/a")
            if approval in summary["approvals"]:
                summary["approvals"][approval] += 1

            # Collect errors
            if entry.get("error"):
                summary["errors"].append({
                    "timestamp": entry.get("timestamp"),
                    "action_type": action_type,
                    "error": entry.get("error")
                })

        return summary

    def get_recent_actions(self, limit: int = 20) -> list:
        """Get the most recent actions across all log files."""
        log_file = self._get_log_file()
        entries = self._read_log_file(log_file)
        return entries[-limit:] if entries else []

    def get_actions_by_type(self, action_type: str, date: Optional[datetime] = None) -> list:
        """Get all actions of a specific type for a given date."""
        if date is None:
            date = datetime.now(timezone.utc)

        log_file = self._get_log_file(date)
        entries = self._read_log_file(log_file)
        return [e for e in entries if e.get("action_type") == action_type]

    def get_failures(self, date: Optional[datetime] = None) -> list:
        """Get all failed actions for a given date."""
        if date is None:
            date = datetime.now(timezone.utc)

        log_file = self._get_log_file(date)
        entries = self._read_log_file(log_file)
        return [e for e in entries if e.get("result") == "failure"]


# Convenience functions for quick logging
_default_logger: Optional[AuditLogger] = None


def init_audit_logger(vault_path: str) -> AuditLogger:
    """Initialize the default audit logger."""
    global _default_logger
    _default_logger = AuditLogger(vault_path)
    return _default_logger


def log_action(*args, **kwargs) -> bool:
    """Log an action using the default logger."""
    if _default_logger is None:
        logger.warning("Audit logger not initialized. Call init_audit_logger() first.")
        return False
    return _default_logger.log_action(*args, **kwargs)


if __name__ == "__main__":
    # Test the audit logger
    import sys

    vault_path = sys.argv[1] if len(sys.argv) > 1 else "AI_Employee_Vault"

    audit = AuditLogger(vault_path)

    # Log some test actions
    audit.log_action(
        action_type="email_receive",
        actor="gmail_watcher",
        target="sender@example.com",
        parameters={"subject": "Test Email", "has_attachment": False},
        result="success"
    )

    audit.log_action(
        action_type="file_process",
        actor="filesystem_watcher",
        target="document.pdf",
        parameters={"size_kb": 1024, "type": "pdf"},
        result="success"
    )

    audit.log_action(
        action_type="email_send",
        actor="email_approval_monitor",
        target="client@example.com",
        parameters={"subject": "Invoice #123"},
        approval_status="approved",
        approved_by="human",
        result="success"
    )

    # Print summary
    summary = audit.get_daily_summary()
    print(f"\nDaily Summary for {summary['date']}:")
    print(f"  Total actions: {summary['total_actions']}")
    print(f"  By type: {summary['by_type']}")
    print(f"  By result: {summary['by_result']}")
    print(f"  Approvals: {summary['approvals']}")
