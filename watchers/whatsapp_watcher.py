#!/usr/bin/env python3
"""
WhatsApp Watcher for Digital FTE Vault

Monitors WhatsApp Web for unread messages matching keywords and creates
action files in the vault's Needs_Action folder.

Requires a persistent Chrome/Chromium profile with WhatsApp Web already
logged in. Uses Playwright to connect via persistent context.

Usage:
    uv run python watchers/whatsapp_watcher.py --once
    uv run python watchers/whatsapp_watcher.py --vault AI_Employee_Vault --dry-run
    uv run python watchers/whatsapp_watcher.py --session-path ./whatsapp_session
    uv run python watchers/whatsapp_watcher.py --keywords "urgent,invoice,payment"
"""

import argparse
import json
import logging
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
except ImportError:
    print("Error: Playwright not installed. Run: uv sync && uv run playwright install chromium")
    sys.exit(1)

try:
    from watchers.base_watcher import BaseWatcher
except ModuleNotFoundError:
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from watchers.base_watcher import BaseWatcher

logger = logging.getLogger("WhatsAppWatcher")

DEFAULT_KEYWORDS = [
    'urgent', 'asap', 'invoice', 'payment', 'help',
    'deadline', 'meeting', 'important', 'call me', 'respond',
]

WHATSAPP_URL = "https://web.whatsapp.com"


class WhatsAppWatcher(BaseWatcher):
    """
    Monitors WhatsApp Web for unread messages matching keywords.
    Creates action files in Needs_Action/ with YAML frontmatter.
    """

    def __init__(
        self,
        vault_path: str,
        session_path: str = "whatsapp_session",
        check_interval: int = 30,
        keywords: list[str] | None = None,
        dry_run: bool = False,
        headless: bool = True,
    ):
        super().__init__(vault_path, check_interval)

        self.session_path = Path(session_path)
        self.keywords = keywords or DEFAULT_KEYWORDS
        self.dry_run = dry_run
        self.headless = headless

        # Persistent processed IDs
        self.processed_ids_file = self.vault_path / ".whatsapp_processed_ids.json"
        self.processed_ids = self._load_processed_ids()

        # Vault subdirectories
        self.logs_dir = self.vault_path / "Logs"
        for d in [self.needs_action, self.logs_dir]:
            d.mkdir(parents=True, exist_ok=True)

        # Session directory
        self.session_path.mkdir(parents=True, exist_ok=True)

        self.logger.info(f"WhatsApp Watcher initialized. Vault: {vault_path}")
        self.logger.info(f"Session: {self.session_path}")
        self.logger.info(f"Keywords: {', '.join(self.keywords)}")
        self.logger.info(f"Dry run: {self.dry_run}")

    # ── Processed IDs Persistence ────────────────────────────────

    def _load_processed_ids(self) -> set:
        if self.processed_ids_file.exists():
            try:
                data = json.loads(self.processed_ids_file.read_text(encoding='utf-8'))
                ids = set(data.get("processed_ids", []))
                self.logger.info(f"Loaded {len(ids)} previously processed message IDs")
                return ids
            except (json.JSONDecodeError, KeyError):
                self.logger.warning("Corrupted processed IDs file. Starting fresh.")
        return set()

    def _save_processed_ids(self):
        data = {
            "processed_ids": list(self.processed_ids),
            "last_updated": datetime.now().isoformat(),
            "count": len(self.processed_ids),
        }
        self.processed_ids_file.write_text(
            json.dumps(data, indent=2), encoding='utf-8'
        )

    # ── check_for_updates ────────────────────────────────────────

    def check_for_updates(self, page=None) -> list:
        """
        Scan WhatsApp Web for unread chats matching keywords.
        If a Playwright page is passed, reuse it (persistent browser mode).
        Otherwise, open a new browser (--once mode).
        Returns a list of dicts with sender, text, timestamp info.
        """
        messages = []
        own_browser = False

        try:
            if page is None:
                # --once mode: open browser, scan, close
                own_browser = True
                self._pw = sync_playwright().start()
                self._browser = self._pw.chromium.launch_persistent_context(
                    str(self.session_path),
                    headless=False,
                    args=[
                        "--disable-blink-features=AutomationControlled",
                        "--window-position=-2400,-2400",
                        "--window-size=1280,800",
                    ],
                )
                page = self._browser.pages[0] if self._browser.pages else self._browser.new_page()
                page.goto(WHATSAPP_URL, wait_until="domcontentloaded", timeout=60000)

                try:
                    page.wait_for_selector(
                        '[data-testid="chat-list"], [aria-label="Chat list"], '
                        'div[role="list"], div[aria-label*="chat" i]',
                        timeout=45000,
                    )
                except PlaywrightTimeout:
                    self.logger.warning(
                        "WhatsApp chat list not found. You may need to scan the QR code. "
                        "Run with --no-headless to see the browser."
                    )
                    self._browser.close()
                    self._pw.stop()
                    return []

                self.logger.info("WhatsApp Web loaded. Scanning unread chats...")
                time.sleep(4)
            else:
                # Persistent mode: just reload to refresh chat list
                try:
                    page.reload(wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_selector(
                        '[data-testid="chat-list"], [aria-label="Chat list"], '
                        'div[role="list"], div[aria-label*="chat" i]',
                        timeout=30000,
                    )
                except Exception as e:
                    self.logger.warning(f"Page reload failed: {e}")
                    return []
                time.sleep(3)

            # ── DOM scan (runs for both --once and persistent modes) ──
            self.logger.info("Scanning unread chats...")

            # Use JavaScript to extract unread chat data directly from the DOM.
            # This is more reliable than chaining Python selectors because we
            # can walk the DOM tree in a single evaluate() call.
            chat_data = page.evaluate("""() => {
                const results = [];

                // Strategy 1: Find unread badges via aria-label (confirmed working)
                const unreadSpans = document.querySelectorAll('span[aria-label*="unread" i]');

                for (const span of unreadSpans) {
                    // Walk up to find the chat row container.
                    // Try multiple parent selectors since WhatsApp changes these.
                    let chatRow = span.closest('[data-testid="cell-frame-container"]');
                    if (!chatRow) chatRow = span.closest('div[role="listitem"]');
                    if (!chatRow) chatRow = span.closest('div[role="row"]');
                    if (!chatRow) chatRow = span.closest('div[tabindex="-1"]');
                    if (!chatRow) chatRow = span.closest('a[role="listitem"]');

                    // Generic fallback: walk up until we find a div that looks
                    // like a chat row (has enough depth and reasonable size)
                    if (!chatRow) {
                        let el = span.parentElement;
                        for (let depth = 0; depth < 15 && el; depth++) {
                            const rect = el.getBoundingClientRect();
                            if (rect.width > 200 && rect.height > 50 && rect.height < 120) {
                                const parent = el.parentElement;
                                if (parent && parent.children.length > 2) {
                                    chatRow = el;
                                    break;
                                }
                            }
                            el = el.parentElement;
                        }
                    }

                    if (!chatRow) continue;

                    // Extract all text from the chat row
                    const fullText = chatRow.innerText || '';
                    const lines = fullText.split('\\n').map(l => l.trim()).filter(l => l.length > 0);

                    if (lines.length === 0) continue;

                    // Filter out lines that are just numbers (unread count badges)
                    // or time stamps like "10:30" or "Yesterday"
                    const timePattern = /^\\d{1,2}[:.:]\\d{2}(\\s*[APap][Mm])?$/;
                    const datePattern = /^(yesterday|today|\\d{1,2}\\/\\d{1,2}\\/\\d{2,4})$/i;
                    const numberOnly = /^\\d+$/;

                    const contentLines = lines.filter(l =>
                        !timePattern.test(l) &&
                        !datePattern.test(l) &&
                        !numberOnly.test(l) &&
                        l.length > 1
                    );

                    // First content line is typically the sender/chat name
                    const sender = contentLines[0] || lines[0] || 'Unknown';

                    // Skip non-chat elements (search bar, header, etc.)
                    const skipPatterns = [
                        'search or start a new chat',
                        'ask meta ai',
                        'new chat',
                        'archived',
                    ];
                    if (skipPatterns.some(p => sender.toLowerCase().includes(p))) continue;

                    // Last content line is typically the message preview
                    const preview = contentLines.length > 1
                        ? contentLines[contentLines.length - 1]
                        : '';

                    // Get the unread count from the aria-label
                    const ariaLabel = span.getAttribute('aria-label') || '';
                    const countMatch = ariaLabel.match(/(\\d+)/);
                    const unreadCount = countMatch ? parseInt(countMatch[1]) : 1;

                    results.push({
                        sender: sender,
                        preview: preview,
                        unreadCount: unreadCount,
                        ariaLabel: ariaLabel,
                        allLines: contentLines.slice(0, 5),
                    });
                }

                // Strategy 2: If no aria-label spans found, try data-testid badges
                if (results.length === 0) {
                    const badges = document.querySelectorAll(
                        'span[data-testid="icon-unread-count"], ' +
                        '[data-testid="unread-count"]'
                    );
                    for (const badge of badges) {
                        let chatRow = badge.closest('div[role="listitem"]');
                        if (!chatRow) chatRow = badge.closest('div[tabindex="-1"]');
                        if (!chatRow) {
                            let el = badge.parentElement;
                            for (let d = 0; d < 15 && el; d++) {
                                const r = el.getBoundingClientRect();
                                if (r.width > 200 && r.height > 50 && r.height < 120) {
                                    chatRow = el;
                                    break;
                                }
                                el = el.parentElement;
                            }
                        }
                        if (!chatRow) continue;
                        const text = chatRow.innerText || '';
                        const lines = text.split('\\n').map(l => l.trim()).filter(l => l.length > 1);
                        if (lines.length === 0) continue;
                        results.push({
                            sender: lines[0],
                            preview: lines.length > 1 ? lines[lines.length - 1] : '',
                            unreadCount: parseInt(badge.textContent) || 1,
                            ariaLabel: '',
                            allLines: lines.slice(0, 5),
                        });
                    }
                }

                return results;
            }""")

            self.logger.info(f"Found {len(chat_data)} unread chat(s) from DOM scan")

            if not chat_data:
                self.logger.info("No unread chats found.")
            else:
                # Process extracted chat data
                for i, chat in enumerate(chat_data):
                    try:
                        sender = chat.get("sender", f"Chat_{i}")
                        preview = chat.get("preview", "")
                        all_lines = chat.get("allLines", [])

                        self.logger.debug(
                            f"Chat {i}: sender={sender}, preview={preview[:50]}, "
                            f"unread={chat.get('unreadCount', '?')}"
                        )

                        # Check keywords against sender + preview + all visible lines
                        combined = f"{sender} {preview} {' '.join(all_lines)}".lower()
                        matched_keywords = [
                            kw for kw in self.keywords if kw.lower() in combined
                        ]

                        # Generate a dedup ID from sender + preview hash
                        msg_id = f"{sender}_{hash(preview) & 0xFFFFFFFF:08x}"

                        if msg_id in self.processed_ids:
                            self.logger.debug(f"  Already processed: {msg_id}")
                            continue

                        messages.append({
                            "id": msg_id,
                            "sender": sender,
                            "preview": preview,
                            "matched_keywords": matched_keywords,
                            "timestamp": datetime.now().isoformat(),
                        })

                    except Exception as e:
                        self.logger.debug(f"Error processing chat {i}: {e}")
                        continue

            if own_browser:
                self._browser.close()
                self._pw.stop()

        except Exception as e:
            self.logger.error(f"Error checking WhatsApp: {e}")
            if own_browser:
                try:
                    self._browser.close()
                    self._pw.stop()
                except Exception:
                    pass

        if messages:
            self.logger.info(
                f"Found {len(messages)} new unread message(s) to process"
            )
        else:
            self.logger.debug("No new unread messages.")

        return messages

    # ── create_action_file ───────────────────────────────────────

    def create_action_file(self, message) -> Path | None:
        """Create an action .md file in Needs_Action/ for a WhatsApp message."""
        sender = message.get("sender", "Unknown")
        preview = message.get("preview", "")
        matched_keywords = message.get("matched_keywords", [])
        msg_id = message.get("id", "unknown")
        ts = message.get("timestamp", datetime.now().isoformat())

        # Assess priority
        high_keywords = {'urgent', 'asap', 'payment', 'deadline'}
        if any(kw.lower() in high_keywords for kw in matched_keywords):
            priority = 'critical'
        elif matched_keywords:
            priority = 'high'
        else:
            priority = 'medium'

        keywords_str = ', '.join(matched_keywords)
        timestamp = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")

        def yaml_safe(s: str) -> str:
            return s.replace('"', '\\"').replace('\n', ' ')

        content = f"""---
type: whatsapp_message
source: whatsapp_watcher
sender: "{yaml_safe(sender)}"
preview: "{yaml_safe(preview[:200])}"
priority: {priority}
status: pending
response_status: waiting
keywords_matched: [{keywords_str}]
message_id: "{msg_id}"
created: {timestamp}
---

# WhatsApp Message from {sender}

## Sender
{sender}

## Message Preview
{preview}

## Keywords Matched
{', '.join(matched_keywords)}

## Response Options
> Check ONE box below to take action on this message.

- [ ] Note & Archive (no action needed)
- [ ] Create Follow-up Task
- [ ] Escalate to Pending Approval
- [ ] Mark as Important (move to In_Progress)

## Follow-up Task
> Describe the task if you checked "Create Follow-up Task":

"""

        safe_id = re.sub(r'[^\w\-]', '_', msg_id)[:60]
        filepath = self.needs_action / f"WHATSAPP_{safe_id}.md"

        if self.dry_run:
            self.logger.info(f"[DRY RUN] Would create: {filepath.name}")
            self.logger.info(f"  Sender: {sender}")
            self.logger.info(f"  Priority: {priority}")
            self.logger.info(f"  Keywords: {matched_keywords}")
        else:
            filepath.write_text(content, encoding='utf-8')
            self.logger.info(f"Created action file: {filepath.name}")

        # Mark as processed
        self.processed_ids.add(msg_id)
        self._save_processed_ids()

        # Log detection
        self._log_detection(msg_id, sender, priority, matched_keywords)

        return filepath

    # ── Logging ──────────────────────────────────────────────────

    def _log_detection(self, msg_id, sender, priority, keywords):
        today = datetime.now().strftime("%Y-%m-%d")
        log_file = self.logs_dir / f"whatsapp_watcher_{today}.json"

        record = {
            "timestamp": datetime.now().isoformat(),
            "action_type": "whatsapp_detected",
            "actor": "whatsapp_watcher",
            "message_id": msg_id,
            "sender": sender,
            "priority": priority,
            "keywords_matched": keywords,
            "dry_run": self.dry_run,
        }

        try:
            with open(log_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(record) + '\n')
        except Exception as e:
            self.logger.warning(f"Could not write to log file: {e}")

    # ── Run Override ─────────────────────────────────────────────

    def run(self):
        self.logger.info("=" * 60)
        self.logger.info("WHATSAPP WATCHER - Digital FTE Vault")
        self.logger.info("=" * 60)
        self.logger.info(f"Vault:      {self.vault_path}")
        self.logger.info(f"Session:    {self.session_path}")
        self.logger.info(f"Interval:   {self.check_interval}s")
        self.logger.info(f"Keywords:   {', '.join(self.keywords)}")
        self.logger.info(f"Headless:   {self.headless}")
        self.logger.info(f"Dry run:    {self.dry_run}")
        self.logger.info(f"Processed:  {len(self.processed_ids)} previously seen")
        self.logger.info("=" * 60)
        self.logger.info("Press Ctrl+C to stop.")
        self.logger.info("")

        # Keep browser open between checks to avoid flicker
        pw = None
        browser = None
        page = None

        try:
            pw = sync_playwright().start()
            browser = pw.chromium.launch_persistent_context(
                str(self.session_path),
                headless=False,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--window-position=-2400,-2400",
                    "--window-size=1280,800",
                ],
            )
            page = browser.pages[0] if browser.pages else browser.new_page()
            page.goto(WHATSAPP_URL, wait_until="domcontentloaded", timeout=60000)

            try:
                page.wait_for_selector(
                    '[data-testid="chat-list"], [aria-label="Chat list"], '
                    'div[role="list"], div[aria-label*="chat" i]',
                    timeout=45000,
                )
            except PlaywrightTimeout:
                self.logger.warning(
                    "WhatsApp chat list not found. You may need to scan the QR code. "
                    "Run with --no-headless to see the browser."
                )
                browser.close()
                pw.stop()
                return

            self.logger.info("WhatsApp Web loaded. Browser will stay open between checks.")
            time.sleep(4)

            # Main loop: reuse the same page for each check cycle
            while True:
                try:
                    items = self.check_for_updates(page=page)
                    for item in items:
                        self.create_action_file(item)
                except Exception as e:
                    self.logger.error(f"Error in check cycle: {e}")
                    # Try to recover by reloading the page
                    try:
                        page.goto(WHATSAPP_URL, wait_until="domcontentloaded", timeout=60000)
                        time.sleep(5)
                    except Exception:
                        self.logger.error("Browser recovery failed. Restarting browser...")
                        try:
                            browser.close()
                        except Exception:
                            pass
                        browser = pw.chromium.launch_persistent_context(
                            str(self.session_path),
                            headless=False,
                            args=[
                                "--disable-blink-features=AutomationControlled",
                                "--window-position=-2400,-2400",
                                "--window-size=1280,800",
                            ],
                        )
                        page = browser.pages[0] if browser.pages else browser.new_page()
                        page.goto(WHATSAPP_URL, wait_until="domcontentloaded", timeout=60000)
                        time.sleep(5)

                time.sleep(self.check_interval)

        except KeyboardInterrupt:
            self.logger.info("")
            self.logger.info("Shutting down WhatsApp Watcher...")
        finally:
            self._save_processed_ids()
            if browser:
                try:
                    browser.close()
                except Exception:
                    pass
            if pw:
                try:
                    pw.stop()
                except Exception:
                    pass
            self.logger.info(f"Total processed: {len(self.processed_ids)} messages")
            self.logger.info("Goodbye.")


def main():
    load_dotenv()

    parser = argparse.ArgumentParser(
        description="WhatsApp Watcher for Digital FTE Vault - "
                    "Monitors WhatsApp Web and creates action files.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Examples:
    uv run python watchers/whatsapp_watcher.py --once
    uv run python watchers/whatsapp_watcher.py --vault AI_Employee_Vault --dry-run
    uv run python watchers/whatsapp_watcher.py --session-path ./whatsapp_session
    uv run python watchers/whatsapp_watcher.py --no-headless  # See QR code for first login
        """,
    )

    parser.add_argument(
        "--vault",
        default=os.getenv("WHATSAPP_VAULT_PATH", "AI_Employee_Vault"),
        help="Path to the vault directory (default: AI_Employee_Vault)",
    )
    parser.add_argument(
        "--session-path",
        default=os.getenv("WHATSAPP_SESSION_PATH", "whatsapp_session"),
        help="Path to persistent browser session directory",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=int(os.getenv("WHATSAPP_CHECK_INTERVAL", "30")),
        help="Check interval in seconds (default: 30)",
    )
    parser.add_argument(
        "--keywords",
        default=os.getenv("WHATSAPP_KEYWORDS", None),
        help="Comma-separated keywords to match",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=os.getenv("DRY_RUN", "false").lower() == "true",
        help="Don't create files, just log what would be created",
    )
    parser.add_argument(
        "--no-headless",
        action="store_true",
        help="Run browser in visible mode (needed for QR code scan)",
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

    keywords = None
    if args.keywords:
        keywords = [k.strip() for k in args.keywords.split(',') if k.strip()]

    watcher = WhatsAppWatcher(
        vault_path=args.vault,
        session_path=args.session_path,
        check_interval=args.interval,
        keywords=keywords,
        dry_run=args.dry_run,
        headless=not args.no_headless,
    )

    # If --no-headless, do a login/setup session first
    if args.no_headless:
        logger.info("=" * 60)
        logger.info("WHATSAPP LOGIN MODE")
        logger.info("=" * 60)
        logger.info("Opening browser so you can scan the QR code.")
        logger.info("After scanning, WAIT for chats to fully load,")
        logger.info("then press Enter to save session and continue.")
        logger.info("=" * 60)

        from playwright.sync_api import sync_playwright as sp
        with sp() as p:
            browser = p.chromium.launch_persistent_context(
                str(watcher.session_path),
                headless=False,
                args=["--disable-blink-features=AutomationControlled"],
            )
            page = browser.pages[0] if browser.pages else browser.new_page()
            page.goto(WHATSAPP_URL, wait_until="domcontentloaded", timeout=60000)

            logger.info("Browser open. Scan QR code if needed.")
            logger.info("Once you see your chats, press Enter here...")
            input()

            # Verify login worked
            try:
                page.wait_for_selector(
                    '[data-testid="chat-list"], [aria-label="Chat list"]',
                    timeout=10000,
                )
                logger.info("Chat list detected - session saved successfully!")
            except Exception:
                logger.warning("Chat list not detected, but session may still be saved.")

            browser.close()
            logger.info("Session saved. Starting watcher loop...")

    if args.once:
        items = watcher.check_for_updates()
        for item in items:
            watcher.create_action_file(item)
        logger.info(f"Single check complete. Found {len(items)} new message(s).")
    else:
        watcher.run()


if __name__ == "__main__":
    main()
