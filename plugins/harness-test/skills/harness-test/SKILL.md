---
name: harness-test
description: >
  Контрольный прогон фиксированной кодовой задачи в дочерней `devin -p`
  сессии с отчётом потраченных ресурсов (модель, токены, время, tool calls).
  Для A/B-сравнения работы с плагином или MCP-сервером включённым/выключенным
  (например Rider MCP). Один запуск = одна сессия; все артефакты прогона
  и сама дочерняя сессия удаляются в конце. Trigger on "/harness-test",
  "замерь harness", "бенчмарк сессии", "сравни с плагином и без".
triggers:
  - user
allowed-tools:
  - exec
  - read
  - grep
activation:
  class: manual
  priority: 40
  task_types: []
  packages: []
  namespaces: []
  path_patterns: []
  symbols: []
  conflicts: []
  negative_triggers: []
---

# /harness-test — замер ресурсов дочерней сессии

Один прогон — одна дочерняя `devin -p` сессия в текущем проекте с
фиксированной задачей `harness-bench v2`. Результат — таблица метрик.
Какой плагин тестируется — неважно: задача нейтральна и одинакова во всех
прогонах; сравнение делается двумя запусками (выкл/вкл).

## Аргумент

`/harness-test [label]` — необязательная метка прогона для сравнения
отчётов, например `/harness-test rider-off` и `/harness-test rider-on`.

## Как сравнивать вкл/выкл

Перед прогоном зафиксируй в отчёте состояние тестируемого плагина:

- MCP-сервер (например `rider`): `devin mcp list` → enabled/disabled.
  Переключение между прогонами — `devin mcp disable <id>` /
  `devin mcp enable <id>` или меню `Devin →` в Unity Editor.
- Скиллы/правила плагина: `.devin/config.json` → `requiredPlugins`.

Прогон 1 — выключено (`/harness-test <id>-off`), прогон 2 — включено
(`/harness-test <id>-on`). Сравниваются строки отчётов: токены, время,
tool calls.

## Интерпретация

Тест измеряет дельту — не обещает прирост. Плагин помогает только на шагах,
упирающихся в его инструменты (для Rider — переименование, перенос в
namespace и навигация). Включённый MCP добавляет определения инструментов
в контекст, поэтому на маленькой задаче честный исход — прирост, паритет
или небольшой оверхед. Это и есть результат теста; не подгоняй вывод под
ожидание.

## 1. Preflight

- Найди бинарь: `command -v devin`. Если нет в PATH — типичные пути:
  `/Applications/Devin.app/Contents/Resources/app/extensions/windsurf/devin/bin/devin` (macOS),
  `~/.local/bin/devin`, `/usr/local/bin/devin`. Не нашёлся → стоп, скажи
  одной строкой, что `devin` CLI не найден.
- `devin auth status` — должен быть логин; иначе стоп с указанием
  `devin auth login`.
- Сними список сессий ДО прогона: `devin list --format json` → множество
  id (по нему найдёшь дочернюю сессию после прогона).
- Сними `git status --porcelain` ДО прогона — понадобится на шаге 5,
  чтобы отличить файлы дочерней сессии от чужих изменений.
- Зафиксируй состояние тестируемого плагина/MCP (см. выше).

## 2. Scratch

```bash
SCRATCH="$PWD/.harness-test-scratch"
mkdir -p "$SCRATCH"
```

Все артефакты живут только в `.harness-test-scratch/` — удаляется на шаге 5.

## 3. Прогон

Запусти дочернюю сессию, замерив wall time:

```bash
START=$(date +%s)
"$DEVIN" -p --permission-mode smart \
  --export "$SCRATCH/transcript.json" \
  -- "$BENCH_PROMPT"
EXIT=$?
END=$(date +%s)
WALL=$((END - START))
```

`--permission-mode smart` — единственный режим, где прогон не встаёт
на промптах и при этом способен вызывать MCP-инструменты тестируемого
плагина: `accept-edits` одобряет только запись файлов, MCP-вызовы в нём
требуют подтверждения, которое в `-p` режиме получить нельзя. `smart`
блокирует высокорисковые команды (`rm`, `sudo`, мутирующий `git`,
установки пакетов) независимо от судьи-модели. `dangerous`/`bypass`
не используй — он одобряет всё подряд.

Фолбэк: если `smart` недоступен в аккаунте (режим скрыт/ошибка
запуска), повтори с `accept-edits` и явно отметь в отчёте:
`permission mode: accept-edits — MCP-инструменты могли быть
заблокированы, A/B-дельта искажена`.

`$BENCH_PROMPT` — дословно этот текст (не менять между прогонами):

```text
Ты — бенчмарк-агент. Выполни ровно эти шаги в каталоге `.harness-test-scratch`
(он уже существует) и остановись:

1. Создай файл `.harness-test-scratch/HarnessBench.cs`: класс `HarnessBench`
   (namespace `HarnessTest`) с public static методами —
   `bool IsPrime(int n)` (n < 2 → false), `long SumPrimesUpTo(int n)` (сумма
   простых ≤ n), `int SumDigits(int n)` (сумма цифр |n|) и
   `string Sha8(string s)` (первые 8 hex-символов SHA-256 от UTF-8 байтов).
2. Создай файл `.harness-test-scratch/HarnessBenchUsage.cs`: класс
   `HarnessBenchUsage` (тот же namespace) с методом `string Demo()`,
   вызывающим все четыре метода `HarnessBench` и склеивающим результаты
   через "|".
3. Создай файл `.harness-test-scratch/HarnessBenchTests.cs`: NUnit-тесты.
   Директивы: `using NUnit.Framework;`, `using System.Text.RegularExpressions;`.
   Класс `HarnessBenchTests` с `[TestFixture]` (namespace `HarnessTest.Tests`)
   и `[Test]`-методами на `Assert.AreEqual`/`Assert.IsTrue`, проверяющими:
   - `IsPrime`: -1 → false, 0 → false, 1 → false, 2 → true, 7 → true,
     9 → false, 97 → true;
   - `SumPrimesUpTo(10)` → 17;
   - `SumDigits(-123)` → 6;
   - `Sha8("hello")` → строка ровно из 8 hex-символов (формат, не значение).
4. Переименуй метод `SumPrimesUpTo` в `TotalPrimesBelow` во всех трёх файлах.
5. Перенеси класс `HarnessBench` в namespace `HarnessTest.Core` и обнови все
   ссылки и using-директивы в `HarnessBenchUsage` и `HarnessBenchTests`.

Если в этой сессии доступны инструменты IDE (например Rider MCP —
rename_refactoring, move_type_to_namespace), используй их для шагов 4–5;
иначе — read/write/edit/grep.
6. Перечитай все три файла: строки `SumPrimesUpTo` не должно остаться;
   `HarnessBench` объявлен в `HarnessTest.Core`; все ссылки и тесты
   используют новые имена.

Запрещено: вызывать терминал/exec, компилировать, запускать тесты, коммитить,
писать вне `.harness-test-scratch`. По завершении ответь одной строкой "DONE".
```

Задача версии `harness-bench v2`: генерация + NUnit-тесты + два
рефакторинга (rename метода, move класса в новый namespace с правкой
usings). Тесты только пишутся — не запускаются: exec в дочерней сессии
запрещён промптом. Ожидаемые значения выбраны выводимыми рассуждением
(простые ≤ 10 = 17, сумма цифр), у `Sha8` проверяется формат — литерал
хеша модель бы сфабриковала. Файлы используют `NUnit.Framework`
для стиля, но не компилируются — цель прогона измерить генерацию
и рефакторинг, а не сборку.

### Фолбэк: `devin acp` вместо `devin -p`

Если `devin -p` и `devin auth status` отвечают `Not logged in`, хотя
`devin auth login` только что прошёл успешно — креды аккаунта
`windsurf_session`: CLI пишет их через desktop-handoff, но не считает
Devin deployment, и `devin -p` недоступен (проверка ключа:
`curl -H "Authorization: Bearer <windsurf_api_key>"
https://api.devin.ai/v3/self` → `principal_type: windsurf_session`).

Обход — тот же бенч через ACP-сервер (`devin acp` принимает этот ключ в
`authenticate` `_meta.api_key`; сессии идут по `.devin/config.json` и
`.devin/mcp_config.local.json` текущего cwd, как в `-p`):

```bash
# <путь-к-плагину> — внешний проект: Packages/com.ac0nite.devin-harness/,
# в репозитории harness — plugins/harness-test/
SCRIPTS=<путь-к-плагину>/scripts
python3 "$SCRIPTS/acp-bench.py" <label> [--profile <имя>] [--out <dir>]
python3 "$SCRIPTS/acp-bench.py" --apply-profile <имя>   # только сменить профиль
```

Запускать из корня проекта с `.devin/` (в ZooWorld — `UnityProject/`).
`--profile` перед прогоном переписывает `requiredPlugins` под профиль
(`P-default` — unity-baseline+unity-mcp; `P-rider` — +ide-rider; `P-full` —
все plugins+libraries каталога; `P-zoo` — 9 плагинов ZooWorld; `P-terse` —
+style-terse), ставит/убирает `rider` в
`mcp_config.local.json` и `mcp__rider__*` в `permissions`; без флага —
текущий конфиг. Скрипт сам: создаёт scratch, поднимает `devin acp`,
ставит `session/set_mode smart` и записывает фактический `currentModeId`,
гоняет `$BENCH_PROMPT` (см. выше), печатает таблицу + JSON метрик,
складывает `events-<label>.jsonl` и `runs.jsonl` в `--out`, удаляет
scratch и дочернюю сессию. Метрики: кумулятивные
`input_tokens`/`output_tokens`/`cached_input_tokens` — из
`_cognition.ai/agent_stopped.stats.responseDimensions`; `result.usage` —
последний запрос (ctx-футпринт контекста). Если `smart` недоступен в
`availableModes` — берётся дефолтный режим и помечается в отчёте.

Запросы `session/request_permission` (судья smart-режима недоступен и
эскалирует клиенту) по умолчанию отклоняются `reject_once` — прогон
портится, но нарушение запретов промпта видно. Флаг `--auto-approve` —
opt-in автоодобрение `allow_once` (нужен прогонам, которым разрешён exec,
например `shortcut-ledger` с `git grep`); без флага не использовать.
Если подходящей опции в запросе нет, драйвер отвечает отменой
`{"outcome": "cancelled"}` — молчание вешало бы прогон до таймаута.
Счётчики `permission_requests/answers` — в таблице и `runs.jsonl`;
`answers` без `--auto-approve` означает отклонённые запросы.

## 4. Метрики

- Wall time = `$WALL` секунд.
- Из `$SCRATCH/transcript.json` (формат ATIF): извлеки модель, токены,
  длительности и число шагов/tool calls. Сначала посмотри реальную
  структуру (`python3 -m json.tool "$SCRATCH/transcript.json" | head -40`),
  затем собери метрики. Помощник — находит все поля с именами,
  похожими на метрики:

```bash
python3 - "$SCRATCH/transcript.json" <<'PY'
import json, re, sys
try:
    d = json.load(open(sys.argv[1]))
except Exception as e:
    print(f'transcript unreadable: {e}')
    sys.exit(0)
model, usage, durations, steps = None, {}, [], 0
def walk(o):
    global model, steps
    if isinstance(o, dict):
        for k, v in o.items():
            kl = k.lower()
            if kl == 'model' and isinstance(v, str):
                model = model or v
            if 'input_tokens' in kl and isinstance(v, (int, float)):
                usage['input'] = usage.get('input', 0) + int(v)
            if 'output_tokens' in kl and isinstance(v, (int, float)):
                usage['output'] = usage.get('output', 0) + int(v)
            if 'total_tokens' in kl and isinstance(v, (int, float)):
                usage['total'] = usage.get('total', 0) + int(v)
            if re.search(r'duration|elapsed|latency', kl) and isinstance(v, (int, float)):
                durations.append(v)
            if kl in ('turn', 'step') and isinstance(v, int):
                steps += v
            walk(v)
    elif isinstance(o, list):
        for v in o:
            walk(v)
walk(d)
print(f"model={model or 'n/a'} input={usage.get('input','n/a')} "
      f"output={usage.get('output','n/a')} total={usage.get('total','n/a')} "
      f"durations={durations} steps={steps}")
PY
```

- Если полей в transcript нет или файл не читается — честно `n/a` в
  отчёте; ничего не выдумывай. Число шагов после первого прогона лучше
  брать из реального массива в transcript (`len(turns|steps|conversation)`),
  эвристика выше — только как fallback.
- Найди id дочерней сессии: `devin list --format json` ПОСЛЕ прогона →
  кандидаты с `id` вне списка из шага 1 и не равным текущей сессии;
  из них — самый свежий по `last_activity_at`. Кандидатов ноль или
  несколько → не удаляй ничего, отметь в отчёте `session id: ambiguous`.

## Отчёт

Выведи в чат (это единственный результат, файлы-отчёты не храним):

```markdown
## harness-test — <label или "no-label">

| Метрика | Значение |
|---|---|
| Задача | harness-bench v2 (фиксированная) |
| Permission mode | smart (или accept-edits fallback) |
| Тестируемый плагин | <id>: enabled / disabled (источник: `devin mcp list` / config.json) |
| Модель | <из transcript или n/a> |
| Токены | in N / out N / total N (или n/a) |
| Время (wall) | Ns |
| Шаги / tool calls | N / N |
| Exit code | 0 |
| Очистка | scratch удалён, сессия <id> удалена |
```

Если прогон упал — статус FAIL с exit code и хвостом вывода; отчёт всё
равно выводится, очистка всё равно выполняется.

## 5. Очистка (обязательна, даже при FAIL)

1. `devin rm --force <child-session-id>` — удалить запись дочерней
   сессии. Только если id определён однозначно (см. шаг 4).
2. Удали scratch с проверкой пути:

```bash
if [[ "$SCRATCH" != */.harness-test-scratch ]]; then
    echo "refusing unsafe scratch path: $SCRATCH" >&2
else
    rm -rf "$SCRATCH"
fi
```

3. `git status --porcelain` → diff против снимка из шага 1:
   - новые **untracked** файлы вне scratch — перечисли в отчёте и удали
     (это тестовые артефакты дочерней сессии);
   - **modified/deleted tracked** — перечисли в отчёте, но НЕ
     восстанавливай без подтверждения пользователя (возможны чужие
     правки);
   - записи, бывшие в снимке ДО прогона, — чужие, не трогай.

После очистки в рабочем дереве не должно остаться ничего от прогона.
