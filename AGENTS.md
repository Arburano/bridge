# Multi-Agent Contract (Opus 5.5 + Antigravity)

## Roles
- **Architect / Orchestrator (`@opus`, Claude Opus 5.5):**
  - Декомпозує фічі, оновлює `TASKS.md`, пише специфікації та архітектурні рішення.
  - Приймає роботу за критеріями приймання (Acceptance Criteria) і робить фінальний code/asset review.
  - Не запускає важкі локальні інструменти напряму — делегує їх `@antigravity` через MCP-міст `pc_bridge`.

- **Local Executor (`@antigravity`, Google Antigravity CLI/IDE):**
  - Виконує задачі зі статусом `READY_FOR_LOCAL` та власником `@antigravity`.
  - Має повний доступ до ПК: Blender, локальні MCP-сервери, GPU, файлова система, збірка й запуск клієнтів.
  - Зберігає докази виконання (рендери, логи, скриншоти) в `artifacts/<TASK_ID>/`.
  - Після завершення змінює статус задачі в `TASKS.md` на `IN_REVIEW` і пушить зміни у гілку задачі.

## Workflow Rules
1. Єдине джерело правди про задачі — `TASKS.md`.
2. Кожна задача має ID (`T-001`), Owner (`@opus` або `@antigravity`) і Status:
   `TODO` → `READY_FOR_LOCAL` → `IN_PROGRESS` → `IN_REVIEW` → `DONE` (або `BLOCKED`).
3. `@antigravity` НЕ змінює архітектурні вимоги в `AGENTS.md` та не закриває задачі в `DONE` самостійно.
4. Перед початком роботи обидва агенти синхронізують гілку (`git pull --rebase`).
