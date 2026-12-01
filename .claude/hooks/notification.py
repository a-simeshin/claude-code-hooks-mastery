#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
"""Notification hook: appends the event to logs/notification.json."""

import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from stop import append_log  # noqa: E402

if __name__ == "__main__":
    try:
        append_log("notification.json", json.load(sys.stdin))
    except Exception:
        pass
    sys.exit(0)
