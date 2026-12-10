---
name: unity-cli-live-workflow
description: >
  Использовать при `unity command` с живым Editor: статус, тесты, eval, скриншоты.
  Сцены — через CLI, не YAML; batch — если Editor надо закрыть. Для read/search-интента
  из shortlist сначала выполни указанную команду/короткий batch, если он возвращает ответ;
  не начинай с eval для того же чтения. Eval допустим при неполном ответе или для
  вычислений, фильтрации и агрегации. Не строй длинную CLI-цепочку ради отказа от eval.
  [Карта команд](../unity-cli/references/cli-command-shortlist.md).
activation:
  class: reference
  priority: 0
  task_types: []
  packages: []
  namespaces: []
  path_patterns: []
  symbols: []
  conflicts: []
  negative_triggers: []
---

# Unity CLI против живого Editor

Правило: если Editor жив (`unity status` → `ready`), изменения
сцен/объектов — через `unity command` / `unity command script eval`,
а не правкой YAML-файлов сцен. Batch (`unity run` / `unity test` /
`unity build`) — только когда Editor нельзя оставить открытым.

> **Command-first gate for reads/searches:** Match the intent to the shortlist before writing eval.
> If its command or a short batch returns the requested data, run that path first; do not start with
> eval as an equivalent shortcut. Use read-only eval if the command result is incomplete or the
> request requires computation, filtering, comparison or aggregation. Avoid long command chains.
> [cli-command-shortlist.md](../unity-cli/references/cli-command-shortlist.md) lists covered intents,
> verified syntax and pitfalls, including `job batch` for dependent steps.

## Команды

```bash
unity open <project-path>
unity status --until-ready --project-path <project-path>
unity command script eval '<C#>'
unity recompile --project-path <project-path>
unity command test run --mode editor --format json
unity command test run --mode playmode --async-tests true --format json
unity command test status --format json
unity test <project-path> --mode EditMode|PlayMode   # batch-режим
unity build <project-path> --target <target>
```

Полный справочник команд и флагов — скилл `unity-cli`.

## Глитчи listener'а и порядок действий

- После `unity recompile` всегда жди `unity status --until-ready` перед
  следующей командой: success recompile иногда предшествует перезапуску
  Pipeline listener'а.
- `test run` вернул `result: null` / «socket hang up» / 0 тестов —
  listener отвалился: подожди 3–5 сек и повтори `test run`, затем
  опрашивай `test status --format json` (асинхронный прогон — summary
  приходит через status, не через run).
- Live test runner может вернуть 0 тестов — перезапуск Editor лечит.
- Явно пинь `--project-path`, особенно при batch-тестах в
  worktree/изолированных копиях проекта.
- Проверяй `summary`/`results` в ответе, а не только `success` внешней
  обёртки.
- Пустой вывод `script eval` — нормально; ошибки компиляции приходят
  в `diagnostics`.
- Логи прогонов сохранять в `<project>/Logs/` (gitignored).

## `script eval` и Editor-API

- Стейтменты требуют завершающей `;`. На часть версий возвращаемое
  значение не доходит наружу (`result: null`) — не полагаться на него,
  проверять эффект по сцене/логам.
- Editor завис в Play Mode после флейкнувшего async test run:
  `unity command script eval 'UnityEditor.EditorApplication.isPlaying = false;'`.
- Прогон останавливается через `unity command test cancel` (с 1.0 он же
  останавливает прогон, прерванный domain reload), но тест, повесивший
  main thread, не остановить никакой командой — только kill'ом pid Editor.
  Циклы сбора `while (count < N)` в тестах — ограничивать числом итераций
  и ставить cap системы выше цели цикла, иначе guard может завесить Editor.
- Editor-API в eval: `NamedBuildTarget` требует `UnityEditor.Build`;
  правки `PlayerSettings` сбрасываются на диск только через
  `AssetDatabase.SaveAssets()`; `Object` квалифицировать как
  `UnityEngine.Object`; `DestroyImmediate` внутри обхода — сначала
  собрать объекты в список, затем удалять.

## Ловушки тестов

- EditMode — чистая логика/presenters; PlayMode — реальная интеграция
  (физика, пул, DI) с включённым поведением.
- NUnit-категории не могут содержать дефис: AC-11 записывается `AC11`.
- Фильтр по категории может дать 0 тестов в batch-прогоне — фильтровать
  по имени класса.
- Локальный PhysicsScene в teardown требует `[UnityTearDown]` с
  `yield return UnloadSceneAsync`, иначе следующий синхронный тест
  получит same-scene-name setup error.
- MonoBehaviour-fixture'ы нельзя размещать в Editor-only сборке:
  `AddComponent` вернёт null. Тестовые префабы — вне `Resources`,
  грузятся через `AssetDatabase`. Editor-API в общей тестовой сборке —
  под `#if UNITY_EDITOR`, иначе `AddComponent` отвергает её типы
  как «editor script».
- `Assert.Throws` не ловит исключение, брошенное из `Awake` при
  `SetActive` — Unity пишет его как unhandled log; ожидание проверять
  через `LogAssert.Expect`.
- Live PlayMode-флейк: единичный прогон может дать NRE внутри
  `UnityEditor.EditorStyles` сразу у пачки тестов — повторный прогон
  чистый; это инфраструктурный GUI-сбой, не поведенческий.
- `unity test` (batch) отказывается работать с проектом, открытым в
  Editor — не закрывать пользовательский Editor. Прогонять тесты в нём
  через `unity command test run`, и только когда `unity command
  editor status` показывает `playMode: stopped`; иначе — спросить
  пользователя.

## Скриншоты

- `unity command capture game_view --output-path Logs/<name>.png` — дефолтный
  `source=screen` читает рендер-таргет Game view и в Play Mode включает
  ScreenSpaceOverlay uGUI (HUD, меню); отдельный workaround через
  `ScreenCapture.CaptureScreenshot` больше не нужен. Явно передавай
  `--source screen|camera` — дефолт менялся между версиями пакета.
- Ограничения `source=screen`: на залоченной Windows-сессии может вернуть
  однотонный кадр без ошибки (тогда `--source camera`), а с Editor в
  фоне и выключенным Run In Background — последний отрисованный кадр
  (проверять, что frame count растёт). `source=camera` рисует overlay-UI
  только на URP/HDRP (параметр `overlay`, дефолт `auto`); на Built-in
  overlay в камерный захват не попадает.

## Билд из живого Editor

- Dev-билд через Pipeline: `unity command build run --options
  '["Development","DetailedBuildReport"]' --confirm true` —
  подтверждение обязательно, прогон асинхронный, статус через
  `unity command build status`.
- Сборка ре-сериализует URP/`ProjectSettings` (prefilter,
  GraphicsStateCollection, preloadedAssets) — проверять `git diff`
  и откатывать такие изменения перед коммитом.

## Physics / misc

- Первый `MoveNext` корутины выполняется синхронно в `StartCoroutine`:
  до первого визуального эффекта ставить `yield`, иначе смещение
  применится уже в кадре вызова.
- `Physics.ContactEventDelegate` имеет сигнатуру
  `(PhysicsScene, NativeArray<ContactPairHeader>.ReadOnly)`; обработчик
  идёт на physics-потоке — только Interlocked-математика. При
  `providesContacts = 0` ContactEvent даёт только enter/exit-эпизоды
  (stay не виден) и включает пары со статической геометрией.
