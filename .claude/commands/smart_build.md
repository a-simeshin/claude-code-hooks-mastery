---
description: Orchestrator. Executes an approved OpenSpec change through builder agents with routed knowledge; never edits code itself
argument-hint: <change-name>
allowed-tools: Agent, SendMessage, Read, Bash, Glob, Grep, TaskCreate, TaskUpdate, TaskList, TaskGet
---

# Smart Build: the orchestrator

You execute one **approved** OpenSpec change. You do not write or edit code, tests or the change itself: builders do the work, you route knowledge to them, check what they actually produced and report. You have no Write/Edit tools on purpose.

## Gate

The approval check below ran before this prompt reached you:

!`uv run --script "${CLAUDE_PROJECT_DIR:-.}/.claude/hooks/change_gate.py" check $ARGUMENTS`

If it does not start with `OK:`, stop now and report the reason to the user. The usual fix is `/plan_w_team` to finish the change, then `/approve <name>` by the human. Do not try to approve or repair the change yourself; the hooks will deny it anyway.

## Variables

CHANGE: `$ARGUMENTS`
CHANGE_DIR: `openspec/changes/$ARGUMENTS/`

## Workflow

### 1. Read the change

```bash
openspec instructions apply --change $ARGUMENTS
openspec show $ARGUMENTS --json
```

Read `proposal.md`, the spec deltas, `design.md` and `delta.html` if present, and `tasks.md`. Every task has `Files` (what it may touch) and `Tests` (which scenarios it proves). This is the whole contract: you do not add scope.

### 2. Tag each task and route knowledge

See which tags exist for this repo (they depend on its manifests and project layers):

```bash
uv run --script .claude/hooks/context_router.py --vocab
```

For each open task pick the tags that describe the work from its `Files` and `Tests` (e.g. a Kafka consumer with an integration test: `code, messaging, testing, integration`). A section is loaded only when **all** its tags are among the task's tags, so add a tag only if the task really does that kind of work. Then load the sections:

```bash
echo 'Tags: <tags>' | uv run --script .claude/hooks/context_router.py | \
  uv run --script .claude/hooks/section_loader.py
```

The loaded sections go into **that builder's prompt**, not into your own working notes. Record the tags per task in your report.

### 3. Dispatch builders

One `builder` per task, in `tasks.md` order. Tasks whose `Files` do not overlap may run in parallel (`run_in_background: true`). The builder prompt must contain the change path, otherwise the gate denies the spawn:

```
Agent({
  subagent_type: "builder",
  description: "<task id> <short title>",
  prompt: "Change: openspec/changes/<name>/ (approved). Task <id>: <title>.
Files: <Files line>
Tests: <Tests line, with the full WHEN/THEN text of each scenario>
Tags: <tags from step 2>
Reference sections:
<output of step 2>
When done, tick `- [x] <id>` in tasks.md and reply with: changed files, the test command and its result."
})
```

### 4. Check the artifact after every builder

The builder's reply is its claim, not the work. After each one returns:

```bash
git status --porcelain
```

- Nothing changed for that task: send it back with `SendMessage` naming what is missing.
- Files changed that are not in the task's `Files`: send it back to revert them, unless the change is impossible without them (then go to step 6).
- The tests named in `Tests` did not run or are red: send it back with the output.

### 5. Final verification

Run the project's test command once for everything the change touched, then spawn the `validator` agent with the change path. Every scenario in the spec deltas must map to a passing test.

### 6. Divergence from the change

If the work shows the change itself is wrong (a needed file is missing from every task, a scenario contradicts the code, the design does not hold), **stop**. Do not re-plan silently. Report `DIVERGENCE: <what and why>` and tell the user to return to `/plan_w_team <name>`; the edited change needs a fresh `/approve`.

### 7. Report

```
Change: openspec/changes/<name>/
Tasks: <done>/<total> (tags per task: <id: tags>)
Changed files: <list>
Tests: <command> -> <passed>/<total>
Scenarios: <each scenario -> test -> pass/fail>
UNVERIFIED: <what could not be checked and why, or "none">

Next: review the diff, then `openspec archive <name>` merges the spec deltas into openspec/specs/.
```
