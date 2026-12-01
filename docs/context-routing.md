# Context Routing

## Problem

Claude Code agents have exactly one built-in way to consistently receive project knowledge — `CLAUDE.md`. This file is loaded into every session, every agent, every prompt. It works for small, single-stack projects.

But for a full-stack monorepo with Java + React + Python:

- Java coding standards alone are ~4,200 tokens (Spring Boot patterns, error handling, Java 17/21 features)
- Java testing patterns — another ~8,600 tokens (Testcontainers, MockMvc, Selenide, JaCoCo)
- React patterns — ~13,500 tokens (React 19, Next.js 15, Vite, React Router v7)
- Python patterns — ~12,400 tokens (FastAPI, Pydantic v2, Pytest)

Putting all of this into `CLAUDE.md` means **~40,000 tokens loaded on every single interaction** — even when you're fixing a typo in one Python file. That's expensive, and research shows it actively degrades quality (see [Research](#research) below).

This creates a tradeoff:
- **No standards** → Claude writes generic code that doesn't match your project
- **Standards in CLAUDE.md** → 40k tokens burned per interaction, most irrelevant, quality degrades from context overload

## Solution

Knowledge is split into **tagged sections**, and the orchestrator chooses tags per task. A deterministic router turns the tags into sections; no keyword guessing, no LLM call.

```markdown
<!-- section:integration tags=testing,integration -->
...
<!-- /section:integration -->
```

A section is loaded only when **all of its tags** are among the task's tags. `testing` alone gives the general testing sections (philosophy, structure); `testing, integration` adds the integration section; `testing, http, mocking` adds WireMock. The orchestrator gets the vocabulary with `--vocab` and tags each task from its `Files` and `Tests` in `tasks.md`. The analyst does not tag: tags are about which standards the builder needs, not about what to build.

An unknown tag is an error that lists the vocabulary, so a typo never silently loads nothing. Tags match exactly: `test` does not match `testing`.

## Layers

| Layer | Where | Applies when |
|---|---|---|
| base | `.claude/refs/*.md` | always, filtered by stack (below) |
| project | `.claude/refs/project/<id>/*.md` | `<id>/project.json` matches the repo |
| repo | `.claude/knowledge/*.md` | always (lives in the repo being built) |

A higher layer **replaces** a lower section with the same key. The key is `<file stem>#<section>`; a section in another file overrides it with `key=` in the marker:

```markdown
<!-- section:kafka tags=testing,messaging key=java-testing#kafka -->
Our Kafka tests use the in-house broker stub, not Testcontainers.
<!-- /section:kafka -->
```

**Stack filter.** Files named `java-*`, `python-*`, `react-*`, `rust-*` apply only when the repo has that stack's manifest: `pom.xml`/`build.gradle(.kts)`, `pyproject.toml`/`setup.py`/`requirements.txt`, `package.json` containing `"react"`, `Cargo.toml`. So `--vocab` and routing show only what applies to this repo. A repo with two stacks gets both stacks' sections for a shared tag.

**Project layer.** `project.json` is `{"manifest": "Cargo.toml", "match": "frap"}`: the folder applies when that manifest exists and contains the string. The shipped example is `refs/project/frap-core/` (Rust standards of one engine).

## Usage

```bash
# What can be routed in this repo
uv run --script .claude/hooks/context_router.py --vocab
# {"tags": ["api", "build", ...], "layers": ["base", "project:frap-core"]}

# Route and load (stdin: a "Tags:" line, or JSON {"tags": [...]})
echo 'Tags: testing, integration' | uv run --script .claude/hooks/context_router.py | \
  uv run --script .claude/hooks/section_loader.py
```

The router prints `{"sections": ["refs/java-testing.md#integration", ...]}`: ids are paths relative to `.claude/`. The loader prints the sections as markdown with a token estimate and refuses ids that leave `.claude/`.

## Who calls it

- `/smart_build` (orchestrator), step 2: tags every task, loads its sections into the builder's prompt.
- `plan-reviewer`: loads the standards for the planned work to check pattern compliance.
- `builder`: only as a fallback when its prompt has no sections.

## Why tags, not keywords

The previous router matched ~300 keywords in the task text, with priorities, stack disambiguation and companion rules. It failed in both directions: `service` in a pytest task pulled Java sections, and a task phrased without the magic words got nothing. Tags move the decision to the one agent that has read the whole change, keep the router to ~100 lines, and make overriding a standard a matter of adding a section with the same key in a higher layer.

## Research

| Research | Direct relevance |
|----------|-----------------|
| [Context Rot](https://research.trychroma.com/context-rot) (Chroma, 2025) | Accuracy drops 75% → 55% as context grows. Justifies loading ~5k tokens instead of ~40k. |
| [Maximum Effective Context Window](https://arxiv.org/abs/2509.21361) (Paulsen, 2025) | Effective window across 11 LLMs: 100–2,500 tokens for complex tasks. Our ~5k loaded tokens are near the practical ceiling. |
| [SWE-Pruner](https://arxiv.org/abs/2601.16746) (Yang et al., 2026) | Section-level granularity preserves code structure; token-level pruning breaks syntax. 23–38% token reduction, <1% performance drop. |
| [Routing Survey](https://arxiv.org/abs/2502.00409) (Varangot-Reille et al., 2025) | Classifies deterministic rule-based routing as the simplest and most reliable category. |
| [RCR-Router](https://arxiv.org/abs/2508.04903) (2025) | Role-aware context routing in multi-agent systems — builder and validator receive different context subsets. Matches our builder/validator split. |
| [Cursor Rules Study](https://arxiv.org/abs/2512.18925) (Jiang et al., 2025) | 401 repos analyzed: different languages need different rule types, 28.7% of monolithic rules are duplicates. Validates per-stack routing. |

## Key Files

| File | Purpose |
|---|---|
| `.claude/hooks/context_router.py` | tags + layers -> section ids, `--vocab` |
| `.claude/hooks/section_loader.py` | section ids -> markdown |
| `.claude/refs/*.md` | base standards (Java, Python, React) |
| `.claude/refs/project/<id>/` | project layer with `project.json` |
| `.claude/knowledge/*.md` | repo layer |
| `tests/test_context_router.py` | self-check: stack filter, all-tags selection, unknown tag, layer override, loader |
