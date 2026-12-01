# Analyst, approval, orchestrator

Work is split between two agents with a human approval between them.

| | Analyst: `/plan_w_team <request>` | Orchestrator: `/smart_build <change>` |
|---|---|---|
| Works with | the human, interactively | an approved change only |
| Produces | `openspec/changes/<name>/` | the diff, through `builder` agents |
| May edit | only its change folder | nothing (no Write/Edit tools) |
| Ends with | "review the delta, then `/approve <name>`" | a report, or `DIVERGENCE` back to the analyst |

## Analyst

Every request that changes behaviour goes through the same steps, scaled to its size (a one-line bug gets a three-line proposal, one requirement, one task):

1. **Research**: where the affected code lives and how it works today (`file:line`), living specs and active changes (`openspec list`, `openspec show`), the test landscape.
2. **Library documentation before deciding**: version from the manifest (`pom.xml`, `package.json`, `pyproject.toml`, `Cargo.toml`), documentation of that version through Context7. Unavailable: the decision is marked `UNVERIFIED`.
3. **Interview** with `AskUserQuestion`, only where the answer changes what gets built.
4. **The change**, using `openspec new change` and `openspec instructions <artifact>`:
   - `proposal.md` with `## Assumptions` and `## UNVERIFIED` when non-empty;
   - spec deltas whose `#### Scenario:` blocks (`WHEN`/`THEN`) are the acceptance criteria;
   - `design.md` when there is something to decide;
   - `tasks.md`, each task with `Files:` (what it may touch) and `Tests:` (which scenarios it proves, by exact title).
5. **Visual delta**, before and after, only what changes: class, state and algorithm diagrams for code; architecture, call sequence, data flow, pipeline and data model for processes and technology; two schematic screens for UI. Every diagram except UI is drawn with the [`diagram-design`](https://github.com/cathrynlavery/diagram-design) skill into `delta.html` in the change folder; `lint` fails without it from class S up.
6. **Hand-off**: `change_gate.py lint` must pass, then the analyst stops and asks the human to review and approve.

A question about the code that changes nothing gets a report with `file:line` references and no change folder.

## Approval

`/approve <name>` is a command only a human can run (`disable-model-invocation: true`). Its approval is written by `change_gate.py` before the prompt reaches the model:

- it refuses changes that fail `openspec validate --strict`, have a task without `Files` or `Tests`, or have a scenario no task tests;
- it writes `x-approved` (who, when, content hash) into the change's `.openspec.yaml`.

The hash covers every file of the change except `.openspec.yaml`, with task checkboxes normalised, so builders ticking `tasks.md` keep the approval valid while any other edit makes it stale.

The `PreToolUse` hook (`change_gate.py` registered in `.claude/settings.json`) denies:

- Write/Edit on any `.openspec.yaml` and Bash commands mentioning `x-approved` (no self-approval);
- spawning a `builder` whose prompt does not name an approved, current change.

Limit: a determined agent can still rewrite the file through an indirect shell command. The hook stops self-approval by instruction and honest mistakes; the hard boundary is a sandbox.

## Orchestrator

1. The approval check runs before the prompt reaches the model; anything but `OK:` stops the run.
2. Reads the change (`openspec instructions apply`, `openspec show`).
3. Routes reference sections per task and puts them into that builder's prompt.
4. One builder per task; tasks with disjoint `Files` may run in parallel.
5. After every builder: `git status --porcelain` against the task's `Files`; nothing changed, out-of-scope files or red tests send the builder back.
6. Final test run and the `validator` agent: every scenario maps to a passing test.
7. If the change itself turns out wrong, it stops with `DIVERGENCE` and the human returns to the analyst; the edited change needs a fresh `/approve`.
8. Report, then `openspec archive <name>`.

## Self-check

```bash
uv run --script tests/test_change_gate.py
```

Runs the gate against a real `openspec` CLI: blocked before approval, approval, task ticks keep it, edits make it stale, self-approval denied, invalid or untested changes not approvable.
