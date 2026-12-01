#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Self-check for .claude/hooks/context_router.py and section_loader.py.

Run: uv run --script tests/test_context_router.py
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HOOKS = Path(__file__).resolve().parent.parent / ".claude/hooks"


def call(claude: Path, repo: Path, script: str, stdin: str = "", *args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(repo)}
    return subprocess.run([sys.executable, str(claude / "hooks" / script), *args], input=stdin,
                          env=env, text=True, capture_output=True)


def route(claude: Path, repo: Path, tags: str) -> list[str]:
    r = call(claude, repo, "context_router.py", f"1.1 Do it\n  - Tags: {tags}\n")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)["sections"]


def sec(name: str, tags: str, body: str, extra: str = "") -> str:
    return f"<!-- section:{name} tags={tags}{extra} -->\n{body}\n<!-- /section:{name} -->\n"


def main() -> None:
    tmp = Path(tempfile.mkdtemp())
    claude, repo = tmp / "kit/.claude", tmp / "repo"
    shutil.copytree(HOOKS, claude / "hooks", ignore=shutil.ignore_patterns("__pycache__"))
    (claude / "refs/project/acme").mkdir(parents=True)
    (claude / "knowledge").mkdir()
    repo.mkdir()
    (claude / "refs/java-testing.md").write_text(
        sec("structure", "testing", "BASE STRUCTURE") + sec("kafka", "testing,messaging", "BASE KAFKA")
        + sec("structure", "testing", "STRUCTURE PART 2"))
    (claude / "refs/python-testing.md").write_text(sec("structure", "testing", "PY"))
    (claude / "refs/project/acme/project.json").write_text('{"manifest": "pom.xml", "match": "acme"}')
    (claude / "refs/project/acme/kafka.md").write_text(
        sec("kafka", "testing,messaging", "ACME KAFKA", " key=java-testing#kafka"))

    assert route(claude, repo, "testing") == [], "no manifest: java and python refs do not apply"
    (repo / "pom.xml").write_text("<project><groupId>org.other</groupId></project>")
    assert route(claude, repo, "testing") == ["refs/java-testing.md#structure"], "only sections whose tags are all requested"
    assert route(claude, repo, "testing, messaging") == ["refs/java-testing.md#structure", "refs/java-testing.md#kafka"]

    r = call(claude, repo, "context_router.py", "Tags: test\n")
    assert r.returncode == 2 and "messaging, testing" in r.stderr, "unknown tag lists the vocabulary, no substring match"
    assert json.loads(call(claude, repo, "context_router.py", "", "--vocab").stdout)["tags"] == ["messaging", "testing"]

    (repo / "pom.xml").write_text("<project><groupId>com.acme</groupId></project>")
    assert route(claude, repo, "testing, messaging") == ["refs/java-testing.md#structure",
                                                         "refs/project/acme/kafka.md#kafka"], "project layer overrides base"
    (claude / "knowledge/kafka.md").write_text(sec("kafka", "testing,messaging", "REPO KAFKA", " key=java-testing#kafka"))
    ids = route(claude, repo, "messaging,testing")
    assert ids[-1] == "knowledge/kafka.md#kafka", "repo layer overrides project layer"

    text = call(claude, repo, "section_loader.py", json.dumps({"sections": ids})).stdout
    assert "BASE STRUCTURE" in text and "STRUCTURE PART 2" in text, "split section loads whole"
    assert "REPO KAFKA" in text and "ACME KAFKA" not in text and "BASE KAFKA" not in text
    text = call(claude, repo, "section_loader.py", json.dumps({"sections": ["../../repo/pom.xml#x"]})).stdout
    assert "Loaded 0/1" in text, "ids cannot leave .claude/"
    print("context_router: ok")


if __name__ == "__main__":
    main()
