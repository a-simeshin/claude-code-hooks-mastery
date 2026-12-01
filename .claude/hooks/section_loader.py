#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
Prints the text of sections chosen by context_router.py.

Usage:
  echo 'Tags: testing, integration' | context_router.py | section_loader.py
  echo '{"sections": ["refs/java-testing.md#integration"]}' | section_loader.py

Ids are `<path relative to .claude/>#<section>`. A section split into several
places of one file is printed as one.
"""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # importing a sibling hook must not litter the user's repo
sys.path.insert(0, str(Path(__file__).resolve().parent))
from context_router import CLAUDE_DIR, parse  # noqa: E402


def load(ident: str) -> str | None:
    rel, _, name = ident.partition("#")
    path = (CLAUDE_DIR / rel).resolve()
    if not path.is_relative_to(CLAUDE_DIR) or not path.is_file():
        return None
    parts = [body for n, _, body in parse(path) if n == name]
    return "\n\n".join(parts) or None


def main() -> int:
    try:
        ids = json.loads(sys.stdin.read()).get("sections", [])
    except ValueError:
        print("Error: expected JSON with a sections list", file=sys.stderr)
        return 1
    loaded = {i: t for i in ids if (t := load(i))}
    missing = [i for i in ids if i not in loaded]
    print(f"<!-- Loaded {len(loaded)}/{len(ids)} sections, ~{sum(map(len, loaded.values())) // 4} tokens -->")
    if missing:
        print(f"<!-- Not found: {', '.join(missing)} -->")
    for ident, text in loaded.items():
        print(f"\n## Reference: {ident}\n\n{text}\n\n---")
    return 0


if __name__ == "__main__":
    sys.exit(main())
