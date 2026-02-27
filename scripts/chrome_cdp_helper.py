#!/usr/bin/env python3
"""
Chrome CDP (DevTools Protocol) Helper

Checks if Chrome is running with CDP enabled on a given port.
If not, starts Chrome with --remote-debugging-port.

Used by:
    - linkedin_approval_monitor.py
    - twitter_approval_monitor.py
    - meta_approval_monitor.py
"""

import socket
import subprocess
import sys
import time
import platform
import os


def ensure_chrome_cdp(port: int = 9222) -> bool:
    """
    Ensure Chrome CDP is running on the specified port.
    If not running, attempt to start it.

    Args:
        port: CDP port number (default: 9222)

    Returns:
        True if CDP is available, False otherwise
    """
    # Check if already running
    if _is_port_open(port):
        print(f"[OK] Chrome CDP detected on port {port}")
        return True

    print(f"[INFO] Chrome CDP not detected on port {port}, starting...")

    system = platform.system()

    if system == "Windows":
        return _start_chrome_windows(port)
    elif system == "Darwin":
        return _start_chrome_macos(port)
    else:
        return _start_chrome_linux(port)


def _is_port_open(port: int, host: str = "127.0.0.1") -> bool:
    """Check if a port is open."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(2)
    result = sock.connect_ex((host, port))
    sock.close()
    return result == 0


def _start_chrome_windows(port: int) -> bool:
    """Start Chrome with CDP on Windows."""
    chrome_paths = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ]

    chrome_path = None
    for path in chrome_paths:
        if os.path.exists(path):
            chrome_path = path
            break

    if not chrome_path:
        print("[ERROR] Chrome not found. Please install Google Chrome.")
        return False

    profile_dir = os.path.expandvars(r"%USERPROFILE%\ChromeAutomationProfile")

    command = [
        chrome_path,
        f"--remote-debugging-port={port}",
        f"--user-data-dir={profile_dir}",
        "--start-maximized",
        "about:blank",
    ]

    try:
        subprocess.Popen(command, creationflags=subprocess.CREATE_NO_WINDOW)
        print(f"[INFO] Starting Chrome CDP on port {port}...")
        time.sleep(3)

        if _is_port_open(port):
            print(f"[OK] Chrome CDP ready on port {port}")
            return True
        else:
            print("[ERROR] Chrome started but CDP not responding")
            return False
    except Exception as e:
        print(f"[ERROR] Failed to start Chrome: {e}")
        return False


def _start_chrome_macos(port: int) -> bool:
    """Start Chrome with CDP on macOS."""
    chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    if not os.path.exists(chrome_path):
        print("[ERROR] Chrome not found at expected path.")
        return False

    command = [
        chrome_path,
        f"--remote-debugging-port={port}",
        "--user-data-dir=~/ChromeAutomationProfile",
        "about:blank",
    ]

    try:
        subprocess.Popen(command)
        time.sleep(5)
        return _is_port_open(port)
    except Exception as e:
        print(f"[ERROR] Failed to start Chrome: {e}")
        return False


def _start_chrome_linux(port: int) -> bool:
    """Start Chrome with CDP on Linux."""
    command = [
        "google-chrome",
        f"--remote-debugging-port={port}",
        "--user-data-dir=~/ChromeAutomationProfile",
        "about:blank",
    ]

    try:
        subprocess.Popen(command)
        time.sleep(5)
        return _is_port_open(port)
    except Exception as e:
        print(f"[ERROR] Failed to start Chrome: {e}")
        return False


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9222
    if ensure_chrome_cdp(port):
        print(f"Chrome CDP is running on port {port}")
    else:
        print(f"Failed to start Chrome CDP on port {port}")
        sys.exit(1)
