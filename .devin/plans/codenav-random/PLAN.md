# План: тест tools-codenav на Random (`/Users/andrey.sachuk/random/Random`)

ТЗ: [SPEC.md](SPEC.md) (v2, 2026-12-04). Ветка: `feature/tools-codenav`.
Merge в `main` — только по решению пользователя после T05.

Продолжение tools-codenav после T04: T03 не дал измеренной пользы индекса
на малом проекте; здесь — реальный большой проект и матрица с живым Rider.

## Workflow

Одна задача = одна новая сессия Devin. Задачи по порядку. Старт сессии —
тот же промпт, что в `.devin/plans/tools-codenav/PLAN.md` (читать SPEC.md,
PLAN.md, `.devin/workflow-log.md`; ветка `feature/tools-codenav`, чистое
дерево; `/process-story:story-loop`; done-гейт; коммит без бампа версии).

Done-гейт общий: `python3 scripts/audit.py validate` — 0 errors; новые
файлы в `plugins/` — с `.meta`; правки `AGENTS.md`/`rules/`/`skills/`/
`agents/` — `audit.py claims > Logs/claims-<Txx>.txt` со сверкой; запись
в `.devin/workflow-log.md`; статус → DONE (или PENDING: <что не проверено>).

## Статус

| ID | Задача | Зависит от | Статус |
|---|---|---|---|
| T01 | Подготовка Random: filtered .sln, .devin-конфиг, Rider, shim | — | TODO |
| T02 | Этап A: навигационные запросы, матрица режимов | T01 | TODO |
| T03 | Этап B: задача-правка, метрики, откат | T02 | TODO |
| T04 | Отчёт RESULTS.md + решение о merge | T03 | TODO |

## Задачи

### T01. Подготовка Random

- `Random.filtered.sln` через `grep -v '\.Player\.csproj'`; зафиксировать,
  что стоковый `Random.sln` roslyn-nav отклоняет (ожидаемый факт, не
  блокер — filtered и есть workaround).
- `.devin/config.json` в Random: `requiredPlugins` с `tools-codenav` +
  `ide-rider`, allow `Exec(python3)`/`Exec(grep)`; MCP `rider` не
  регистрируется — `rider_nav.py` ходит в Rider по HTTP (endpoint
  авто-discovery). Убедиться, что файлы не попадут в коммиты проекта
  (gitignore или осознанное решение — зафиксировать).
- Открыть `Random.sln` в Rider; smoke `rider_nav.py --project
  <Random> usages <символ> --count`.
- PATH-shim для ACP-сессий: только `roslyn-nav` из бэкендов.
- Smoke `codenav_cli.py --backend roslyn-nav --project <Random>
  symbol <реальный символ>` — первый запрос = cold-start, замерить
  отдельно и записать (может быть минуты на 179 проектах).
- Проверить acp-bench на Random (адаптация путей от ZooWorld);
  fallback — ручные ACP-сессии. Зафиксировать выбранный драйвер.
- AC: `detect`/`symbol` через wrapper отвечает; `rider_nav.py` отвечает;
  `git status` Random чист до тестовых правок.

### T02. Этап A — навигационные запросы

- Набор 10–12 вопросов и ground truth зафиксировать в RESULTS до
  прогонов (roslyn-nav filtered + grep-спотчеки).
- Прогоны по режимам `grep`/`codenav`/`rider`/`rider+codenav`/
  `unity-cli`, одинаковый промпт; метрики по SPEC.
- AC: таблица режимов × метрик заполнена; correctness каждого ответа
  сверен с ground truth; cold-start отделён; unity-cli-режим
  зафиксирован как ожидаемо бесполезный для symbol-навигации.

### T03. Этап B — задача-правка

- Одна фиксированная задача (rename по символу из этапа A); те же
  режимы; метрики + correctness (0 остатков; сборка — build в Rider,
  `dotnet build` filtered sln как альтернатива с оговоркой SPEC).
- Откат всех изменений Random (`git checkout`/`git clean`), проверить
  `git status` чистым — AC-гейт.
- AC: RESULTS дополнен этапом B; дерево Random чистое.

### T04. Отчёт и решение

- `RESULTS.md`: сводка, версии, ссылки на логи/артефакты;
  `audit.py validate` 0 errors; workflow-log.
- Вывод по критериям SPEC; решение о merge `tools-codenav` —
  пользователь (может пересмотреть вердикт T03).
