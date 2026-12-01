#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Self-check for .claude/hooks/change_gate.py against a real `openspec` CLI.

Run: uv run --script tests/test_change_gate.py
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

GATE = Path(__file__).resolve().parent.parent / ".claude/hooks/change_gate.py"


def run(proj: Path, *args: str, stdin: dict | None = None) -> subprocess.CompletedProcess:
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(proj)}
    return subprocess.run([sys.executable, str(GATE), *args], cwd=proj, env=env, text=True,
                          capture_output=True, input=json.dumps(stdin) if stdin is not None else None)


def decision(proj: Path, tool: str, tool_input: dict) -> str:
    out = run(proj, stdin={"tool_name": tool, "tool_input": tool_input}).stdout.strip()
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "allow"


def main() -> None:
    if not shutil.which("openspec"):
        sys.exit("openspec CLI not found: npm i -g @fission-ai/openspec")
    proj = Path(tempfile.mkdtemp())
    subprocess.run(["git", "init", "-q"], cwd=proj, check=True)
    subprocess.run(["git", "config", "user.name", "Reviewer"], cwd=proj, check=True)
    subprocess.run(["openspec", "init", "--tools", "none"], cwd=proj, check=True, capture_output=True)
    subprocess.run(["openspec", "new", "change", "add-x"], cwd=proj, check=True, capture_output=True)
    c = proj / "openspec/changes/add-x"
    (c / "proposal.md").write_text("## Why\nUsers need X because Y happens often enough to matter.\n\n"
                                   "## What Changes\n- Add X\n\n## Impact\n- api\n")
    (c / "specs/api").mkdir(parents=True)
    (c / "specs/api/spec.md").write_text("## ADDED Requirements\n\n### Requirement: X endpoint\n"
                                         "The system SHALL return X.\n\n#### Scenario: happy\n"
                                         "- **WHEN** GET /x\n- **THEN** 200 with X\n")
    (c / "tasks.md").write_text("## 1. Impl\n- [ ] 1.1 Add endpoint\n")
    assert run(proj, "lint").returncode == 2, "task without Files/Tests must fail lint"
    assert run(proj, "approve", "add-x").returncode == 1, "unlinted change must not be approvable"
    TASKS = ("## 1. Impl\n- [ ] 1.1 Add endpoint\n  - Files: src/X.java, src/XTest.java\n"
             "  - Tests: happy -> XTest#returnsX\n")
    (c / "tasks.md").write_text(TASKS)
    assert run(proj, "lint").returncode == 0, run(proj, "lint").stderr
    (c / "tasks.md").write_text(TASKS.replace("src/XTest.java", "src/XTest.java, src/Y.java"))
    r = run(proj, "lint")
    assert r.returncode == 2 and "delta.html" in r.stderr, "class S without the diagrams must fail lint"
    (c / "delta.html").write_text("<html></html>")
    assert run(proj, "lint").returncode == 0, run(proj, "lint").stderr
    (c / "delta.html").unlink()
    (c / "tasks.md").write_text(TASKS)
    builder = {"subagent_type": "builder", "prompt": "Do task 1.1 of openspec/changes/add-x/"}

    assert decision(proj, "Agent", builder) == "deny", "builder must be blocked before approval"
    assert decision(proj, "Agent", {"subagent_type": "builder", "prompt": "no change here"}) == "deny"
    assert decision(proj, "Agent", {"subagent_type": "Explore", "prompt": "look around"}) == "allow"
    assert run(proj, "check", "add-x").returncode == 1

    r = run(proj, "approve", "add-x")
    assert r.returncode == 0 and "APPROVED" in r.stdout, r.stdout
    assert "by: Reviewer" in (c / ".openspec.yaml").read_text()
    assert decision(proj, "Agent", builder) == "allow", "approved change must let the builder run"

    (c / "tasks.md").write_text(TASKS.replace("- [ ]", "- [x]"))
    assert decision(proj, "Agent", builder) == "allow", "ticking a task must not invalidate approval"

    (c / "proposal.md").write_text((c / "proposal.md").read_text() + "- Also add Z\n")
    assert decision(proj, "Agent", builder) == "deny", "edit after approval must make it stale"
    assert run(proj, "approve", "add-x").returncode == 0
    assert (c / ".openspec.yaml").read_text().count("x-approved:") == 1, "re-approval replaces the block"
    assert decision(proj, "Agent", builder) == "allow"

    assert decision(proj, "Write", {"file_path": str(c / ".openspec.yaml"), "content": "x"}) == "deny"
    assert decision(proj, "Edit", {"file_path": str(c / ".openspec.yaml")}) == "deny"
    assert decision(proj, "Bash", {"command": "echo 'x-approved:' >> f"}) == "deny"
    assert decision(proj, "Write", {"file_path": str(c / "design.md"), "content": "x"}) == "allow"

    (c / "specs/api/spec.md").write_text("## ADDED Requirements\n\n### Requirement: broken\nno shall here\n")
    assert run(proj, "approve", "add-x").returncode == 1, "invalid change must not be approvable"
    (c / "specs/api/spec.md").write_text("## ADDED Requirements\n\n### Requirement: X endpoint\n"
                                         "The system SHALL return X.\n\n#### Scenario: happy\n- **WHEN** a\n- **THEN** b\n\n"
                                         "#### Scenario: empty\n- **WHEN** c\n- **THEN** d\n")
    r = run(proj, "approve", "add-x")
    assert r.returncode == 1 and 'scenario "empty"' in r.stdout, "untested scenario must block approval"
    main_edit = lambda d: run(proj, "main-edit", stdin=d).stdout
    assert "deny" in main_edit({"tool_name": "Edit", "tool_input": {"file_path": "x"}}), "orchestrator cannot edit"
    assert main_edit({"tool_name": "Edit", "agent_id": "a1", "tool_input": {"file_path": "x"}}) == "", "builder can"
    assert main_edit({"tool_name": "Bash", "tool_input": {"command": "ls"}}) == ""
    print("change_gate: ok")


if __name__ == "__main__":
    main()
