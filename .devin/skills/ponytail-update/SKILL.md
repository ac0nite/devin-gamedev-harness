---
name: ponytail-update
description: Дрейф-аудит adopted-контента style-lean (и формата review-gate) против upstream DietrichGebert/ponytail с точечной синхронизацией. Репо-локальный инструмент мейнтейнера; запускать при релизе ponytail или вручную.
argument-hint: "[тег upstream — по умолчанию последний стабильный] [--apply]"
---

# /ponytail-update — синхронизация с upstream ponytail

Задача: проверить дрейф adopted-контента (`plugins/style-lean/`, правки
L6 в `plugins/process-verify/`) против свежего upstream
`DietrichGebert/ponytail` и применить точечные обновления.

## Пин и эталоны

- Текущий пин — в `plugins/style-lean/SOURCE.md` (тег + SHA).
- Последний стабильный релиз:
  ```bash
  git ls-remote --tags --refs https://github.com/DietrichGebert/ponytail \
    | sed 's#^.*refs/tags/##' \
    | grep -E '^v?[0-9]+\.[0-9]+\.[0-9]+$' \
    | sort -V | tail -1
  ```
  Аргумент команды переопределяет целевой тег. При сетевой ошибке —
  сообщить и остановиться, не применять правок.
- Если пин == целевой тег — отчёт «дрейфа нет», стоп.
- SHA целевого тега зафиксировать из того же `ls-remote` (перед
  отсечением `refs/tags/`). Эталонные файлы upstream тянуть по тегу.
  Основной способ — shallow clone во временную папку (`git clone
  --depth 1 --branch <tag> https://github.com/DietrichGebert/ponytail`,
  удалить после); сразу после clone сверить `git rev-parse HEAD` с
  зафиксированным SHA — расхождение значит форс-пуш тега между
  `ls-remote` и скачиванием: остановиться и сообщить. Этот же SHA
  записывать в пин `SOURCE.md`. Fallback —
  raw.githubusercontent.com (по SHA, не по тегу), если clone недоступен:
  - `skills/ponytail/SKILL.md` — лесенка, never-cut, shortcut-конвенция,
    прозрачность пропусков;
  - `skills/ponytail-debt/SKILL.md` — ledger-механика;
  - `skills/ponytail-review/SKILL.md`, `skills/ponytail-audit/SKILL.md` —
    дисциплина находок;
  - `AGENTS.md` — каноническая копия рулесета (diff с SKILL.md покажет,
    что upstream считает ядром);
  - релизные заметки (`gh release view <tag>` или GitHub API) — контекст,
    зачем менялось правило; если недоступны — не блокировать аудит.
- Локальный контракт адаптации — `.devin/plans/style-lean/SPEC.md`
  (разделы «Что берём» L1–L8 и «Что НЕ берём»). SPEC — эталон маппинга,
  не переписывать под upstream.

## Маппинг upstream → local

| Upstream | Локально |
|---|---|
| `skills/ponytail/SKILL.md` (лесенка, завершённость, bug-fix, shortcut-конвенция, прозрачность, never-cut) | `plugins/style-lean/AGENTS.md` |
| `skills/ponytail-debt/SKILL.md` | `plugins/style-lean/skills/shortcut-ledger/SKILL.md` |
| `skills/ponytail-review`, `skills/ponytail-audit` (формат находок) | `plugins/process-verify/skills/review-gate/SKILL.md`, `plugins/process-verify/agents/reviewer.md` |
| `skills/ponytail-gain/SKILL.md` | skip — маркетинговые числа и gain-отчёты |
| `skills/ponytail-help/SKILL.md` | skip — справка по upstream-командам |

## Процедура

1. Скачать эталонные файлы целевого тега и пин-тега; diff по секциям
   (не по строкам — upstream реформатирует).
2. Каждое upstream-изменение классифицировать:
   - **adopt** — правило ядра, переносится почти дословно;
   - **adapt** — переносится с Unity/harness-правкой (ступень «engine
     API», пакеты по manifest, hot-path гейт, never-cut + harness);
   - **skip** — попадает под список «Что НЕ берём» SPEC (уровни,
     mode-tracking, инжект в сабагентов, band UI, хуки, маркетинговые
     числа) или уже покрыто другим плагином (`unity-testing`,
     `process-story`, `process-verify`).
3. Отчёт ДО правок, таблица: секция upstream | суть изменения |
   adopt/adapt/skip | локальный файл | конкретная правка.
   Skip-строки — с причиной одним словом.
4. Показать отчёт пользователю. Применять adopt/adapt сразу — только
   если в prompt есть `--apply` (или слова «примени»/«обнови») и нет
   неразрешённых конфликтов; иначе остановиться на отчёте.
5. После правок: обновить `SOURCE.md` (новый пин, что взято/изменено);
   `python3 scripts/audit.py validate` — 0 errors; новые файлы — `.meta`.
6. Коммит: сообщение на русском без трейлеров; бамп `package.json`
   — по правилам текущей ветки.

## Правила переноса (фиксированные, не выдумывать на ходу)

- Тексты — на русском, стиль существующих плагинов; дословный перевод
  не требуется, но смысл правила не ослаблять и не расширять.
- Ступень лесенки «stdlib/platform» → «Unity/engine API + подключённые
  пакеты»; upstream-примеры на Python/JS не переносить как примеры —
  переписывать на C#/Unity или опускать.
- Hot-path гейт L1 и harness-блок never-cut (L8) — локальные усиления;
  upstream-правку, которая им противоречит, не применять — зафиксировать
  в отчёте как конфликт.
- Числа бенчмарка upstream — в отчёте можно упомянуть контекстом, в
  файлы плагина не переносить.
