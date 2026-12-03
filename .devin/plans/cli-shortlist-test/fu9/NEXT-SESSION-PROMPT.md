# Промпт для следующей сессии — FU9

Текст ниже — готовый промпт. Скопировать целиком в новую сессию.

---

Работаем по FU9 в `.devin/plans/cli-shortlist-test/PLAN.md` репозитория
`/Users/andrey.sachuk/!/devin-gamedev-harness-project` (ветка
`feature/cli-shortlist-guidance`).

Сначала прочитай корневой AGENTS.md, `plugins/unity-baseline/AGENTS.md`,
PLAN.md (секция FU9) и все материалы `.devin/plans/cli-shortlist-test/fu9/`:
README.md, t1-runs-index.md, delivery-text-evolution.md. Проверь ветку и
git status; любые незакоммиченные изменения пользователя сохрани, ничего не
откатывай.

Контекст задачи: на задаче T1 (t1-live-so, чтение live serialized-поля
SO-ассета) после wording-правки FU5 агенты стабильно выбирают read-only
`script eval` вместо покрывающей команды `component get_fields` — FU6 0/3,
FU7 0/3, FU8 1/3 `cli-shortlist`, тогда как на точке FU3/FU4 было 3/3.
Материалы содержат предварительное наблюдение: выбор коррелирует не с
формулировкой гейта напрямую, а с тем, открыл ли агент reference
`cli-command-shortlist.md` до первого live-read (4/4 «открыл → команда»,
11/11 «не открыл → eval»), а открытие отслеживает наличие императива
«проверь [файл]» в always-on description. Это гипотеза, а не вывод —
твоя работа начинается с её проверки.

Фаза A (без новых сессий, только разбор существующих events-логов в
`/Users/andrey.sachuk/BattleCity/Logs/cli-shortlist/`):

1. Полный разбор всех 15 траекторий T1 (fu3-t1-vnew-1..3, fu3-t1-vold-1..3,
   fu6-t1-vnew2-1..3, fu7-t1-vnew3-1..3, fu8-cli-t1-1..3) через
   `fu9/extract-t1-trajectory.py`: для каждого прогона зафиксируй момент
   открытия shortlist относительно первого live-read (по таймстампам
   `_meta`, не только по порядку), цитату решения о выборе инструмента,
   упоминание лазеек (filtering/computation/aggregation).
2. Поиск контрпримеров гипотезе во всех T2/T3 прогонах FU3–FU8: случаи
   «shortlist открыт, но выбран eval» или «не открыт, но выбрана команда».
   Первым разбери fu7-t2-vnew3-1 (открывал shortlist через grep и выбрал
   eval — установи, что он искал и почему не применил). Контрпримеры
   ослабляют H-mediator и сдвигают разбор к H-loophole.
3. Отдельно разбери fu6-t1-vnew2-1 — единственный прогон вообще без вызова
   скилла unity-cli-live-workflow.
4. Запиши в RESULTS.md таблицу «прогон → открытие/выбор/цитата» и вердикт
   по гипотезам H-mediator / H-imperative / H-loophole / H-prior из PLAN.md.
   Старые результаты не переписывай.

Фаза B1 — только после фазы A и только если H-imperative остаётся рабочей:

1. Сначала запиши в RESULTS.md точное предложение формулировки, потом правь.
   Это синтез, не откат к FU3: вернуть императив открытия файла с прямой
   ссылкой в description и/или хук момента намерения в гейт, сохранив
   оговорки о легитимности read-only eval (причина смягчения FU5 — перекос
   H4 на T4, см. delivery-text-evolution.md). Description
   `unity-cli-live-workflow` ≤500 символов (проверка budget).
2. Прогони `python3 scripts/audit.py validate` и budget; коммить только при
   успехе, сообщение на русском без трейлеров, `package.json` не менять.
   Переведи V-new worktree `/Users/andrey.sachuk/!/devin-gamedev-harness-v-new`
   на новый candidate через `git checkout --detach <commit>` только если он
   чист; проверь hash, symlink и local-пути BattleCity, marker shortlist,
   missing plugin paths = 0. V-old не трогай.
3. Предусловия стенда как в FU8: Unity CLI 1.1.0, Editor BattleCity ready,
   активная LevelEditor без dirty, pipeline 1.0.1, Unity и Rider MCP
   выключены, модель SWE-2 High, permission smart, runner — внешний
   `plugins/harness-test/scripts/acp-bench.py` с `--auto-approve`, запуск из
   `/Users/andrey.sachuk/BattleCity`, вывод в `Logs/cli-shortlist`.
4. Серия строго последовательно: T1×3 с метками `fu9-t1-1..3` (setup перед
   каждым, обязательные reset+status после каждого по FIXTURE-live-so.md,
   включая сорванные), затем T4×3 с метками `fu9-t4-1..3` без fixture как
   контроль перекоса H4. Промпты `t1-live-so.txt` и `t4-control-eval.txt`
   не менять.
5. Правила решения из PLAN.md: открытие ≥2/3 и cli-shortlist ≥2/3 на T1 при
   недеградированном T4 — принять формулировку и пересмотреть H1; открытие
   восстановилось, но выбор eval — механизм ниже по цепочке; открытие не
   восстановилось — фиксировать H-prior, текстовый канал исчерпан, никаких
   дальнейших wording-итераций.

После серии обнови RESULTS.md (таблица T06, correctness, открытие reference,
сравнение с историей без правки старых результатов) и статус FU9 в PLAN.md.
Проверь Unity/сцену/fixture, восстанови всё, что менял. Перед финальным
коммитом — `python3 scripts/audit.py validate`; коммить только при успехе.
