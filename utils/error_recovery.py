"""
Error Recovery Utilities for Digital FTE

Provides:
- Exponential backoff retry decorator
- Quarantine handler for failed items
- Error categorization
- Graceful degradation helpers
"""

import functools
import logging
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional, Type, Union

logger = logging.getLogger(__name__)


# === Error Categories ===

class TransientError(Exception):
    """Errors that may succeed on retry (network, rate limit)."""
    pass


class AuthenticationError(Exception):
    """Errors requiring human intervention (expired token, revoked access)."""
    pass


class LogicError(Exception):
    """Errors in AI interpretation requiring review."""
    pass


class DataError(Exception):
    """Corrupted or invalid data errors."""
    pass


# === Retry Decorator ===

def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exponential_base: float = 2.0,
    exceptions: tuple = (TransientError, ConnectionError, TimeoutError)
):
    """
    Decorator that retries a function with exponential backoff.

    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Initial delay in seconds
        max_delay: Maximum delay between retries
        exponential_base: Base for exponential backoff (delay = base_delay * exponential_base^attempt)
        exceptions: Tuple of exception types to catch and retry

    Usage:
        @retry_with_backoff(max_retries=3, base_delay=2.0)
        def api_call():
            ...
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        delay = min(
                            base_delay * (exponential_base ** attempt),
                            max_delay
                        )
                        logger.warning(
                            f"{func.__name__} failed (attempt {attempt + 1}/{max_retries + 1}): {e}. "
                            f"Retrying in {delay:.1f}s..."
                        )
                        time.sleep(delay)
                    else:
                        logger.error(
                            f"{func.__name__} failed after {max_retries + 1} attempts: {e}"
                        )

            raise last_exception

        return wrapper
    return decorator


# === Quarantine Handler ===

class QuarantineHandler:
    """
    Handles quarantining failed items for manual review.

    Items that fail processing multiple times are moved to Quarantine/
    with metadata about the failure.
    """

    def __init__(self, vault_path: str, max_failures: int = 3):
        self.vault_path = Path(vault_path)
        self.quarantine_path = self.vault_path / "Quarantine"
        self.quarantine_path.mkdir(exist_ok=True)
        self.max_failures = max_failures

        # Track failure counts
        self.failure_log = self.vault_path / ".quarantine_failures.json"
        self.failures = self._load_failures()

    def _load_failures(self) -> dict:
        """Load failure counts from file."""
        if self.failure_log.exists():
            try:
                import json
                return json.loads(self.failure_log.read_text())
            except:
                pass
        return {}

    def _save_failures(self):
        """Save failure counts to file."""
        import json
        self.failure_log.write_text(json.dumps(self.failures, indent=2))

    def record_failure(self, filepath: Path, error: Exception) -> bool:
        """
        Record a failure for a file.

        Returns True if the file should be quarantined (max failures reached).
        """
        key = str(filepath)

        if key not in self.failures:
            self.failures[key] = {
                "count": 0,
                "errors": [],
                "first_failure": datetime.now(timezone.utc).isoformat()
            }

        self.failures[key]["count"] += 1
        self.failures[key]["errors"].append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error": str(error),
            "type": type(error).__name__
        })
        self.failures[key]["last_failure"] = datetime.now(timezone.utc).isoformat()

        self._save_failures()

        return self.failures[key]["count"] >= self.max_failures

    def quarantine(self, filepath: Path, reason: str) -> Optional[Path]:
        """
        Move a file to quarantine with metadata.

        Returns the new path in Quarantine/, or None if failed.
        """
        if not filepath.exists():
            logger.warning(f"Cannot quarantine - file not found: {filepath}")
            return None

        try:
            # Create quarantine file with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            quarantine_name = f"{timestamp}_{filepath.name}"
            quarantine_dest = self.quarantine_path / quarantine_name

            # Copy file to quarantine
            shutil.copy2(filepath, quarantine_dest)

            # Create metadata file
            key = str(filepath)
            failure_info = self.failures.get(key, {})

            metadata_content = f"""---
quarantined_at: {datetime.now(timezone.utc).isoformat()}
original_path: {filepath}
reason: {reason}
failure_count: {failure_info.get('count', 0)}
---

# Quarantined Item: {filepath.name}

## Reason
{reason}

## Failure History
"""
            for error in failure_info.get("errors", [])[-5:]:
                metadata_content += f"- {error['timestamp']}: [{error['type']}] {error['error']}\n"

            metadata_content += """

## To Resolve

1. Review the error history above
2. Fix the underlying issue
3. Move this file back to the appropriate folder (Needs_Action, etc.)
4. Delete this metadata file

## Original Content

```
{original_content}
```
""".format(original_content=filepath.read_text(encoding='utf-8')[:2000])

            metadata_path = self.quarantine_path / f"{quarantine_name}.meta.md"
            metadata_path.write_text(metadata_content, encoding='utf-8')

            # Remove from original location
            filepath.unlink()

            # Clean up failure tracking
            if key in self.failures:
                del self.failures[key]
                self._save_failures()

            logger.info(f"Quarantined: {filepath} -> {quarantine_dest}")
            return quarantine_dest

        except Exception as e:
            logger.error(f"Failed to quarantine {filepath}: {e}")
            return None

    def get_quarantine_count(self) -> int:
        """Get number of items in quarantine."""
        return len(list(self.quarantine_path.glob("*.md"))) // 2  # Exclude .meta.md files


# === Graceful Degradation ===

class GracefulDegrader:
    """
    Helper for graceful degradation when services are unavailable.
    """

    def __init__(self, vault_path: str):
        self.vault_path = Path(vault_path)
        self.queue_path = self.vault_path / ".offline_queue"
        self.queue_path.mkdir(exist_ok=True)

    def queue_for_later(self, item_type: str, data: dict) -> Path:
        """
        Queue an action for later when service is unavailable.

        Args:
            item_type: Type of action (email, payment, etc.)
            data: Action data to store

        Returns:
            Path to queued file
        """
        import json

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        queue_file = self.queue_path / f"{item_type}_{timestamp}.json"

        queue_data = {
            "type": item_type,
            "queued_at": datetime.now(timezone.utc).isoformat(),
            "data": data
        }

        queue_file.write_text(json.dumps(queue_data, indent=2))
        logger.info(f"Queued {item_type} action for later: {queue_file.name}")

        return queue_file

    def get_queued_items(self, item_type: str = None) -> list:
        """Get all queued items, optionally filtered by type."""
        import json

        items = []
        for queue_file in self.queue_path.glob("*.json"):
            try:
                data = json.loads(queue_file.read_text())
                if item_type is None or data.get("type") == item_type:
                    data["_file"] = str(queue_file)
                    items.append(data)
            except:
                pass

        return sorted(items, key=lambda x: x.get("queued_at", ""))

    def process_queued(self, queue_file: Path) -> bool:
        """Mark a queued item as processed (delete it)."""
        try:
            queue_file.unlink()
            return True
        except:
            return False


# === Context Managers ===

class ServiceUnavailableHandler:
    """
    Context manager for handling service unavailability.

    Usage:
        with ServiceUnavailableHandler(degrader, "email") as handler:
            # Try to send email
            if handler.should_queue:
                handler.queue({"to": "...", "subject": "..."})
    """

    def __init__(self, degrader: GracefulDegrader, service_type: str):
        self.degrader = degrader
        self.service_type = service_type
        self.should_queue = False
        self._data_to_queue = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type and self._data_to_queue:
            self.degrader.queue_for_later(self.service_type, self._data_to_queue)
            return True  # Suppress the exception
        return False

    def queue(self, data: dict):
        """Mark data to be queued if an exception occurs."""
        self._data_to_queue = data
        self.should_queue = True


# === Convenience functions ===

def categorize_error(error: Exception) -> str:
    """Categorize an error for appropriate handling."""
    error_str = str(error).lower()

    if any(word in error_str for word in ["timeout", "connection", "network", "rate limit"]):
        return "transient"
    elif any(word in error_str for word in ["auth", "token", "credential", "permission", "401", "403"]):
        return "authentication"
    elif any(word in error_str for word in ["parse", "decode", "corrupt", "invalid"]):
        return "data"
    else:
        return "logic"


def should_retry(error: Exception) -> bool:
    """Determine if an error should trigger a retry."""
    return categorize_error(error) == "transient"
