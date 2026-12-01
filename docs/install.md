# Install / Uninstall

One-line installer that copies the `.claude/` directory into your project.

## Install

```bash
curl -fsSL https://raw.githubusercontent.com/a-simeshin/claude-code-hooks-mastery/main/install.sh | bash
```

Interactive prompt: start Claude Code with `--dangerously-skip-permissions` (agentic mode).

## Non-Interactive Install

For CI pipelines or Claude Code automation:

```bash
bash install.sh --force
```

| Variable | Values | Default |
|----------|--------|---------|
| `AGENTIC_MODE` | `y` / `n` | `n` |

## What Gets Installed

```
.claude/
├── commands/          — slash commands (plan_w_team, smart_build, etc.)
├── agents/team/       — agent definitions (builder, validator, plan-reviewer)
├── hooks/             — context router, section loader, validators
├── refs/              # tagged standards (Java, React, Python; project layers in refs/project/)
├── settings.json      — hook configuration
└── CLAUDE.md          — project instructions
```

## Uninstall

```bash
curl -fsSL https://raw.githubusercontent.com/a-simeshin/claude-code-hooks-mastery/main/uninstall.sh | bash
```

Removes the `.claude/` directory and all installed files.

## Prerequisites

- [Claude Code](https://docs.anthropic.com/en/docs/claude-code) — CLI tool
- [Astral UV](https://docs.astral.sh/uv/) — auto-installed by the script if missing

## Optional Dependencies

| Tool | What for | Install |
|------|----------|---------|
| [Context7](context7.md) | Live documentation lookup | Add MCP server to config |
| [Serena](serena.md) | Semantic code navigation | Add MCP server to config |
| [OpenSpec](openspec.md) | Living specs & delta tracking | `npm i -g @fission-ai/openspec && openspec init --tools claude` |
| [diagram-design](https://github.com/cathrynlavery/diagram-design) | Before/after diagrams of the analyst (required for changes of class S and above) | `/plugin marketplace add cathrynlavery/diagram-design && /plugin install diagram-design@diagram-design` |
| [claude-hud](status-line.md) | Rich status line (context, limits, tools, agents, todos) | `/plugin marketplace add jarrodwatts/claude-hud && /plugin install claude-hud` |
