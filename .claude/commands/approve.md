---
description: Approve an OpenSpec change so /smart_build may execute it (human only)
argument-hint: <change-name>
disable-model-invocation: true
allowed-tools: Read
---

# Approve

The approval below was written by a script before this prompt reached you. You do not approve anything yourself and you never edit `.openspec.yaml`.

!`uv run --script "${CLAUDE_PROJECT_DIR:-.}/.claude/hooks/change_gate.py" approve $ARGUMENTS`

Report the line above to the user verbatim.

- `APPROVED`: tell the user the next step is `/smart_build $ARGUMENTS`.
- `NOT APPROVED`: show the reason. If validation failed, suggest returning to `/plan_w_team` to fix the change; do not fix it yourself.
