#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Self-check for .claude/hooks/change_scope.py.

Run: uv run --script tests/test_change_scope.py
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HOOKS = Path(__file__).resolve().parent.parent / ".claude/hooks"
SCOPE = HOOKS / "change_scope.py"


def run(proj: Path, *args: str, stdin: dict | None = None) -> str:
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(proj)}
    r = subprocess.run([sys.executable, str(SCOPE), *args], cwd=proj, env=env, text=True, capture_output=True,
                       input=json.dumps(stdin) if stdin is not None else None)
    assert r.returncode == 0, r.stderr
    return r.stdout


def after_builder(proj: Path) -> str:
    out = run(proj, stdin={"tool_name": "Agent", "tool_input": {"subagent_type": "builder",
                                                               "prompt": "Task 1.1 of openspec/changes/c/"}})
    return json.loads(out)["hookSpecificOutput"]["additionalContext"]


def tasks(proj: Path, *files: str) -> None:
    (proj / "openspec/changes/c/tasks.md").write_text(
        "".join(f"- [ ] 1.{i} t\n  - Files: {f}\n  - Tests: s -> T#m\n" for i, f in enumerate(files, 1)))


def main() -> None:
    proj = Path(tempfile.mkdtemp())
    subprocess.run(["git", "init", "-q"], cwd=proj, check=True)
    (proj / "openspec/changes/c").mkdir(parents=True)
    (proj / "svc-a").mkdir()
    (proj / "svc-a/pom.xml").write_text("<project/>")
    (proj / "svc-b").mkdir()
    (proj / "svc-b/pom.xml").write_text("<project/>")
    (proj / "pom.xml").write_text("<project/>")  # reactor root above svc-a and svc-b
    subprocess.run(["git", "add", "-A"], cwd=proj, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"], cwd=proj, check=True)

    tasks(proj)
    assert run(proj, "size", "c").startswith("Research")
    tasks(proj, "svc-a/A.py")
    assert run(proj, "size", "c").startswith("XS")
    tasks(proj, "svc-a/A.py, svc-a/B.py", "svc-a/C.py")
    assert run(proj, "size", "c").startswith("S")
    tasks(proj, "svc-a/A.py, svc-a/B.py, svc-a/C.py, svc-a/D.py")
    assert run(proj, "size", "c").startswith("M"), "more than 3 files"
    tasks(proj, "svc-a/src/main/resources/application.yml")
    assert run(proj, "size", "c").startswith("M"), "contract path"
    tasks(proj, "svc-a/api/openapi.yaml, svc-b/Client.py")
    assert run(proj, "size", "c").startswith("L"), "contract across modules"
    tasks(proj, "svc-a/src/main/resources/db/migration/V2__x.sql")
    assert run(proj, "size", "c").startswith("L"), "migration"

    tasks(proj, "svc-a/A.py")
    assert "produced nothing" in after_builder(proj), "empty diff is reported"
    (proj / "svc-a/A.py").write_text("x = 1\n")
    ctx = after_builder(proj)
    assert "build: OK" in ctx and "outside Files" not in ctx and "escalate: no" in ctx, ctx
    for f in ("svc-a/X.py", "svc-a/Y.py", "svc-a/Z.py"):
        (proj / f).write_text("")
    ctx = after_builder(proj)
    assert "outside Files: svc-a/X.py, svc-a/Y.py, svc-a/Z.py" in ctx and "3 files outside Files" in ctx, ctx
    assert "class rose to M" in ctx, ctx
    for f in ("svc-a/X.py", "svc-a/Y.py", "svc-a/Z.py"):
        (proj / f).unlink()
    (proj / "svc-a/db/migration").mkdir(parents=True)
    (proj / "svc-a/db/migration/V2__x.sql").write_text("")
    assert "class rose to L" in after_builder(proj), "touching a migration escalates"
    (proj / "svc-a/db/migration/V2__x.sql").unlink()

    tasks(proj, "svc-a/A.py", "svc-a/B.py")
    ctx = after_builder(proj)  # prompt names Task 1.1: only its files must change
    assert "unchanged files" not in ctx and "escalate: no" in ctx, ctx
    ctx = run(proj, "report", "c")  # no task: one builder did the whole change
    assert "unchanged files of task (all): svc-a/B.py" in ctx and "left 1 of its files unchanged" in ctx, ctx
    assert "unchanged files of task 1.2: svc-a/B.py" in run(proj, "report", "c", "1.2"), "task files checked both ways"

    bin_dir = Path(tempfile.mkdtemp()) / "fake-bin"
    bin_dir.mkdir()
    (bin_dir / "mvn").write_text(f"#!/bin/sh\npwd > {bin_dir}/cwd; echo \"$@\" > {bin_dir}/args\n"
                                 "echo 'A.java:[1] cannot find symbol'; exit 1\n")
    (bin_dir / "mvn").chmod(0o755)
    os.environ["PATH"] = f"{bin_dir}{os.pathsep}{os.environ['PATH']}"
    tasks(proj, "svc-a/A.py, svc-a/A.java")
    (proj / "svc-a/A.java").write_text("class A {}")
    ctx = after_builder(proj)
    assert "build: FAILED (1 in a row)" in ctx and "cannot find symbol" in ctx and "escalate: no" in ctx, ctx
    assert Path((bin_dir / "cwd").read_text().strip()).resolve() == proj.resolve(), "build runs at the reactor root"
    assert "test-compile" in (bin_dir / "args").read_text(), "test code is compiled too"
    assert "build failed twice" in after_builder(proj), "second failure escalates"

    sys.path.insert(0, str(HOOKS))
    os.environ["CLAUDE_PROJECT_DIR"] = str(proj)
    import change_scope
    assert change_scope.failures("c", False) == 0 and change_scope.failures("c", True) == 1
    assert change_scope.failures("c", False) == 0, "a green build resets the counter"
    assert run(proj, stdin={"tool_name": "Agent", "tool_input": {"subagent_type": "Explore", "prompt": "x"}}) == ""
    bg = json.loads(run(proj, stdin={"tool_name": "Agent", "tool_input": {
        "subagent_type": "builder", "run_in_background": True, "prompt": "openspec/changes/c/"}}))
    assert "nothing is checked yet" in bg["hookSpecificOutput"]["additionalContext"], "background launch must not report"
    moved = json.loads(run(proj, stdin={"tool_name": "Agent", "tool_input": {
        "subagent_type": "builder", "prompt": "openspec/changes/c/"}, "tool_response": {"status": "async_launched"}}))
    assert "nothing is checked yet" in moved["hookSpecificOutput"]["additionalContext"], "backgrounded mid-run"
    assert run(proj, "report", "c").startswith("[change_scope] c: changed"), "report on demand"
    print("change_scope: ok")


if __name__ == "__main__":
    main()
