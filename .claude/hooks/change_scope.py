#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
Size class and scope of an OpenSpec change, from facts rather than the model's feeling.

Modes:
  change_scope.py size <name>   class of the change from the Files of its tasks.md
  change_scope.py report <name> [task]  the after-builder report on demand
  change_scope.py               PostToolUse hook on Agent/Task: after a `builder`
                                returns, build once, compare the working tree with
                                the change's Files and report escalation signals
                                to the orchestrator (additionalContext).

Classes (first match wins):
  Research  no tasks, nothing to change
  L         a migration, or a contract path in more than one module
  M         a contract path, more than 3 files, or more than one module
  XS        1-2 files
  S         otherwise (3 files, one module)
A module is the nearest directory holding a build manifest.

Escalation signals after a builder (the orchestrator acts on them):
  - the diff is empty;
  - a file of the builder's task (`Task <id>` in its prompt; no id: of the whole change) is unchanged;
  - the diff touches files outside the change's Files (more than 2: escalate);
  - the diff's own class is higher than the planned one (contract or migration touched);
  - the build failed twice for this change.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # importing a sibling hook must not litter the user's repo
sys.path.insert(0, str(Path(__file__).resolve().parent))
from change_gate import CHANGE_REF, CHANGES, root  # noqa: E402

ORDER = ["Research", "XS", "S", "M", "L"]
MANIFESTS = ("pom.xml", "build.gradle", "build.gradle.kts", "package.json", "pyproject.toml", "Cargo.toml", "go.mod")
MIGRATION = re.compile(r"(^|/)(db/migration|migrations?|changelog)/|\.changelog\.(xml|ya?ml|sql)$", re.I)
CONTRACT = re.compile(r"openapi|swagger|\.proto$|\.avsc$|\.graphql$|(^|/)application(-[\w-]+)?\.(properties|ya?ml)$",
                      re.I)
BUILDS = {  # file name or extension -> validator that builds the project around that file
    "pom.xml": "maven_compile_validator.py",
    ".java": "maven_compile_validator.py",
    ".ts": "tsc_validator.py",
    ".tsx": "tsc_validator.py",
}


def files_in(text: str) -> list[str]:
    return sorted({f.strip().strip("`") for line in re.findall(r"(?m)^\s+- Files:(.*)$", text)
                   for f in line.split(",") if f.strip()})


def tasks_text(name: str) -> str:
    tasks = root() / CHANGES / name / "tasks.md"
    return tasks.read_text() if tasks.exists() else ""


def planned_files(name: str, task: str | None = None) -> list[str]:
    """Files of the whole change, or of one task (`1.2`)."""
    text = tasks_text(name)
    if task:
        text = "".join(b for b in re.split(r"(?m)^(?=\s*- \[[ xX]\] )", text)
                       if re.match(rf"\s*- \[[ xX]\] {re.escape(task)}\b", b))
    return files_in(text)


def module(path: str) -> str:
    d = (root() / path).parent
    while d != root() and root() in d.parents:
        if any((d / m).exists() for m in MANIFESTS):
            return str(d.relative_to(root()))
        d = d.parent
    return "."


def classify(files: list[str]) -> tuple[str, list[str]]:
    if not files:
        return "Research", ["no files"]
    modules = {module(f) for f in files}
    contract = [f for f in files if CONTRACT.search(f)]
    migration = [f for f in files if MIGRATION.search(f)]
    why = [f"{len(files)} files", f"modules: {', '.join(sorted(modules))}"]
    why += [f"contract: {', '.join(contract)}"] if contract else []
    why += [f"migration: {', '.join(migration)}"] if migration else []
    if migration or (contract and len(modules) > 1):
        return "L", why
    if contract or len(files) > 3 or len(modules) > 1:
        return "M", why
    return ("XS" if len(files) <= 2 else "S"), why


def changed_files(name: str) -> list[str]:
    out = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=root(),
                         capture_output=True, text=True).stdout
    paths = [line[3:].split(" -> ")[-1].strip('"') for line in out.splitlines() if len(line) > 3]
    return sorted(p for p in paths if not p.startswith(f"{CHANGES}/"))


def build(files: list[str]) -> str | None:
    """Failure text of the first broken build, None if every touched stack builds."""
    done = set()
    for f in files:
        script = BUILDS.get(Path(f).name) or BUILDS.get(Path(f).suffix)
        if not script or script in done:
            continue
        done.add(script)
        r = subprocess.run(["uv", "run", "--script", str(Path(__file__).parent / "validators" / script)],
                           input=json.dumps({"tool_input": {"file_path": str(root() / f)}}),
                           capture_output=True, text=True, timeout=600)
        try:
            verdict = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}
        except ValueError:
            verdict = {}
        if verdict.get("decision") == "block":
            return verdict.get("reason", "build failed")
    return None


def failures(name: str, failed: bool) -> int:
    """Build failures per change, kept in the git dir so the change's hash is untouched."""
    git_dir = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=root(),
                             capture_output=True, text=True).stdout.strip()
    store = Path(git_dir or root() / ".git") / "change_scope.json"
    counts = json.loads(store.read_text()) if store.exists() else {}
    counts[name] = counts.get(name, 0) + 1 if failed else 0
    store.write_text(json.dumps(counts))
    return counts[name]


def report(name: str, task: str | None = None) -> str:
    planned = planned_files(name)
    changed = changed_files(name)
    if not changed:
        return f"[change_scope] {name}: the working tree has no changes outside the change folder: the builder produced nothing."
    untouched = sorted(set(planned_files(name, task)) - set(changed))  # no task: one builder did all of them
    lines = [f"[change_scope] {name}: changed {', '.join(changed)}"]
    error = build(changed)
    fails = failures(name, error is not None)
    lines.append(f"build: FAILED ({fails} in a row)\n{error}" if error else "build: OK")
    outside = sorted(set(changed) - set(planned))
    if outside:
        lines.append(f"outside Files: {', '.join(outside)}")
    if untouched:
        lines.append(f"unchanged files of task {task or '(all)'}: {', '.join(untouched)}")
    plan_class, _ = classify(planned)
    diff_class, why = classify(sorted(set(planned) | set(changed)))
    lines.append(f"size: planned {plan_class}, with the diff {diff_class} ({'; '.join(why)})")
    signals = []
    if untouched:
        signals.append(f"task {task or '(all)'} left {len(untouched)} of its files unchanged")
    if len(outside) > 2:
        signals.append(f"{len(outside)} files outside Files")
    if ORDER.index(diff_class) > ORDER.index(plan_class):
        signals.append(f"class rose to {diff_class}")
    if fails >= 2:
        signals.append("build failed twice")
    lines.append(f"ESCALATE: {'; '.join(signals)}" if signals else "escalate: no")
    return "\n".join(lines)


def hook() -> int:
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    args = data.get("tool_input") or {}
    if data.get("tool_name") not in ("Agent", "Task") or args.get("subagent_type") != "builder":
        return 0
    prompt = args.get("prompt") or ""
    names = sorted(set(CHANGE_REF.findall(prompt)))
    task = (re.findall(r"\bTask (\d+(?:\.\d+)*)\b", prompt) or [None])[0]  # XS/S: one builder, all tasks
    response = data.get("tool_response")
    launched = isinstance(response, dict) and response.get("status") == "async_launched"
    if launched or args.get("run_in_background"):  # returned before the work is done: a report now would lie
        text = "\n".join(f"[change_scope] {n}: the builder runs in background, nothing is checked yet. Builders run "
                         f"in the foreground; when this one finishes run "
                         f"`uv run --script .claude/hooks/change_scope.py report {n}{' ' + task if task else ''}`." for n in names)
    else:
        text = "\n\n".join(report(n, task) for n in names)
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}))
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "size":
        cls, why = classify(planned_files(sys.argv[2]))
        print(f"{cls}: {'; '.join(why)}")
        sys.exit(0)
    if len(sys.argv) in (3, 4) and sys.argv[1] == "report":
        print(report(sys.argv[2], (sys.argv[3:] or [None])[0]))
        sys.exit(0)
    sys.exit(hook())
