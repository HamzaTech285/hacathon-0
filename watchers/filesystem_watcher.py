#!/usr/bin/env python3
"""
Filesystem Watcher for Digital FTE Vault

Monitors a drop folder (default: Inbox/) for new files and creates
action files in the vault's Needs_Action folder.

Usage:
    uv run python watchers/filesystem_watcher.py
    uv run python watchers/filesystem_watcher.py --vault AI_Employee_Vault --dry-run
    uv run python watchers/filesystem_watcher.py --watch-folder AI_Employee_Vault/Inbox
    uv run python watchers/filesystem_watcher.py --log-level DEBUG
"""

import argparse
import json
import logging
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

logger = logging.getLogger("FilesystemWatcher")


class DropFolderHandler(FileSystemEventHandler):
    """
    Watches a folder for new files and creates action .md files
    in the vault's Needs_Action/ folder with YAML frontmatter.
    """

    def __init__(self, vault_path: str, dry_run: bool = False):
        super().__init__()
        self.vault_path = Path(vault_path)
        self.needs_action = self.vault_path / "Needs_Action"
        self.logs_dir = self.vault_path / "Logs"
        self.dry_run = dry_run

        # Ensure directories exist
        for d in [self.needs_action, self.logs_dir]:
            d.mkdir(parents=True, exist_ok=True)

    def on_created(self, event):
        if event.is_directory:
            return

        source = Path(event.src_path)

        # Skip hidden files and temp files
        if source.name.startswith('.') or source.name.startswith('~'):
            logger.debug(f"Skipping hidden/temp file: {source.name}")
            return

        logger.info(f"New file detected: {source.name}")

        try:
            # Copy file to Needs_Action
            dest = self.needs_action / f"FILE_{source.name}"
            if not self.dry_run:
                shutil.copy2(str(source), str(dest))
                logger.info(f"Copied to: {dest.name}")

            # Create metadata action file
            self._create_action_file(source, dest)

        except Exception as e:
            logger.error(f"Error processing {source.name}: {e}")

    def _create_action_file(self, source: Path, dest: Path):
        """Create a .md action file with YAML frontmatter."""
        try:
            file_size = source.stat().st_size
        except OSError:
            file_size = 0

        timestamp = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")
        date_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Determine file type category
        ext = source.suffix.lower()
        type_map = {
            '.pdf': 'document', '.docx': 'document', '.doc': 'document',
            '.xlsx': 'spreadsheet', '.xls': 'spreadsheet', '.csv': 'spreadsheet',
            '.jpg': 'image', '.jpeg': 'image', '.png': 'image', '.gif': 'image',
            '.txt': 'text', '.md': 'text',
            '.zip': 'archive', '.rar': 'archive', '.7z': 'archive',
        }
        file_category = type_map.get(ext, 'other')

        # Format file size
        if file_size < 1024:
            size_str = f"{file_size} B"
        elif file_size < 1024 * 1024:
            size_str = f"{file_size / 1024:.1f} KB"
        else:
            size_str = f"{file_size / (1024 * 1024):.1f} MB"

        content = f"""---
type: file_drop
source: filesystem_watcher
original_name: "{source.name}"
file_type: "{file_category}"
extension: "{ext}"
size: {file_size}
size_human: "{size_str}"
received: "{date_str}"
priority: medium
status: pending
response_status: waiting
created: {timestamp}
---

# New File: {source.name}

## File Details
- **Name:** {source.name}
- **Type:** {file_category} ({ext})
- **Size:** {size_str}
- **Received:** {date_str}

## Response Options
> Check ONE box to process this file.

- [ ] Process with Claude (analyze/summarize content)
- [ ] Move to Archive (Done)
- [ ] Convert to Markdown (for .docx/.pdf files)
- [ ] Escalate to Pending Approval

## Processing Notes
> Add any notes about how to process this file:

"""

        meta_path = self.needs_action / f"FILE_{source.stem}.md"

        if self.dry_run:
            logger.info(f"[DRY RUN] Would create: {meta_path.name}")
            logger.info(f"  File: {source.name} ({size_str})")
        else:
            meta_path.write_text(content, encoding='utf-8')
            logger.info(f"Created action file: {meta_path.name}")

        # Log the detection
        self._log_detection(source, file_category, file_size)

    def _log_detection(self, source: Path, category: str, size: int):
        """Append a detection record to today's log file."""
        today = datetime.now().strftime("%Y-%m-%d")
        log_file = self.logs_dir / f"filesystem_watcher_{today}.json"

        record = {
            "timestamp": datetime.now().isoformat(),
            "action_type": "file_detected",
            "actor": "filesystem_watcher",
            "filename": source.name,
            "category": category,
            "size": size,
            "dry_run": self.dry_run,
        }

        try:
            with open(log_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(record) + '\n')
        except Exception as e:
            logger.warning(f"Could not write to log file: {e}")


def main():
    """CLI entry point for the Filesystem Watcher."""
    load_dotenv()

    parser = argparse.ArgumentParser(
        description="Filesystem Watcher for Digital FTE Vault - "
                    "Monitors a drop folder and creates action files.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Examples:
    uv run python watchers/filesystem_watcher.py
    uv run python watchers/filesystem_watcher.py --vault AI_Employee_Vault --dry-run
    uv run python watchers/filesystem_watcher.py --watch-folder AI_Employee_Vault/Inbox
    uv run python watchers/filesystem_watcher.py --log-level DEBUG
        """,
    )

    parser.add_argument(
        "--vault",
        default=os.getenv("FS_VAULT_PATH", "AI_Employee_Vault"),
        help="Path to the vault directory (default: AI_Employee_Vault)",
    )
    parser.add_argument(
        "--watch-folder",
        default=os.getenv("FS_WATCH_FOLDER", None),
        help="Folder to watch (default: <vault>/Inbox)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=os.getenv("DRY_RUN", "false").lower() == "true",
        help="Don't create files, just log what would be created",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level (default: INFO)",
    )

    args = parser.parse_args()

    # Configure logging
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format='%(asctime)s [%(name)s] %(levelname)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
        handlers=[logging.StreamHandler(sys.stdout)],
    )

    # Fix Windows encoding
    if sys.platform == 'win32' and hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')

    # Determine watch folder
    vault_path = Path(args.vault)
    if args.watch_folder:
        watch_folder = Path(args.watch_folder)
    else:
        watch_folder = vault_path / "Inbox"

    # Ensure watch folder exists
    watch_folder.mkdir(parents=True, exist_ok=True)

    logger.info("=" * 60)
    logger.info("FILESYSTEM WATCHER - Digital FTE Vault")
    logger.info("=" * 60)
    logger.info(f"Vault:        {vault_path}")
    logger.info(f"Watch folder: {watch_folder}")
    logger.info(f"Dry run:      {args.dry_run}")
    logger.info("=" * 60)
    logger.info("Press Ctrl+C to stop.")
    logger.info("")

    # Create handler and observer
    handler = DropFolderHandler(
        vault_path=str(vault_path),
        dry_run=args.dry_run,
    )
    observer = Observer()
    observer.schedule(handler, path=str(watch_folder), recursive=False)
    observer.start()

    logger.info(f"Watching {watch_folder} for new files...")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("")
        logger.info("Shutting down Filesystem Watcher...")
        observer.stop()

    observer.join()
    logger.info("Goodbye.")


if __name__ == "__main__":
    main()
