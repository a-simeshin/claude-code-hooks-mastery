#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///

"""
Approval gate for OpenSpec changes.

The analyst (/plan_w_team) writes openspec/changes/<name>/. Only a human can
approve it, via /approve <name>, which runs `change_gate.py approve <name>`
before the model sees the command. Approval is stored in the change's
.openspec.yaml as an `x-approved` block bound to a hash of the change content:
editing the change after approval makes the approval stale.

Modes:
  change_gate.py approve <name>   validate --strict, then write x-approved
  change_gate.py check <name>     exit 0 if approved and still current
  change_gate.py lint [<name>]    Stop hook of the analyst: every unapproved
                                  change passes validate --strict, every task
                                  has Files and Tests, every scenario is tested
  change_gate.py main-edit        PreToolUse hook of /smart_build: denies file edits
                                  by the orchestrator itself (no agent_id), lets
                                  its subagents edit
  change_gate.py                  PreToolUse hook (JSON on stdin)

As a PreToolUse hook it denies:
  - Write/Edit/MultiEdit on any .openspec.yaml (agents cannot self-approve);
  - Bash commands that mention x-approved;
  - spawning a `builder` subagent unless its prompt names an approved change.

ponytail: Bash can still rewrite .openspec.yaml through an indirect command
(python -c, base64). The real boundary is a sandbox; this gate stops honest
mistakes and self-approval by instruction, not a hostile agent.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

CHANGES = Path("openspec/changes")
EDIT_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
CHANGE_REF = re.compile(r"openspec/changes/([a-z0-9][a-z0-9-]*)")


def root() -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())


def content_hash(change: Path) -> str:
    """Hash of everything the human reviewed. Task checkboxes are normalised so
    builders can tick tasks.md without invalidating the approval."""
    h = hashlib.sha256()
    for f in sorted(p for p in change.rglob("*") if p.is_file() and p.name != ".openspec.yaml"):
        text = f.read_text(errors="replace")
        if f.name == "tasks.md":
            text = re.sub(r"- \[[xX]\]", "- [ ]", text)
        h.update(str(f.relative_to(change)).encode() + b"\0" + text.encode() + b"\0")
    return h.hexdigest()


def strip_approval(meta: str) -> str:
    return re.sub(r"(?ms)^x-approved:\n(?:[ \t]+.*\n?)*", "", meta)


def approval(change: Path) -> str | None:
    meta = (change / ".openspec.yaml").read_text() if (change / ".openspec.yaml").exists() else ""
    m = re.search(r"(?m)^x-approved:\n(?:[ \t]+.*\n)*?[ \t]+hash:[ \t]*([0-9a-f]{64})", meta)
    return m.group(1) if m else None


def validate(name: str) -> tuple[bool, str]:
    r = subprocess.run(["openspec", "validate", name, "--strict", "--no-interactive"],
                       cwd=root(), capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def check(name: str) -> str | None:
    """None if approved and current, otherwise the reason."""
    change = root() / CHANGES / name
    if not change.is_dir():
        return f"change '{name}' not found in {CHANGES}/"
    approved = approval(change)
    if not approved:
        return f"change '{name}' is not approved: the human runs /approve {name}"
    if approved != content_hash(change):
        return f"change '{name}' was edited after approval: the human re-runs /approve {name}"
    ok, out = validate(name)
    return None if ok else f"change '{name}' fails openspec validate --strict:\n{out}"


TASK = re.compile(r"^- \[[ xX]\] (\d+(?:\.\d+)*)\b", re.M)
SCENARIO = re.compile(r"^#### Scenario:\s*(.+?)\s*$", re.M)


def lint(name: str) -> list[str]:
    """Problems that block approval. Empty list means the change is ready for review."""
    change = root() / CHANGES / name
    ok, out = validate(name)
    problems = [] if ok else [f"openspec validate --strict failed:\n{out}"]
    tasks = (change / "tasks.md").read_text() if (change / "tasks.md").exists() else ""
    blocks = re.split(r"(?m)^(?=- \[[ xX]\] )", tasks)
    for block in blocks:
        m = TASK.match(block)
        if not m:
            continue
        for field in ("Files", "Tests"):
            if not re.search(rf"(?m)^\s+- {field}:\s*\S", block):
                problems.append(f"tasks.md: task {m.group(1)} has no `- {field}:` sub-bullet")
    tested = " ".join(re.findall(r"(?m)^\s+- Tests:(.*)$", tasks))
    for spec in sorted(change.glob("specs/**/*.md")):
        for scenario in SCENARIO.findall(spec.read_text()):
            if scenario not in tested:
                problems.append(f'{spec.relative_to(change)}: scenario "{scenario}" is not named in any task\'s Tests')
    from change_scope import classify, files_in  # here: change_scope imports this module
    size, _ = classify(files_in(tasks))
    if size not in ("Research", "XS") and not (change / "delta.html").exists():
        problems.append(f"class {size}: delta.html with the before/after diagrams (diagram-design skill) is missing")
    return problems


def approve(name: str) -> int:
    change = root() / CHANGES / name
    if not change.is_dir():
        print(f"NOT APPROVED: change '{name}' not found in {CHANGES}/")
        return 1
    problems = lint(name)
    if problems:
        print("NOT APPROVED:\n- " + "\n- ".join(problems))
        return 1
    who = subprocess.run(["git", "config", "user.name"], cwd=root(), capture_output=True, text=True).stdout.strip()
    meta_path = change / ".openspec.yaml"
    meta = strip_approval(meta_path.read_text() if meta_path.exists() else "").rstrip("\n")
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    meta += f"\nx-approved:\n  by: {who or 'unknown'}\n  at: {stamp}\n  hash: {content_hash(change)}\n"
    meta_path.write_text(meta.lstrip("\n"))
    print(f"APPROVED: {name} by {who or 'unknown'} at {stamp}")
    return 0


def deny(reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
    sys.exit(0)


def hook() -> int:
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    tool, args = data.get("tool_name", ""), data.get("tool_input") or {}
    if tool in EDIT_TOOLS and Path(args.get("file_path") or args.get("notebook_path") or "").name == ".openspec.yaml":
        deny("Agents do not edit .openspec.yaml: approval is set only by the human via /approve <change>.")
    if tool == "Bash" and "x-approved" in (args.get("command") or ""):
        deny("Agents do not touch x-approved: approval is set only by the human via /approve <change>.")
    if tool in ("Agent", "Task") and args.get("subagent_type") == "builder":
        names = set(CHANGE_REF.findall(args.get("prompt") or ""))
        if not names:
            deny("A builder runs only on an approved change: put openspec/changes/<name>/ in its prompt.")
        for name in names:
            reason = check(name)
            if reason:
                deny(f"Builder blocked: {reason}")
    return 0


def main_edit() -> int:
    """disallowed-tools on a command also strips the tools from its subagents, so the
    orchestrator's no-edit rule is a hook: PreToolUse carries agent_id only inside a subagent."""
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    if data.get("tool_name") in EDIT_TOOLS and not data.get("agent_id"):
        deny("The orchestrator does not edit files: a builder does. Spawn one for the task.")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["main-edit"]:
        sys.exit(main_edit())
    if len(sys.argv) == 3 and sys.argv[1] == "approve":
        sys.exit(approve(sys.argv[2]))
    if len(sys.argv) in (2, 3) and sys.argv[1] == "lint":
        names = sys.argv[2:] or [d.name for d in sorted((root() / CHANGES).glob("*"))
                                 if d.is_dir() and d.name != "archive" and not approval(d)]
        report = [f"{n}: {p}" for n in names for p in lint(n)]
        if report:
            print("Change is not ready for /approve:\n- " + "\n- ".join(report), file=sys.stderr)
            sys.exit(2)
        sys.exit(0)
    if len(sys.argv) == 3 and sys.argv[1] == "check":
        reason = check(sys.argv[2])
        print(reason or f"OK: {sys.argv[2]} is approved")
        sys.exit(1 if reason else 0)
    sys.exit(hook())
