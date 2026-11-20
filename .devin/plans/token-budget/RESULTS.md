# Замеры: снижение расхода токенов harness

Методика — [SPEC.md](SPEC.md#методика-замера-обязательна-для-всех-задач).
Пустая ячейка = `pending`. Цифры — только из реальных прогонов.

## Окружение

| Поле | Значение |
|---|---|
| Тестовый проект | `/Users/andrey.sachuk/ZooWorldPrototype` (`UnityProject/`, Unity 6000.6.2f1) |
| Подключение harness | symlink `UnityProject/Packages/com.ac0nite.devin-harness` → рабочая копия `feature/token-budget`; пакет `Embedded`; `requiredPlugins` — `source: local` (Apply через `DevinConfigWindow.Apply` в живом Editor) |
| Версия Devin | `devin 3000.14.30825 (7954ab9c3b54)` |
| Модель | SWE-2 High (`swe-2-high`), одинаково во всех прогонах |
| Режим прав | `smart` (`session/set_mode`), одинаково во всех прогонах |
| Способ прогона | `devin acp` + authenticate (`meta.api_key`), а не `devin -p`: CLI не принимает `windsurf_session`-креды этого аккаунта («not on a Devin deployment»). Метрики — `_cognition.ai/agent_stopped` `responseDimensions` (кумулятивные input/output без кэша) и последний запрос `usage` |

Фон, не относящийся к harness: `ZooWorldPrototype/AGENTS.md` = 57 591 байт
(> 16 384) — обрезается Devin при загрузке. Не меняется, одинаков во всех
прогонах.

## Статика (`audit.py budget`)

| Точка | Коммит | P-default always-on, байт | P-rider, байт | P-full, байт | Σ description, симв. |
|---|---|---|---|---|---|
| Исходно (T02) | c174cc7 | 10 021 | 14 375 | 18 331 | 25 705 (93 описания, >500 — 11) |
| T03 | be7bdbb + правки по ревью | 2 996 | 7 350 | 11 306 | 26 053 (94 описания, >500 — 11) |

P-zoo исходно (9 плагинов ZooWorld): always-on 11 823 байт
(`unity-baseline` 10 021 + `process-story` 1 802); 59 описаний,
Σ 19 373 символа. Полный вывод: `Logs/budget-t02-head.txt`.

P-zoo после T03: always-on 4 798 байт
(`unity-baseline` 2 996 + `process-story` 1 802); 60 описаний,
Σ 19 721 символа. Полный вывод: `Logs/budget-t03-head.txt`.

## Динамика (`/harness-test`, медиана [min–max])

input/output/total — кумулятивные токены сессии без кэша
(`responseDimensions`); `ctx` — контекст последнего запроса
(`result.usage.inputTokens`, ближайший аналог «размер контекста»);
`cached` — кумулятивные cached read tokens. По 3 прогона на точку,
логи `Logs/harness-test/`, все прогоны завершились `DONE`.

| Точка | Профиль | input | output | total | время, с | tool calls |
|---|---|---|---|---|---|---|
| base | P-default | 20 788 [5 883–43 610] | 3 627 [2 991–4 379] | 24 415 [8 874–47 237] | 39 [25–41] | 13 [13–16] |
| base | P-rider | 16 108 [8 512–28 073] | 4 931 [3 299–7 502] | 21 039 [11 811–35 575] | 56 [27–72] | 22 [17–23] |
| base | P-full | 14 470 [13 045–34 095] | 7 285 [6 879–7 421] | 21 755 [19 924–40 974] | 87 [56–91] | 22 [21–23] |
| base | P-zoo | 21 088 [3 144–34 795] | 4 995 [3 877–7 286] | 26 083 [7 021–42 081] | 35 [29–68] | 13 [12–16] |
| t03 | P-default | 5 046 [4 142–21 356] | 5 672 [2 245–6 121] | 10 718 [10 263–23 601] | 35 [16–44] | 14 [13–15] |

Дополнительные метрики (медиана [min–max]):

| Точка | Профиль | ctx, токены | cached input, токены |
|---|---|---|---|
| base | P-default | 26 227 [25 928–28 209] | 132 480 [73 216–152 512] |
| base | P-rider | 34 724 [30 110–38 924] | 200 576 [196 416–401 856] |
| base | P-full | 51 259 [50 991–52 829] | 432 704 [430 272–458 432] |
| base | P-zoo | 36 876 [35 856–41 152] | 195 264 [148 800–222 976] |
| t03 | P-default | 28 363 [23 507–28 446] | 116 800 [83 584–139 584] |

Замечания к прогонам: в P-rider и P-full агент реально вызывал
`mcp__rider__rename_refactoring` для шага 4; вызовы возвращали
`ok:false`/`no_renamable_symbol` (scratch-файлы не входят в открытый
у Rider solution), но сами вызовы и их контекст засчитаны в замере.
Все 12 сессий удалены после прогонов, scratch и артефакты убраны.

T03: 3 прогона `t03-default-1..3` (P-default, rider off), все `DONE`,
сессии и scratch удалены; логи `Logs/harness-test/events-t03-*.jsonl`.
Риск-проверка стиля — отдельная сессия `t03-style` (тот же движок,
кастомный промпт: MonoBehaviour с `[SerializeField]` без подсказок по
стилю): агент вызвал скилл `unity-csharp-style` до записи файла и
выдал `_camelCase`-поля, block-scoped namespace, `{}` у одиночного
`if`, Allman-скобки, явные модификаторы — правила из скилла
подгружаются при записи `.cs`.

## Сверка правил (R1)

### T03 (`Logs/claims-t03.txt` против `Logs/claims-base.txt`)

Убранные из `unity-baseline/AGENTS.md` claim'ы — где живут теперь
(скиллы указаны те, на которые ядро ссылается):

| Claim (строка base) | Теперь |
|---|---|
| «Всегда сначала `unity status`…» (:16) | ядро, укорочено; детали — `unity-cli-live-workflow` |
| «`readonly` на полях…» (:61) | `unity-csharp-style` дословно |
| «Одиночные вложенные операторы — всегда в `{}`» (:79) | `unity-csharp-style` дословно |
| «Не использовать `[FormerlySerializedAs]`…» (:91) | `unity-csharp-style` дословно |
| «`ThrowIfNull` не использовать…» (:94) | `unity-csharp-style` дословно |
| «Поля для Inspector — только `[SerializeField] private`…» (:103) | ядро дословно |
| «`LateUpdate` запрещены» (:107) | ядро (слито со строкой кэширования в `Awake`/`Start`) |
| «Только New Input System / `Input.GetKey*` не использовать» (:108–109) | ядро дословно |
| «Unity API — только из main thread; обращения из фоновых потоков запрещены» (:113–114) | ядро дословно (возвращено правкой по ревью) |
| «Visual Scripting для логики не использовать…» (:117) | ядро дословно |
| «Коммиты без трейлеров…» (:133) | ядро дословно |
| «Не заявлять о тестах/проверках…; вывод команд в `Logs/`» (:138) | ядро укорочено + `unity-cli-live-workflow`:50 |

Не-claim строки, убранные из ядра (CLAIM_RE их не считал, фиксирую
отдельно): раздел «Стиль C#» целиком (эталон cleanup, .editorconfig/
.csharpierrc, форматирование, syntax style, naming, отклонения,
Unity-ограничения) — в `unity-csharp-style` дословно; «Конфигурация»
(SO вместо `const`, скоуп, дефолты) — в `unity-so-architecture`
Rules на английском (подходит по смыслу; из скиллов unity-baseline
подходящего нет), в ядре — строка-ссылка с сутью правила;
«Физика/коллизии — PlayMode» — покрыто `unity-cli-live-workflow`:71,
`unity-test-runner`, `process-verify:verify`:37; перечень полей
`ProjectConfig.yaml` — опущен, ссылка на файл осталась.

Новые claim'ы: 4 дословных переноса в `unity-csharp-style` и
«Tunable behaviour constants…»/«Structural constants…» в
`unity-so-architecture`. Дрейф базы по `harness-test/SKILL.md`
(строки :153/:168/:234/:266) — следствие коммитов a0f5cd2/3bb06de
после снятия `claims-base.txt`, к T03 не относится.

## Вердикты

| Задача | Эффект | Решение |
|---|---|---|
| T03 | Статика: P-default always-on 10 021 → 2 996 Б (−70%, AC-2 пройден). Динамика смешанная: input/total медианы ниже (5 046 и 10 718), output-медиана выше (5 672 против 3 627), ctx пересекается — «в пределах шума»; критерий max(t03) < min(base) недостижим задним числом (21 356 > 5 883), добор до n=5 диапазоны только расширяет. Стиль-проверка пройдена: скилл вызывается, `_camelCase`/block-namespace/`{}` соблюдены. | Оставить сокращение ради статики — решение пользователя 2026-11-20. Откат возможен из истории до merge (T10). |
