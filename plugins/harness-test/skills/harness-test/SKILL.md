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
  - write
  - grep
  - glob
---

# /harness-test — замер ресурсов дочерней сессии

Один прогон — одна дочерняя `devin -p` сессия в текущем проекте с
фиксированной задачей `harness-bench v1`. Результат — таблица метрик.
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
упирающихся в его инструменты (для Rider — переименование и навигация).
Включённый MCP добавляет определения инструментов в контекст, поэтому на
маленькой задаче честный исход — прирост, паритет или небольшой оверхед.
Это и есть результат теста; не подгоняй вывод под ожидание.

## 1. Preflight

- Найди бинарь: `command -v devin`. Если нет в PATH — типичные пути:
  `/Applications/Devin.app/Contents/Resources/app/extensions/windsurf/devin/bin/devin` (macOS),
  `~/.local/bin/devin`, `/usr/local/bin/devin`. Не нашёлся → стоп, скажи
  одной строкой, что `devin` CLI не найден.
- `devin auth status` — должен быть логин; иначе стоп с указанием
  `devin auth login`.
- Сними список сессий ДО прогона: `devin list --format json` → множество
  id (по нему найдёшь дочернюю сессию после прогона).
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
"$DEVIN" -p --permission-mode accept-edits \
  --export "$SCRATCH/transcript.json" \
  -- "$BENCH_PROMPT"
EXIT=$?
END=$(date +%s)
WALL=$((END - START))
```

`$BENCH_PROMPT` — дословно этот текст (не менять между прогонами):

```text
Ты — бенчмарк-агент. Выполни ровно эти шаги в каталоге `.harness-test-scratch`
(он уже существует) и остановись:

1. Создай файл `.harness-test-scratch/HarnessBench.cs`: класс `HarnessBench`
   (namespace `HarnessTest`) с тремя public static методами —
   `bool IsPrime(int n)`, `long SumPrimesUpTo(int n)` и `string Sha8(string s)`
   (первые 8 hex-символов SHA-256 от UTF-8 байтов строки).
2. Создай файл `.harness-test-scratch/HarnessBenchUsage.cs`: класс
   `HarnessBenchUsage` (тот же namespace) с методом `string Demo()`,
   вызывающим все три метода `HarnessBench` и склеивающим результаты через "|".
3. Переименуй метод `SumPrimesUpTo` в `TotalPrimesBelow` во всех файлах
   каталога.
4. Перечитай оба файла и убедись, что строки `SumPrimesUpTo` больше нет.

Запрещено: вызывать терминал/exec, компилировать, запускать тесты, коммитить,
писать вне `.harness-test-scratch`. По завершении ответь одной строкой "DONE".
```

`--permission-mode accept-edits` автоматически одобряет запись файлов —
прогон не встаёт на промптах. Не используй `dangerous`: задача и так
ограничена scratch-каталогом.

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
d = json.load(open(sys.argv[1]))
found = {}
def walk(o, path=''):
    if isinstance(o, dict):
        for k, v in o.items():
            p = f'{path}.{k}' if path else k
            if re.search(r'token|usage|model|duration|elapsed|cost|credit|acu|latency|turn', k, re.I):
                found[p] = v
            walk(v, p)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            walk(v, f'{path}[{i}]')
walk(d)
for k, v in found.items():
    print(f'{k} = {v}')
PY
```

- Если полей в transcript нет — честно `n/a` в отчёте; ничего не выдумывай.
- Найди id дочерней сессии: `devin list --format json` ПОСЛЕ прогона,
  diff против списка из шага 1 → новый id.

## Отчёт

Выведи в чат (это единственный результат, файлы-отчёты не храним):

```markdown
## harness-test — <label или "no-label">

| Метрика | Значение |
|---|---|
| Задача | harness-bench v1 (фиксированная) |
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

1. `devin rm --force <child-session-id>` — удалить запись дочерней сессии.
2. `rm -rf "$SCRATCH"` — transcript и созданные .cs-файлы.
3. `git status --porcelain` — если дочерняя сессия оставила файлы вне
   scratch, перечисли их в отчёте и удали (это тестовые артефакты).
   Чужие изменения не трогай.

После очистки в рабочем дереве не должно остаться ничего от прогона.
