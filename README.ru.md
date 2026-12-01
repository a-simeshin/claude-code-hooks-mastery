# Claude Code Hooks Mastery

[![en](https://img.shields.io/badge/lang-en-blue.svg)](https://github.com/a-simeshin/claude-code-hooks-mastery/blob/main/README.md)
[![ru](https://img.shields.io/badge/lang-ru-blue.svg)](https://github.com/a-simeshin/claude-code-hooks-mastery/blob/main/README.ru.md)

> Персональный форк [disler/claude-code-hooks-mastery](https://github.com/disler/claude-code-hooks-mastery) — мультиагентный фреймворк для проектов на **Java**, **React/TypeScript** и **Python**, построенный на хуках Claude Code.

## Цель

Сделать работу Claude Code в агентном режиме **максимально независимой и консистентной** — вы описываете задачу, Claude Code выдаёт качественный результат, соответствующий вашим ожиданиям.

### Принципы

1. **Автоматизировано всё, кроме решения**: исследование, план, сборку, ревью и валидацию делают агенты; что строить, одобряет человек (`/approve`), без апрува ничего не строится
2. **Контроль через детерминированные скрипты**: апрув, маршрутизация знаний, класс размера, scope и сборка проверяются жёсткими скриптами, а не решениями LLM
3. **Запрет на удаление файлов**: деструктивные операции запрещены; хуки обеспечивают это на системном уровне
4. **Документирование в память проекта**: решения и результаты записываются в долгосрочную память проекта (спеки OpenSpec, Serena)
5. **Строгая валидация формата**: change OpenSpec проходит `validate --strict`, у каждой задачи есть `Files` и `Tests`, каждый сценарий покрыт тестом, иначе апрув невозможен
6. **Стандарты кода по тегам**: оркестратор ставит задаче теги и получает только подходящие секции; слои project и repo переопределяют base

## Быстрый старт

```bash
curl -fsSL https://raw.githubusercontent.com/a-simeshin/claude-code-hooks-mastery/main/install.sh | bash
```

Устанавливает директорию `.claude/` с refs, агентами, хуками и валидаторами в текущий проект.

**Зависимости:** [Claude Code](https://docs.anthropic.com/en/docs/claude-code), [Astral UV](https://docs.astral.sh/uv/) (ставится автоматически)

```bash
# Неинтерактивная установка (для CI/автоматизации Claude Code)
bash install.sh --force

# Пользовательские параметры через переменные окружения
TTS_ENABLED=y bash install.sh --force

# Удаление
curl -fsSL https://raw.githubusercontent.com/a-simeshin/claude-code-hooks-mastery/main/uninstall.sh | bash
```

## Архитектура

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

Правка изменения после `/approve` делает апрув недействительным: гейт сравнивает хеш содержимого, поэтому человек заново апрувит то, что действительно уйдёт в работу.

## Возможности

Этот форк расширяет [оригинальный репозиторий](https://github.com/disler/claude-code-hooks-mastery) от [@disler](https://github.com/disler).

| Возможность | Что делает | vs Оригинал | Docs |
|-------------|-----------|-------------|------|
| **Context Routing** | Маршрутизация по тегам со слоями base, project и repo: загружает только нужные задаче refs, без затрат на LLM | Оригинал загружает все refs в контекст | [docs/context-routing.md](docs/context-routing.md) |
| **Аналитик и апрув** | `/plan_w_team` превращает запрос в изменение OpenSpec; апрув ставит только человек командой `/approve`, без него воркеры не запускаются | Нет в оригинале | [docs/plan-w-team.md](docs/plan-w-team.md) |
| **Testing Strategy** | Обязательная пирамида тестирования 80/15/5 (unit / integration-API / UI e2e), выделенная задача `write-tests` | Нет в оригинале | [docs/testing-strategy.md](docs/testing-strategy.md) |
| **Plan Review** | Двухэтапный гейт перед сборкой: структурный валидатор + 8-критериальный критик на Opus | Нет в оригинале | [docs/plan-review.md](docs/plan-review.md) |
| **Context7** | Опциональный поиск актуальной документации для любой библиотеки через MCP | Нет в оригинале | [docs/context7.md](docs/context7.md) |
| **Serena** | Опциональная семантическая навигация по коду через LSP — поиск символов, ссылок, иерархии типов | Нет в оригинале | [docs/serena.md](docs/serena.md) |
| **Validators** | Умный диспетчер запускает подходящие валидаторы по расширению файла (Java/React/Python) | Отдельные хуки на каждый инструмент в оригинале | [docs/validators.md](docs/validators.md) |
| **Status Line** | Рекомендуем [claude-hud](https://github.com/jarrodwatts/claude-hud) — контекст, лимиты, инструменты, агенты, todos | Базовый в оригинале | [docs/status-line.md](docs/status-line.md) |
| **OpenSpec** | Папка изменения как единственный артефакт плана: сценарии служат критериями приёмки, `validate --strict` стоит перед апрувом, `archive` пополняет живые спецификации | Нет в оригинале | [docs/openspec.md](docs/openspec.md) |
| **Install / Uninstall** | Установка одной командой `curl` + неинтерактивный режим для CI/Claude Code | Ручная настройка в оригинале | [docs/install.md](docs/install.md) |

## Покрытие CLAUDE.md

Flow этого форка **полностью покрывает** четыре поведенческих правила из [andrej-karpathy-skills/CLAUDE.md](https://github.com/forrestchang/andrej-karpathy-skills/blob/main/CLAUDE.md) (Think Before Coding, Simplicity First, Surgical Changes, Goal-Driven Execution) — каждая секция обеспечена автоматическим механизмом, а не отдана на усмотрение LLM.

Совместимо с любым проектом, где в корне лежит свой `CLAUDE.md`: агент `builder` читает его через `Glob("**/CLAUDE.md")` и накладывает поверх этих дефолтов.

| Секция CLAUDE.md | Чем обеспечена | Степень |
|------------------|----------------|---------|
| **§1 Think Before Coding** — допущения, неоднозначности, tradeoffs | `plan_w_team` Interview Round 1 + Round 2 (`AskUserQuestion`); plan-reviewer критерии #1 Problem Alignment, #3 Questions Gap | Сильно — формализованный гейт |
| **§2 Simplicity First** — минимум кода, без спекулятивных абстракций | plan-reviewer критерий #5 Overengineering — явный FAIL | Сильно — гейт |
| **§3 Surgical Changes** — трогать только нужное, без скоупкрипа | `Files` у каждой задачи в одобренном change; `change_scope.py` после каждого builder сверяет с ними рабочее дерево (включая untracked) и поднимает класс по сигналам | Сильно — гейт + пост-проверка |
| **§3 Match existing style** | Refs по тегам задачи через `context_router.py`, слои project и repo переопределяют base + Context7 для актуальных API | Сильно |
| **§4 Goal-Driven Execution** — верифицируемые критерии успеха | сценарии спеки служат критериями приёмки, `change_gate.py` не даёт апрув, пока у сценария нет теста; линтеры на каждую правку, сборка один раз после каждого builder | Сильно — автоэнфорс |

## MCP-интеграции

### [Context7](https://github.com/upstash/context7) (опционально)

Поиск актуальной документации для любой библиотеки. Когда доступен, агенты builder и validator запрашивают Context7 перед реализацией, чтобы получить актуальные API-ссылки вместо данных из обучения. Покрывает Spring Boot, React, FastAPI и любые другие библиотеки. Если не настроен — агенты используют refs и данные обучения.

### [Serena](https://github.com/oraios/serena) (опционально)

Семантическая навигация по коду через Language Server Protocol. Когда доступна, все агенты предпочитают символьную навигацию Serena (`find_symbol`, `get_symbols_overview`, `find_referencing_symbols`) вместо Glob/Grep. Plan_w_team также использует `write_memory` / `read_memory` для сохранения архитектурных решений между сессиями. Если Serena не настроена — агенты используют Glob/Grep/Read.

### [OpenSpec](https://www.npmjs.com/package/@fission-ai/openspec) (обязательно)

Артефакт плана это изменение OpenSpec (`npm i -g @fission-ai/openspec`, проверено на 2.2). Если в проекте ещё нет `openspec/`, `/plan_w_team` выполняет `openspec init --tools none`. Апрув хранится ключом расширения `x-approved` в `.openspec.yaml` изменения: `openspec validate --strict` его принимает, `openspec archive` переносит вместе с изменением. После сборки `openspec archive <имя>` вливает дельты спецификаций в `openspec/specs/`.

### [claude-hud](https://github.com/jarrodwatts/claude-hud) (рекомендуется)

Информативная статусная строка для Claude Code — контекстное окно, лимиты использования, отслеживание инструментов/агентов, todos, git-статус и многое другое. Установка через маркетплейс плагинов Claude Code:

```
/plugin marketplace add jarrodwatts/claude-hud
/plugin install claude-hud
/claude-hud:setup
```

Настройка отображения через `/claude-hud:configure` — выбор layout (compact/expanded), переключение элементов, кастомизация цветов.

## Команды

| Команда | Описание |
|---------|----------|
| `/plan_w_team <запрос>` | Аналитик: исследование, Context7, интервью, изменение OpenSpec с визуальной дельтой и задачами |
| `/approve <изменение>` | Апрув изменения, только человек (модель вызвать не может) |
| `/smart_build <изменение>` | Оркестратор: исполняет апрувнутое изменение через воркеров, проверяет артефакт, отчитывается |

## Credits

- Оригинальный репозиторий от [@disler](https://github.com/disler)
- Исследования: [ACC-Collab (ICLR 2025)](https://openreview.net/forum?id=nfKfAzkiez), [MAST (ICLR 2025)](https://arxiv.org/abs/2503.13657), [AdaptOrch (2026)](https://arxiv.org/abs/2602.16873)
