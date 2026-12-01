# Validators

Automated code quality checks in two tiers:

- **per edit** (PostToolUse on Write/Edit): fast file-level linters and formatters;
- **once per builder** (PostToolUse on the `builder` Agent call, `change_scope.py`): the project build. Compiling after every edit costs minutes per task and adds nothing: the builder runs its tests at the end anyway. Coverage (JaCoCo) runs in the validator agent's final pass.

## Validator Dispatcher

A single `validator_dispatcher.py` replaces 7+ separate hook entries in `settings.json`. It reads the file extension from stdin JSON and runs only the validators relevant to that file type (~57% fewer subprocess invocations).

```mermaid
flowchart LR
    A["Builder: Write/Edit"] --> B["validator_dispatcher.py"]
    B --> C{file extension?}
    C -->|.java| D["Spotless + PMD"]
    C -->|.ts/.tsx| E["ESLint"]
    C -->|.py| F["Ruff + Ty + Bandit"]
    C -->|pom.xml| G["OSS Index"]
    H["Builder returns"] --> I["change_scope.py"] --> J["Maven compile / TSC once,<br/>diff vs tasks.md Files both ways, size escalation"]
```

## Validators by Extension

| Extension | Validators | What they check |
|-----------|------------|-----------------|
| `.java` | Spotless, PMD | Code formatting (Palantir style), static analysis |
| `.ts`, `.tsx` | ESLint | Lint rules |
| `.js`, `.jsx` | ESLint, Prettier | Lint rules, formatting |
| `.mjs`, `.cjs` | ESLint | Lint rules |
| `.css`, `.scss`, `.json` | Prettier | Formatting |
| `.py` | Ruff, Ty, Bandit | Lint + format, type checking, security analysis |
| `pom.xml` | OSS Index | Dependency vulnerability scan |

After each builder, once: Maven `compile test-compile` at the reactor root if `.java` or `pom.xml` changed, TSC if `.ts`/`.tsx` changed (`change_scope.py`). A failure goes to the orchestrator with the compiler output; two failures in a row are an escalation signal.

## How It Works

1. Builder agent writes/edits a file
2. PostToolUse hook fires with JSON: `{"tool_name": "Write", "tool_input": {"file_path": "src/Main.java", ...}}`
3. `validator_dispatcher.py` extracts file extension from `file_path`
4. Runs matching validators sequentially
5. If any validator fails → builder sees the error and fixes it
6. If all pass → proceed to next step

## Key Files

- `.claude/hooks/validators/validator_dispatcher.py` — smart dispatcher
- `.claude/hooks/validators/spotless_validator.py` — Java formatting (Palantir)
- `.claude/hooks/validators/maven_compile_validator.py`: `mvn -q -B compile test-compile` at the reactor root, once per builder (from `change_scope.py`)
- `.claude/hooks/validators/pmd_validator.py` — Java static analysis
- `.claude/hooks/validators/eslint_validator.py` — JS/TS linting
- `.claude/hooks/validators/tsc_validator.py` — TypeScript type checking
- `.claude/hooks/validators/prettier_validator.py` — JS/CSS formatting
- `.claude/hooks/validators/ruff_validator.py` — Python lint + format
- `.claude/hooks/validators/ty_validator.py` — Python type checking
- `.claude/hooks/validators/bandit_validator.py` — Python security analysis
- `.claude/hooks/validators/ossindex_validator.py` — Dependency vulnerabilities
