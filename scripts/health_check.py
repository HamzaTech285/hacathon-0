#!/usr/bin/env python3
"""
System Health Check for Digital FTE

Checks:
- PM2 process status
- Gmail API connectivity
- Odoo connectivity (if configured)
- Vault folder accessibility
- Recent log entries
- Disk space

Usage:
    python health_check.py [--vault PATH] [--update-dashboard] [--json]
"""

import argparse
import json
import logging
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("health_check")

# Windows console encoding fix
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')


class HealthChecker:
    """System health checker for Digital FTE."""

    def __init__(self, vault_path: str):
        self.vault_path = Path(vault_path)
        self.results = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "overall_status": "healthy",
            "checks": {}
        }

    def check_vault_folders(self) -> dict:
        """Check if required vault folders exist and are accessible."""
        required_folders = [
            "Needs_Action",
            "Pending_Approval",
            "Approved",
            "Rejected",
            "Done",
            "Plans",
            "Logs",
            "Inbox",
            "Briefings",
            "Accounting"
        ]

        result = {
            "status": "healthy",
            "folders_ok": [],
            "folders_missing": []
        }

        for folder in required_folders:
            folder_path = self.vault_path / folder
            if folder_path.exists() and folder_path.is_dir():
                result["folders_ok"].append(folder)
            else:
                result["folders_missing"].append(folder)

        if result["folders_missing"]:
            result["status"] = "warning"

        return result

    def check_pm2_processes(self) -> dict:
        """Check PM2 process status."""
        result = {
            "status": "healthy",
            "processes": [],
            "total": 0,
            "online": 0,
            "stopped": 0,
            "errored": 0
        }

        try:
            # Run pm2 jlist to get JSON output
            proc = subprocess.run(
                ["pm2", "jlist"],
                capture_output=True,
                text=True,
                timeout=10
            )

            if proc.returncode == 0:
                processes = json.loads(proc.stdout)
                result["total"] = len(processes)

                for p in processes:
                    status = p.get("pm2_env", {}).get("status", "unknown")
                    name = p.get("name", "unknown")
                    restarts = p.get("pm2_env", {}).get("restart_time", 0)

                    process_info = {
                        "name": name,
                        "status": status,
                        "restarts": restarts,
                        "memory": p.get("monit", {}).get("memory", 0) // (1024 * 1024)  # MB
                    }
                    result["processes"].append(process_info)

                    if status == "online":
                        result["online"] += 1
                    elif status == "stopped":
                        result["stopped"] += 1
                    else:
                        result["errored"] += 1

                if result["errored"] > 0 or result["stopped"] > result["total"] // 2:
                    result["status"] = "critical"
                elif result["stopped"] > 0:
                    result["status"] = "warning"

            else:
                result["status"] = "error"
                result["error"] = proc.stderr

        except FileNotFoundError:
            result["status"] = "error"
            result["error"] = "PM2 not installed or not in PATH"
        except subprocess.TimeoutExpired:
            result["status"] = "error"
            result["error"] = "PM2 command timed out"
        except json.JSONDecodeError as e:
            result["status"] = "error"
            result["error"] = f"Failed to parse PM2 output: {e}"
        except Exception as e:
            result["status"] = "error"
            result["error"] = str(e)

        return result

    def check_gmail_api(self) -> dict:
        """Check Gmail API connectivity."""
        result = {
            "status": "healthy",
            "token_exists": False,
            "credentials_exist": False
        }

        # Check for token.json
        token_path = self.vault_path.parent / "token.json"
        result["token_exists"] = token_path.exists()

        # Check for credentials.json
        creds_path = self.vault_path.parent / "credentials.json"
        result["credentials_exist"] = creds_path.exists()

        if not result["token_exists"]:
            result["status"] = "warning"
            result["message"] = "Token not found - Gmail auth may be needed"
        elif not result["credentials_exist"]:
            result["status"] = "warning"
            result["message"] = "Credentials not found"

        return result

    def check_odoo_connectivity(self) -> dict:
        """Check Odoo JSON-RPC connectivity."""
        result = {
            "status": "unknown",
            "configured": False
        }

        # Check if Odoo is configured
        odoo_host = os.getenv("ODOO_HOST")
        odoo_db = os.getenv("ODOO_DB")

        if not odoo_host or not odoo_db:
            result["status"] = "skipped"
            result["message"] = "Odoo not configured"
            return result

        result["configured"] = True

        try:
            import urllib.request
            import random

            url = f"http://{odoo_host}:{os.getenv('ODOO_PORT', '8069')}/jsonrpc"
            data = {
                "jsonrpc": "2.0",
                "method": "call",
                "params": {
                    "service": "common",
                    "method": "version",
                    "args": []
                },
                "id": random.randint(0, 1000000)
            }

            req = urllib.request.Request(
                url=url,
                data=json.dumps(data).encode('utf-8'),
                headers={"Content-Type": "application/json"}
            )

            response = urllib.request.urlopen(req, timeout=5)
            reply = json.loads(response.read().decode("utf-8"))

            if reply.get("result"):
                result["status"] = "healthy"
                result["version"] = reply["result"].get("server_version", "unknown")
            else:
                result["status"] = "error"
                result["error"] = reply.get("error", "Unknown error")

        except Exception as e:
            result["status"] = "error"
            result["error"] = str(e)

        return result

    def check_recent_logs(self) -> dict:
        """Check recent log entries for errors."""
        result = {
            "status": "healthy",
            "total_entries": 0,
            "errors": 0,
            "last_entry": None
        }

        logs_path = self.vault_path / "Logs"
        if not logs_path.exists():
            result["status"] = "warning"
            result["message"] = "Logs folder not found"
            return result

        # Check today's log
        today_log = logs_path / f"{datetime.now().strftime('%Y-%m-%d')}.json"
        if not today_log.exists():
            result["message"] = "No log file for today"
            return result

        try:
            entries = json.loads(today_log.read_text(encoding='utf-8'))
            result["total_entries"] = len(entries)

            # Count errors
            for entry in entries:
                if entry.get("result") == "failure" or entry.get("error"):
                    result["errors"] += 1

            if entries:
                result["last_entry"] = entries[-1].get("timestamp")

            if result["errors"] > 5:
                result["status"] = "warning"
            elif result["errors"] > 10:
                result["status"] = "critical"

        except (json.JSONDecodeError, IOError) as e:
            result["status"] = "error"
            result["error"] = str(e)

        return result

    def check_disk_space(self) -> dict:
        """Check available disk space."""
        result = {
            "status": "healthy"
        }

        try:
            import shutil
            total, used, free = shutil.disk_usage(self.vault_path)

            result["total_gb"] = round(total / (1024**3), 2)
            result["used_gb"] = round(used / (1024**3), 2)
            result["free_gb"] = round(free / (1024**3), 2)
            result["percent_used"] = round(used / total * 100, 1)

            if result["percent_used"] > 90:
                result["status"] = "critical"
            elif result["percent_used"] > 80:
                result["status"] = "warning"

        except Exception as e:
            result["status"] = "error"
            result["error"] = str(e)

        return result

    def check_pending_items(self) -> dict:
        """Check for stuck items in Needs_Action and Pending_Approval."""
        result = {
            "status": "healthy",
            "needs_action_count": 0,
            "pending_approval_count": 0,
            "oldest_item_days": 0
        }

        needs_action = self.vault_path / "Needs_Action"
        pending_approval = self.vault_path / "Pending_Approval"

        if needs_action.exists():
            items = list(needs_action.glob("*.md"))
            result["needs_action_count"] = len(items)

            # Check for old items
            for item in items:
                age_days = (datetime.now() - datetime.fromtimestamp(item.stat().st_mtime)).days
                if age_days > result["oldest_item_days"]:
                    result["oldest_item_days"] = age_days

        if pending_approval.exists():
            result["pending_approval_count"] = len(list(pending_approval.glob("*.md")))

        if result["oldest_item_days"] > 7:
            result["status"] = "warning"
        elif result["oldest_item_days"] > 14:
            result["status"] = "critical"

        return result

    def run_all_checks(self) -> dict:
        """Run all health checks."""
        self.results["checks"]["vault_folders"] = self.check_vault_folders()
        self.results["checks"]["pm2_processes"] = self.check_pm2_processes()
        self.results["checks"]["gmail_api"] = self.check_gmail_api()
        self.results["checks"]["odoo"] = self.check_odoo_connectivity()
        self.results["checks"]["recent_logs"] = self.check_recent_logs()
        self.results["checks"]["disk_space"] = self.check_disk_space()
        self.results["checks"]["pending_items"] = self.check_pending_items()

        # Determine overall status
        statuses = [check["status"] for check in self.results["checks"].values()]

        if "critical" in statuses:
            self.results["overall_status"] = "critical"
        elif "error" in statuses:
            self.results["overall_status"] = "error"
        elif "warning" in statuses:
            self.results["overall_status"] = "warning"
        else:
            self.results["overall_status"] = "healthy"

        return self.results

    def update_dashboard(self):
        """Update Dashboard.md with health status."""
        dashboard_path = self.vault_path / "Dashboard.md"
        if not dashboard_path.exists():
            logger.warning("Dashboard.md not found")
            return

        content = dashboard_path.read_text(encoding='utf-8')

        # Update system health section if it exists
        pm2_info = self.results["checks"].get("pm2_processes", {})
        status_emoji = {
            "healthy": "🟢",
            "warning": "🟡",
            "error": "🔴",
            "critical": "🔴"
        }

        health_section = f"""## System Health

**Last Check:** {datetime.now().strftime('%Y-%m-%d %H:%M')}
**Overall Status:** {status_emoji.get(self.results['overall_status'], '⚪')} {self.results['overall_status'].upper()}

### PM2 Processes
| Process | Status |
|---------|--------|
"""
        for proc in pm2_info.get("processes", []):
            status = "🟢" if proc["status"] == "online" else "🔴"
            health_section += f"| {proc['name']} | {status} {proc['status']} |\n"

        # Try to update existing section or append
        if "## System Health" in content:
            import re
            content = re.sub(
                r'## System Health.*?(?=## |$)',
                health_section,
                content,
                flags=re.DOTALL
            )
        else:
            content += f"\n---\n\n{health_section}"

        dashboard_path.write_text(content, encoding='utf-8')
        logger.info("Dashboard updated with health status")


def main():
    parser = argparse.ArgumentParser(description="Digital FTE Health Check")
    parser.add_argument(
        "--vault", "-v",
        default=os.getenv("VAULT_PATH", "AI_Employee_Vault"),
        help="Path to Obsidian vault"
    )
    parser.add_argument(
        "--update-dashboard", "-u",
        action="store_true",
        help="Update Dashboard.md with health status"
    )
    parser.add_argument(
        "--json", "-j",
        action="store_true",
        help="Output as JSON"
    )

    args = parser.parse_args()

    checker = HealthChecker(args.vault)
    results = checker.run_all_checks()

    if args.update_dashboard:
        checker.update_dashboard()

    if args.json:
        print(json.dumps(results, indent=2))
    else:
        # Human-readable output
        status_emoji = {
            "healthy": "🟢",
            "warning": "🟡",
            "error": "🔴",
            "critical": "🔴",
            "skipped": "⚪",
            "unknown": "⚪"
        }

        print(f"\n{'='*50}")
        print(f"Digital FTE Health Check")
        print(f"{'='*50}\n")

        print(f"Overall Status: {status_emoji.get(results['overall_status'], '⚪')} {results['overall_status'].upper()}")
        print(f"Timestamp: {results['timestamp']}\n")

        for check_name, check_result in results["checks"].items():
            status = check_result.get("status", "unknown")
            emoji = status_emoji.get(status, "⚪")
            print(f"{emoji} {check_name}: {status}")

            # Print details for non-healthy checks
            if status not in ["healthy", "skipped"]:
                if "error" in check_result:
                    print(f"   └─ Error: {check_result['error']}")
                if "message" in check_result:
                    print(f"   └─ {check_result['message']}")

        # PM2 process details
        pm2 = results["checks"].get("pm2_processes", {})
        if pm2.get("processes"):
            print(f"\nPM2 Processes ({pm2['online']}/{pm2['total']} online):")
            for proc in pm2["processes"]:
                emoji = "🟢" if proc["status"] == "online" else "🔴"
                print(f"  {emoji} {proc['name']}: {proc['status']} (restarts: {proc['restarts']})")

        print(f"\n{'='*50}\n")


if __name__ == "__main__":
    main()
