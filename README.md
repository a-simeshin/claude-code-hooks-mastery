# Claude Code Hooks Mastery

[![en](https://img.shields.io/badge/lang-en-blue.svg)](https://github.com/a-simeshin/claude-code-hooks-mastery/blob/main/README.md)
[![ru](https://img.shields.io/badge/lang-ru-blue.svg)](https://github.com/a-simeshin/claude-code-hooks-mastery/blob/main/README.ru.md)

> Personal fork of [disler/claude-code-hooks-mastery](https://github.com/disler/claude-code-hooks-mastery) — a multi-agent framework for **Java**, **React/TypeScript**, and **Python** projects built on Claude Code hooks.

## Goal

Make Claude Code agent work **independently and consistently** — you describe a task, Claude Code delivers a quality result that matches your expectations.

### Principles

1. **Automate everything except the decision**: research, planning, building, review and validation run by agents; what gets built is approved by a human (`/approve`), and nothing is built without it
2. **Control via deterministic scripts**: approval, routing, size class, scope and build checks are hard scripts, not LLM discretion
3. **Never delete files**: destructive operations are prohibited; hooks enforce this at the system level
4. **Document into project memory**: decisions and outcomes are recorded into long-term project-level memory (OpenSpec specs, Serena)
5. **Strict format validation**: an OpenSpec change passes `validate --strict`, every task names its `Files` and `Tests`, every scenario is tested, before it can be approved
6. **Tagged coding standards**: the orchestrator tags each task and gets only the matching sections; project and repo layers override the base

## Quick Start

```bash
curl -fsSL https://raw.githubusercontent.com/a-simeshin/claude-code-hooks-mastery/main/install.sh | bash
```

Installs `.claude/` directory with refs, agents, hooks, and validators into the current project.

**Prerequisites:** [Claude Code](https://docs.anthropic.com/en/docs/claude-code), [Astral UV](https://docs.astral.sh/uv/) (auto-installed)

```bash
# Non-interactive install (for CI/Claude Code automation)
bash install.sh --force

# Custom options via env vars
TTS_ENABLED=y bash install.sh --force

# Uninstall
curl -fsSL https://raw.githubusercontent.com/a-simeshin/claude-code-hooks-mastery/main/uninstall.sh | bash
```

## Architecture

```mermaid
flowchart TB
    subgraph Analyst["/plan_w_team (analyst, interactive)"]
        req["Request"] --> research["Research code<br/>+ Context7 by manifest version"]
        research --> interview["Interview (AskUserQuestion)"]
        interview --> change["openspec/changes/&lt;name&gt;/<br/>proposal, spec deltas, design,<br/>delta.html, tasks (Files, Tests)"]
        change --> lint["change_gate.py lint<br/>validate --strict, Files/Tests,<br/>every scenario tested"]
    end

    lint --> approve["/approve &lt;name&gt; (human only)<br/>x-approved + content hash"]

    subgraph Orchestrator["/smart_build &lt;name&gt; (no Write/Edit)"]
        gate["change_gate.py check"] --> route["tags per task<br/>context_router.py + section_loader.py"]
        route --> builder["builder per task<br/>(gate denies spawn without approval)"]
        builder --> artifact["git status vs task Files"]
        artifact -->|missing / out of scope| builder
        artifact --> verify["tests + validator<br/>scenario → test"]
        verify -->|change is wrong| back["DIVERGENCE → back to analyst"]
    end

    approve --> gate
    verify --> archive["openspec archive &lt;name&gt;"]
```

Editing the change after `/approve` makes the approval stale: the gate compares a content hash, so the human re-approves what actually runs.

## Features

This fork extends [@disler](https://github.com/disler)'s original repository.

| Feature | What it does | vs Original | Docs |
|---------|-------------|-------------|------|
| **Context Routing** | Tag-based section routing with base, project and repo layers: loads only the refs a task needs, zero LLM cost | Original loads all refs into context | [docs/context-routing.md](docs/context-routing.md) |
| **Analyst + approval** | `/plan_w_team` grooms the request into an OpenSpec change; only a human can `/approve` it, and builders cannot start without that approval | Not in original | [docs/plan-w-team.md](docs/plan-w-team.md) |
| **Testing Strategy** | Enforced 80/15/5 test pyramid (unit / integration-API / UI e2e), dedicated `write-tests` task | Not in original | [docs/testing-strategy.md](docs/testing-strategy.md) |
| **Plan Review** | Two-stage gate before build: structural validator + 8-criteria Opus architect critic | Not in original | [docs/plan-review.md](docs/plan-review.md) |
| **Context7** | Optional live documentation lookup for any library via MCP | Not in original | [docs/context7.md](docs/context7.md) |
| **Serena** | Optional semantic code navigation via LSP — symbol search, references, type hierarchy | Not in original | [docs/serena.md](docs/serena.md) |
| **Validators** | Smart dispatcher runs matching validators per file extension (Java/React/Python) | Separate hooks per tool in original | [docs/validators.md](docs/validators.md) |
| **Status Line** | Recommends [claude-hud](https://github.com/jarrodwatts/claude-hud) — context bar, usage limits, tool/agent tracking, todos | Basic in original | [docs/status-line.md](docs/status-line.md) |
| **OpenSpec** | The change folder is the single plan artifact: scenarios are acceptance criteria, `validate --strict` gates approval, `archive` grows the living specs | Not in original | [docs/openspec.md](docs/openspec.md) |
| **Install / Uninstall** | One-line `curl` install + non-interactive mode for CI/Claude Code | Manual setup in original | [docs/install.md](docs/install.md) |

## CLAUDE.md Coverage

This fork's flow **fully covers** the four behavioral guidelines from [andrej-karpathy-skills/CLAUDE.md](https://github.com/forrestchang/andrej-karpathy-skills/blob/main/CLAUDE.md) (Think Before Coding, Simplicity First, Surgical Changes, Goal-Driven Execution) — every section is enforced by an automated mechanism, not left to LLM discretion.

Compatible with any project that drops its own `CLAUDE.md` in the root: the `builder` agent reads it via `Glob("**/CLAUDE.md")` and merges it on top of these defaults.

| CLAUDE.md section | Enforced by | Strength |
|-------------------|-------------|----------|
| **§1 Think Before Coding** — assumptions, ambiguity, tradeoffs | `plan_w_team` Interview Round 1 + Round 2 (`AskUserQuestion`); plan-reviewer criteria #1 Problem Alignment, #3 Questions Gap | Strong — formalized gate |
| **§2 Simplicity First** — minimum code, no speculative abstractions | plan-reviewer criterion #5 Overengineering — explicit FAIL | Strong — gate |
| **§3 Surgical Changes** — touch only what's needed, no scope creep | `Files` per task in the approved change; `change_scope.py` after every builder compares the working tree (untracked included) with them and escalates by size | Strong — gate + post-check |
| **§3 Match existing style** | Refs chosen by task tags via `context_router.py`, project and repo layers override the base + Context7 for live API docs | Strong |
| **§4 Goal-Driven Execution** — verifiable success criteria | spec scenarios are the acceptance criteria and `change_gate.py` refuses approval while any scenario has no test; linters on every edit, the build once after each builder | Strong — auto-enforced |

## MCP Integrations

### [Context7](https://github.com/upstash/context7) (optional)

Live documentation lookup for any library. When available, builder and validator agents query Context7 before implementation to get current API references instead of relying on training data. Covers Spring Boot, React, FastAPI, and any other library. If not configured, agents fall back to refs and training data.

### [Serena](https://github.com/oraios/serena) (optional)

Semantic code intelligence via Language Server Protocol. When available, all agents prefer Serena's symbol-level navigation (`find_symbol`, `get_symbols_overview`, `find_referencing_symbols`) over Glob/Grep for code exploration. Plan_w_team also uses Serena's `write_memory` / `read_memory` to persist architectural decisions across sessions. If Serena is not configured, agents fall back to Glob/Grep/Read.

### [OpenSpec](https://www.npmjs.com/package/@fission-ai/openspec) (required)

The plan artifact is an OpenSpec change (`npm i -g @fission-ai/openspec`, tested with 2.2). `/plan_w_team` runs `openspec init --tools none` if the project has no `openspec/` yet. Approval is stored as the extension key `x-approved` in the change's `.openspec.yaml`, which `openspec validate --strict` accepts and `openspec archive` carries along. After the build, `openspec archive <name>` merges the spec deltas into `openspec/specs/`.

### [claude-hud](https://github.com/jarrodwatts/claude-hud) (recommended)

Rich status line for Claude Code — context window, usage rate limits, tool/agent tracking, todos, git status, and more. Install via Claude Code plugin marketplace:

```
/plugin marketplace add jarrodwatts/claude-hud
/plugin install claude-hud
/claude-hud:setup
```

Configure display with `/claude-hud:configure` — choose layout (compact/expanded), toggle elements, customize colors.

## Commands

| Command | Description |
|---------|-------------|
| `/plan_w_team <request>` | Analyst: research, Context7, interview, OpenSpec change with visual delta and tasks |
| `/approve <change>` | Human-only approval of a change (the model cannot invoke it) |
| `/smart_build <change>` | Orchestrator: executes an approved change through builders, checks the artifact, reports |

## Credits

- Original repository by [@disler](https://github.com/disler)
- Research: [ACC-Collab (ICLR 2025)](https://openreview.net/forum?id=nfKfAzkiez), [MAST (ICLR 2025)](https://arxiv.org/abs/2503.13657), [AdaptOrch (2026)](https://arxiv.org/abs/2602.16873)
