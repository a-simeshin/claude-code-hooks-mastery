#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
"""SubagentStop hook: --chat copies the main transcript to logs/chat.json."""

import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from stop import copy_chat  # noqa: E402

if __name__ == "__main__":
    try:
        event = json.load(sys.stdin)
        if "--chat" in sys.argv:
            copy_chat(event)
    except Exception:
        pass
    sys.exit(0)
