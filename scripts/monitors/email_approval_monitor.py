#!/usr/bin/env python3
"""
Email Approval Monitor — scripts/monitors/ wrapper

Delegates to the canonical monitor in .claude/skills/email-manager/scripts/.
This file exists so PM2 / scripts/ layout matches the spec.

Usage:
    uv run python scripts/monitors/email_approval_monitor.py --vault AI_Employee_Vault
"""

import subprocess
import sys
from pathlib import Path

skill_monitor = Path(__file__).parent.parent.parent / ".claude/skills/email-manager/scripts/email_approval_monitor.py"

if __name__ == "__main__":
    args = sys.argv[1:]
    result = subprocess.run(
        [sys.executable, str(skill_monitor)] + args,
        check=False,
    )
    sys.exit(result.returncode)
