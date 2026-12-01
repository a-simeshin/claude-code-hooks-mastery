#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
"""Stop hook: appends the event to logs/stop.json; --chat copies the transcript to logs/chat.json."""

import json
import sys
from pathlib import Path


def append_log(name: str, event: dict) -> None:
    path = Path.cwd() / "logs" / name
    path.parent.mkdir(exist_ok=True)
    try:
        data = json.loads(path.read_text()) if path.exists() else []
    except ValueError:
        data = []
    path.write_text(json.dumps(data + [event], indent=2))


def copy_chat(event: dict) -> None:
    src = Path(event.get("transcript_path") or "")
    if src.is_file():
        lines = []
        for line in src.read_text().splitlines():
            try:
                lines.append(json.loads(line))
            except ValueError:
                pass
        (Path.cwd() / "logs").mkdir(exist_ok=True)
        (Path.cwd() / "logs" / "chat.json").write_text(json.dumps(lines, indent=2))


if __name__ == "__main__":
    try:
        event = json.load(sys.stdin)
        append_log("stop.json", event)
        if "--chat" in sys.argv:
            copy_chat(event)
    except Exception:
        pass  # logging must never block the session
    sys.exit(0)
