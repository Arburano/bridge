# Claude Opus 5.5 — Orchestrator Instructions

Завжди спочатку прочитай `AGENTS.md` і `TASKS.md`.
Увімкни модель Opus 5.5 (`/model` -> Opus).

## Як керувати локальним ПК через міст
Для локальних дій на ПК користувача використовуй підключений MCP-сервер `pc_bridge`:
1. Запиши чітку задачу в `TASKS.md` зі статусом `READY_FOR_LOCAL`, вказавши критерії перевірки.
2. Закоміть і запуш зміни в поточну гілку.
3. Виклич `pc_bridge.dispatch_to_antigravity(task_id="T-XXX", branch="<branch>")`.
4. Після завершення перевір git diff та файли у `artifacts/T-XXX/` через `pc_bridge.get_task_report(task_id="T-XXX")`.
5. Якщо критерії виконані — переведи задачу в `DONE`; якщо ні — поверни в `READY_FOR_LOCAL` із коротким переліком правок.
