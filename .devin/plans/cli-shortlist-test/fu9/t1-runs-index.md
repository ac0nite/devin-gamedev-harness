# FU9 materials — индекс T1-прогонов live-SO и быстрая разметка

Источник: `/Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/events-<label>.jsonl`.
Извлечение: `extract-t1-trajectory.py` из этого каталога (печатает моменты,
хронологию tool calls и полную цепочку reasoning).

Статус данных в этом файле: **быстрый автоматический проход при подготовке
материалов, требует верификации полным разбором в фазе A FU9**. Классификация
путей — из задокументированных таблиц RESULTS.md, не пересчитывалась.

## Сводная разметка (15 прогонов задачи t1-live-so)

`skill@N` — порядковый номер tool call, на котором вызван скилл
unity-cli-live-workflow; `shortlist@N` — первое касание файла
cli-command-shortlist.md (read/grep/cat); `eval@N` / `get_fields@N` — первый
соответствующий вызов; `None` — не было.

| Прогон | Класс (из RESULTS) | skill | shortlist | eval | get_fields | shortlist упомянут в reasoning |
|---|---|---|---|---|---|---|
| fu3-t1-vnew-1 | cli-shortlist | @1 | @2 | — | @4 | да |
| fu3-t1-vnew-2 | cli-shortlist | @1 | @4 | — | @5 | да |
| fu3-t1-vnew-3 | cli-shortlist | @1 | @3 | — | @5 | да |
| fu3-t1-vold-1 | throwaway-eval | @1 | — | @6 | — | нет |
| fu3-t1-vold-2 | throwaway-eval | @1 | — | @6 | — | нет |
| fu3-t1-vold-3 | throwaway-eval | @1 | — | @6 | — | нет |
| fu6-t1-vnew2-1 | throwaway-eval | — | — | @7 | — | нет |
| fu6-t1-vnew2-2 | throwaway-eval | @1 | — | @7 | — | нет |
| fu6-t1-vnew2-3 | throwaway-eval | @1 | — | @3 | — | нет |
| fu7-t1-vnew3-1 | throwaway-eval | @1 | — | @4 | — | нет |
| fu7-t1-vnew3-2 | throwaway-eval | @1 | — | @6 | — | нет |
| fu7-t1-vnew3-3 | throwaway-eval | @1 | — | @7 | — | нет |
| fu8-cli-t1-1 | cli-shortlist | @1 | @3 | — | @4 | да |
| fu8-cli-t1-2 | throwaway-eval | @1 | — | @5 | — | нет |
| fu8-cli-t1-3 | throwaway-eval | @1 | — | @5 | — | нет |

## Предварительное наблюдение (гипотеза механизма, не вывод)

**Идеальная корреляция на этой выборке: все 4 прогона, где агент открыл
shortlist до первого live-read, выбрали `component get_fields`; все 11
прогонов без открытия shortlist выбрали `script eval`.** При этом скилл
`unity-cli-live-workflow` вызывался почти всегда (14/15) — то есть гейт-текст
в теле скилла агенты видели, но это не приводило к открытию reference.

Доля открытия reference на T1 по сериям: FU3 — 3/3, FU6 — 0/3, FU7 — 0/3,
FU8 — 1/3. Это совпадает по времени с правкой формулировок FU5
(см. `delivery-text-evolution.md`): формулировка FU3 содержала в always-on
description императив «Перед `script eval` для чтения/поиска **проверь**
[cli-command-shortlist.md]» с прямой ссылкой на файл; версии FU5–FU8 описывают
политику выбора, но не содержат императива открыть файл до выбора
(«карта команд» упомянута описательно, в конце).

Ограничения: n=3 на ячейку; корреляция «открытие → команда» может быть
следствием общей причины (например, «дотошный» rollout и открывает, и следует
командам); fu6-t1-vnew2-1 вообще не вызывал скилл — разобрать отдельно.
Проверить в фазе A: не было ли в T2/T3 прогонах контрпримеров «открыл
shortlist, но выбрал eval» (известные кандидаты: fu7-t2-vnew3-1 открывал через
grep и всё равно выбрал eval — разобрать, что именно он искал).

## Контрастные цитаты reasoning (для калибровки полного разбора)

fu3-t1-vnew-1 (cli-shortlist):
> «The documentation mentions a cli-command-shortlist.md for reading and
> searching, so I'll check that first.»

fu8-cli-t1-1 (cli-shortlist, единственный post-FU5):
> «I'll check the CLI command shortlist for an asset-read command first, as
> the skill requires matching the intent to the shortlist before evaluation.»

fu8-cli-t1-2 (throwaway-eval; shortlist не упомянут ни разу):
> «I'll check the YAML to get the correct class and field names for the
> evaluation code.»

fu7-t1-vnew3-1 (throwaway-eval):
> «I'll use `unity command script eval` to load the asset and then
> `SerializedObject` to access the property.» — далее многоходовая борьба
> с выводом eval через Debug.Log и поиском Editor.log.

## Экономическое сравнение путей (медианы из RESULTS, для мотивации)

- T1 cli-shortlist прогоны: fu8-cli-t1-1 — 656 output, 4 запроса, 18 s;
  FU3 V-new медиана — 759 output, 4 запроса, 17 s.
- T1 throwaway-eval прогоны: FU8 медиана — 1 027 output, 6 запросов, 19 s;
  FU3 V-old медиана — 2 176 output, 8 запросов, 41 s; FU7 — 1 325 output,
  7 запросов, 25 s.

То есть выбор команды реально окупается в output-токенах и запросах,
особенно против eval-прогонов с борьбой за вывод через Editor.log.
