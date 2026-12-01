#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
Tag-based knowledge router.

Knowledge is markdown split into tagged sections:

    <!-- section:integration tags=testing,integration -->
    ...
    <!-- /section:integration -->

Layers, lowest first (a higher layer replaces a lower section with the same key):
    base     .claude/refs/*.md
    project  .claude/refs/project/<id>/*.md   when <id>/project.json matches the repo
    repo     .claude/knowledge/*.md

A section's key is `<file stem>#<section>`; `key=other#name` in the marker
overrides it. Files named java-*, python-*, react-*, rust-* apply only when the
repo has that stack's manifest (pom.xml, pyproject.toml, package.json with react,
Cargo.toml). project.json: {"manifest": "Cargo.toml", "match": "frap"} applies
the folder when the manifest exists and contains the match string.

A section is selected when ALL its tags are among the task's tags, so the
orchestrator picks tags from --vocab and gets exactly the sections they cover.

Usage:
  context_router.py --vocab                    tags and layers available here
  echo 'Tags: testing, integration' | context_router.py
  echo '{"tags": ["testing"]}' | context_router.py
Output: {"sections": ["refs/java-testing.md#integration", ...], "tags": [...]}
Ids are paths relative to .claude/; section_loader.py turns them into text.
"""
import json
import os
import re
import sys
from pathlib import Path

CLAUDE_DIR = Path(__file__).resolve().parent.parent
MARKER = re.compile(r"<!-- section:(\w+)((?:\s+\w+=\S+)*)\s*-->\s*(.*?)\s*<!-- /section:\1 -->", re.S)
STACKS = {  # file stem prefix -> manifests (any) and optional required content
    "java-": (("pom.xml", "build.gradle", "build.gradle.kts"), None),
    "python-": (("pyproject.toml", "setup.py", "requirements.txt"), None),
    "react-": (("package.json",), '"react"'),
    "rust-": (("Cargo.toml",), None),
}


def repo_root() -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())


def has_manifest(names: tuple[str, ...], needle: str | None = None) -> bool:
    root = repo_root()
    return any((root / n).is_file() and (needle is None or needle in (root / n).read_text(errors="replace"))
               for n in names)


def applies(path: Path) -> bool:
    for prefix, (manifests, needle) in STACKS.items():
        if path.stem.startswith(prefix):
            return has_manifest(manifests, needle)
    return True


def layers(everything: bool = False) -> list[tuple[str, list[Path]]]:
    out = [("base", sorted((CLAUDE_DIR / "refs").glob("*.md")))]
    for pj in sorted((CLAUDE_DIR / "refs/project").glob("*/project.json")):
        cfg = json.loads(pj.read_text())
        if everything or has_manifest((cfg["manifest"],), cfg.get("match")):
            out.append((f"project:{pj.parent.name}", sorted(pj.parent.glob("*.md"))))
    out.append(("repo", sorted((CLAUDE_DIR / "knowledge").glob("*.md"))))
    return out


def parse(path: Path) -> list[tuple[str, dict[str, str], str]]:
    """(section name, marker attributes, body) for every section in the file."""
    return [(m[1], dict(a.split("=", 1) for a in m[2].split()), m[3]) for m in MARKER.finditer(path.read_text())]


def knowledge(everything: bool = False) -> dict[str, dict]:
    """key -> {"id", "tags", "layer"}; later layers override earlier ones.
    everything=True ignores applicability (to tell a typo from a tag of another stack)."""
    found: dict[str, dict] = {}
    for layer, files in layers(everything):
        for path in files:
            if not everything and not applies(path):
                continue
            for name, attrs, _ in parse(path):
                key = attrs.get("key", f"{path.stem}#{name}")
                tags = {t for t in attrs.get("tags", "").split(",") if t}
                ident = f"{path.relative_to(CLAUDE_DIR)}#{name}"
                prev = found.get(key)
                if prev and prev["layer"] == layer:  # same section split in two places
                    prev["tags"] |= tags
                    continue
                found[key] = {"id": ident, "tags": tags, "layer": layer}
    return found


def requested_tags(raw: str) -> list[str]:
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return [str(t).strip().lower() for t in data.get("tags", [])]
    except ValueError:
        pass
    m = re.search(r"(?im)^\W*tags:\s*(.+)$", raw)
    return [t.strip().lower() for t in m.group(1).split(",") if t.strip()] if m else []


def main() -> int:
    kb = knowledge()
    vocab = sorted({t for s in kb.values() for t in s["tags"]})
    if sys.argv[1:] == ["--vocab"]:
        print(json.dumps({"tags": vocab, "layers": [n for n, files in layers() if files]}))
        return 0
    tags = requested_tags(sys.stdin.read())
    unknown = sorted(set(tags) - {t for s in knowledge(everything=True).values() for t in s["tags"]})
    if unknown:
        print(f"Unknown tags {unknown}. Available here: {', '.join(vocab) or 'none'}", file=sys.stderr)
        return 2
    picked = [s["id"] for s in kb.values() if s["tags"] and s["tags"] <= set(tags)]
    print(json.dumps({"sections": picked, "tags": tags}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
