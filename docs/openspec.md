# OpenSpec

The plan is an upstream OpenSpec change. There is no second plan format.

```
openspec/changes/<name>/
├── .openspec.yaml   schema, created, x-approved (written by /approve only)
├── proposal.md      why, what changes, impact, assumptions, UNVERIFIED
├── specs/<capability>/spec.md   ADDED / MODIFIED / REMOVED / RENAMED requirements with WHEN/THEN scenarios
├── design.md        research, Context7 findings with versions, decisions (when needed)
├── delta.html       visual before/after drawn with diagram-design (required from class S)
└── tasks.md         checkbox tasks, each with Files: and Tests:
```

| Step | Command |
|---|---|
| Start | `openspec init --tools none` (once per project), `openspec new change <name>` |
| Templates | `openspec instructions proposal|specs|design|tasks --change <name>` |
| Check | `openspec validate <name> --strict` (part of `change_gate.py lint` and `/approve`) |
| Execute | `openspec instructions apply --change <name>` (read by `/smart_build`) |
| Finish | `openspec archive <name>` merges the deltas into `openspec/specs/` |

Why OpenSpec rather than a custom plan file:

- **Scenarios are the acceptance criteria.** Each `#### Scenario:` gets a test; `tasks.md` names which task proves which scenario, and the gate refuses approval if a scenario is not covered.
- **Approval is part of the artifact.** `x-approved` is an extension key: OpenSpec ignores it, `validate --strict` stays green, `archive` keeps it.
- **Knowledge accumulates.** Archived deltas build up `openspec/specs/`, which the analyst reads first on the next request.
- **Small changes stay small.** A bug fix is one `MODIFIED` requirement whose scenario reproduces the bug; a pure refactor sets `skip_specs: true`.

Tested with OpenSpec 2.2.0.
