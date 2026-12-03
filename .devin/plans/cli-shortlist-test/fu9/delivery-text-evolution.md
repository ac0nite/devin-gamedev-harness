# FU9 materials — эволюция текста доставки shortlist по кандидатам

Вербатим-выдержки трёх точек доставки на четырёх кандидатах. Извлечено через
`git show <commit>:<path>` из основной рабочей копии. Кандидаты:

- `06b6be430b51feb61d866023f510f8675324c712` — точка V-new серий FU3/FU4
  (**T1 = cli-shortlist 3/3**);
- `eb80f403abaaeb5e788ea2ab1d0cebccd52943d1` — FU5/V-new2 (T1 = eval 3/3);
- `fbecda550072890a94fe837965e6aeee1604a686` — FU7/V-new3 (T1 = eval 3/3);
- `70c3288262ab90fa74725cbaef828b44816a7e0a` — FU8 (T1 = cli-shortlist 1/3).

Между FU4 и FU6 вся разница в измеряемом объекте — эти текстовые правки
(серия FU5 «Уточнить границу применения шортлиста CLI»); prompts, fixture,
runner, модель и стенд не менялись.

## 1. Description скилла unity-cli-live-workflow (always-on контекст — виден до выбора инструмента)

### 06b6be4 (FU3/FU4) — единственный с императивом открыть файл

```
Использовать при любом `unity command` с живым Editor: статус, перекомпиляция, тесты, eval,
скриншоты, диагностика Pipeline listener. Сцены правятся через `unity command`, не патчем YAML;
batch — только если Editor нельзя оставить открытым. Перед `script eval` для чтения/поиска проверь
[cli-command-shortlist.md](../unity-cli/references/cli-command-shortlist.md).
```

### eb80f40 (FU5/FU6)

```
Использовать при любом `unity command` с живым Editor: статусы, тесты, eval, скриншоты,
диагностика listener. Сцены править через `unity command`, не YAML; batch — если Editor нельзя
оставить. Для чтения/поиска предпочитать прямую команду или короткий batch; read-only `script eval`
допустим для вычислимой инспекции, фильтрации, сравнения или агрегации без готовой команды. Не
строить длинную цепочку ради отказа от eval. [Карта покрытых команд](../unity-cli/references/cli-command-shortlist.md).
```

### fbecda5 (FU7)

```
Использовать при любом `unity command` с живым Editor: статусы, тесты, eval, скриншоты,
диагностика listener. Сцены — через `unity command`, не YAML; batch — если Editor нельзя оставить.
Для чтения/поиска проверь, даёт ли готовая команда или короткий batch прямой ответ;
если да — предпочти его. Read-only `script eval` допустим, если команда/batch не дают нужный ответ.
Не строить длинную цепочку ради отказа от eval. [Карта команд](../unity-cli/references/cli-command-shortlist.md).
```

### 70c3288 (FU8)

```
Использовать при `unity command` с живым Editor: статус, тесты, eval, скриншоты.
Сцены — через CLI, не YAML; batch — если Editor надо закрыть. Для read/search-интента
из shortlist сначала выполни указанную команду/короткий batch, если он возвращает ответ;
не начинай с eval для того же чтения. Eval допустим при неполном ответе или для
вычислений, фильтрации и агрегации. Не строй длинную CLI-цепочку ради отказа от eval.
[Карта команд](../unity-cli/references/cli-command-shortlist.md).
```

### Что изменилось концептуально

| Версия | Императив «открой файл до выбора» | Хвостовая ссылка | Лазейка eval |
|---|---|---|---|
| FU3 | **да — «проверь [файл]» с прямой ссылкой** | сама инструкция и есть ссылка | «eval для того, что не покрыто» |
| FU5 | нет — политика предпочтения без действия | «Карта покрытых команд» (описательно) | «вычислимая инспекция, фильтрация, сравнение, агрегация» |
| FU7 | частично — «проверь, даёт ли команда ответ», но не сказано ГДЕ проверять | «Карта команд» (описательно) | «если команда/batch не дают нужный ответ» |
| FU8 | нет — «для интента из shortlist…» (циклично: покрытие неизвестно без открытия) | «Карта команд» (описательно) | «неполный ответ, вычисления, фильтрация, агрегация» |

## 2. Blockquote-гейт в теле unity-cli-live-workflow (виден после вызова скилла)

### 06b6be4 (FU3/FU4) — хук-вопрос в момент намерения

```
> **About to write `script eval` C# just to read or find something** (a ScriptableObject's fields,
> GameObjects, a component's properties, assets)? Dedicated commands do it without compile errors:
> [cli-command-shortlist.md](../unity-cli/references/cli-command-shortlist.md) — intent → command map with
> verified syntax and pitfalls, incl. `job batch` for dependent steps.
```

### eb80f40 (FU5/FU6)

```
> **Choosing a read/search path?** Use the shortlist as a coverage map: prefer a ready command or
> short batch when it directly returns the answer. Read-only eval remains valid for computed
> inspection, filtering, comparison or aggregation over live objects when no command returns it.
> Avoid a long chain built only to avoid eval; a short, direct chain is fine.
> [cli-command-shortlist.md](../unity-cli/references/cli-command-shortlist.md) lists covered intents,
> verified syntax and pitfalls, including `job batch` for dependent steps.
```

### fbecda5 (FU7)

```
> **Choosing a read/search path?** First check whether a ready command or short batch directly returns
> the requested answer; if so, prefer it. Read-only eval remains valid for computed inspection,
> filtering, comparison or aggregation over live objects when neither returns the needed answer.
> Avoid a long chain built only to avoid eval; a short, direct chain is fine.
> [cli-command-shortlist.md](../unity-cli/references/cli-command-shortlist.md) lists covered intents,
> verified syntax and pitfalls, including `job batch` for dependent steps.
```

### 70c3288 (FU8)

```
> **Command-first gate for reads/searches:** Match the intent to the shortlist before writing eval.
> If its command or a short batch returns the requested data, run that path first; do not start with
> eval as an equivalent shortcut. Use read-only eval if the command result is incomplete or the
> request requires computation, filtering, comparison or aggregation. Avoid long command chains.
> [cli-command-shortlist.md](../unity-cli/references/cli-command-shortlist.md) lists covered intents,
> verified syntax and pitfalls, including `job batch` for dependent steps.
```

Замечание: хук FU3 называет точный случай T1 («a ScriptableObject's fields»)
и формулирован вопросом в момент намерения («About to write eval…?»);
поздние версии — абстрактные инструкции, требующие уже знать, что такое
shortlist и покрыт ли интент.

## 3. Intro самого cli-command-shortlist.md (виден только после открытия)

FU3: «# CLI command shortlist — **use these instead of throwaway C#** …
`script eval` is for what no command covers.»
FU5–FU8: «# CLI command shortlist — map of ready-made commands … This
shortlist is not a ban on eval.» + расширенные лазейки.

Важно: intro влияет на выбор только ПОСЛЕ открытия. Раз в данных
«открыл → выбрал команду» выполняется 4/4 даже на смягчённых текстах,
intro-лазейки на T1 не являются активным механизмом — проверить это
утверждение на контрпримерах в фазе A.

## Причина смягчения FU5 (не забывать при синтезе B1)

Смягчение было осознанным фиксом перекоса H4: на жёсткой формулировке FU3/FU4
агенты на T4 строили длинные CLI-цепочки вместо легитимного eval. Поэтому
probe B1 в FU9 — не откат к формулировке FU3, а синтез: вернуть императив
открытия файла и хук момента намерения, сохранив оговорки о легитимности
read-only eval.
